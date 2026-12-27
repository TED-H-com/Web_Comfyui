"""Durable dialogue analysis and source-bound cut drafts, inspired by Dreamfab.

ASR and silence detection are separate evidence: sound is not necessarily speech,
and transcript similarity does not certify pronunciation or visual lip sync.
"""
import copy
import difflib
import fcntl
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import unicodedata
import uuid

from .media import input_args, run
from .model import Conflict, Missing, StudioError, digest, identifier, number, text, validate

from .worker import start_lane
from . import asr_runtime


def runtime():
    interpreter = Path(os.environ.get("CASTLE_STUDIO_ASR_PYTHON", ""))
    model = os.environ.get("CASTLE_STUDIO_ASR_MODEL", "medium")
    weights = Path(os.environ.get("CASTLE_STUDIO_ASR_CACHE", str(Path.home()/".cache/whisper"))) / (model + ".pt")
    ready = model in {"tiny", "base", "small", "medium"} and interpreter.is_file() and weights.is_file()
    return interpreter, model, weights, ready


def selected_runtime(engine):
    if not isinstance(engine, str) or engine not in {"whisper", "qwen-asr"}:
        raise StudioError("不支援的辨識引擎")
    return runtime() if engine == "whisper" else asr_runtime.runtime()


def runtime_stamp(engine, weights):
    if engine == "qwen-asr":
        pinned = asr_runtime.specification()
        return ["qwen-asr", pinned["revision"], digest(pinned)]
    stat = weights.stat()
    return [stat.st_size, stat.st_mtime_ns]


def capability():
    _, model, _, ready = runtime()
    _, qwen_model, _, qwen_ready = asr_runtime.runtime()
    engines = [{"id":"whisper", "label":"Whisper", "available":ready, "model":model, "device":"cpu", "word_timestamps":True},
               {"id":"qwen-asr", "label":"Qwen ASR", "available":qwen_ready, "model":qwen_model, "device":"cpu", "word_timestamps":False}]
    return {"available": ready or qwen_ready, "model": model if ready or not qwen_ready else qwen_model,
            "device": "cpu", "max_seconds": 90, "engines": engines}


def get_job(store, owner, jid):
    identifier(jid)
    with store.db() as db:
        row = db.execute("SELECT * FROM speech_jobs WHERE owner=? AND id=?", (owner,jid)).fetchone()
    if not row:
        raise Missing("找不到台詞辨識工作")
    return store.audio_record(row)


def asset_jobs(store, owner, aid):
    return store.audio_history(owner, aid, "speech")


def enqueue(store, owner, aid, expected, language, engine="whisper"):
    a = store.asset(owner, aid)
    expected = text(expected, 1000, "預期台詞")
    if not isinstance(language, str) or language not in {"auto", "zh", "en", "ja", "ko"}:
        raise StudioError("辨識語言無效")
    if not a["has_audio"] or not .1 <= a["duration"] <= 90:
        raise StudioError("台詞辨識需要 0.1–90 秒、含音軌的單鏡素材")
    interpreter, model, weights, ready = selected_runtime(engine)
    if not ready:
        raise StudioError("本機語音模型尚未就緒；仍可匯入逐字時間")
    stamp = runtime_stamp(engine, weights)
    # A changed model installation produces a new analysis, never stale reuse.
    spec = {"expected": expected, "language": language, "model": model, "engine": engine,
            "weights_stamp": stamp, "method": "castle-speech-v1"}
    key = digest({"asset": aid, "sha": a["sha256"], **spec})
    jid, now = uuid.uuid4().hex, time.time()
    with store.db() as db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("SELECT id FROM speech_jobs WHERE owner=? AND identity=?", (owner,key)).fetchone()
        if old:
            return get_job(store,owner,old[0])
        if db.execute("SELECT count(*) FROM speech_jobs WHERE owner=? AND state IN ('queued','running')",(owner,)).fetchone()[0] >= 2 or db.execute("SELECT count(*) FROM speech_jobs WHERE state IN ('queued','running')").fetchone()[0] >= 8:
            raise Conflict("辨識佇列已滿，請等現有工作完成")
        if not db.execute("SELECT 1 FROM assets WHERE owner=? AND id=?",(owner,aid)).fetchone():
            raise Missing("素材已移除")
        db.execute("INSERT INTO speech_jobs VALUES(?,?,?,?,?,?,?,?,?,?)",(jid,owner,aid,key,a["sha256"],"queued",json.dumps(spec,ensure_ascii=False),"{}",now,now))
    return get_job(store,owner,jid)


def retry(store, owner, jid):
    job = get_job(store,owner,jid)
    if job["state"] not in {"failed", "interrupted"}:
        raise Conflict("只有失敗或中斷的辨識可重試")
    store.verify_inventory(owner,{job["asset"]:job["sha256"]})
    with store.db() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT count(*) FROM speech_jobs WHERE owner=? AND state IN ('queued','running')",(owner,)).fetchone()[0] >= 2 or db.execute("SELECT count(*) FROM speech_jobs WHERE state IN ('queued','running')").fetchone()[0] >= 8:
            raise Conflict("辨識佇列已滿")
        if not db.execute("SELECT 1 FROM assets WHERE owner=? AND id=?", (owner, job["asset"])).fetchone():
            raise Missing("素材已移除")
        claim = db.execute(
            "UPDATE speech_jobs SET state='queued',result='{}',updated=? WHERE owner=? AND id=? AND state=? AND updated=?",
            (time.time(), owner, jid, job["state"], job["updated"]),
        )
        if claim.rowcount != 1:
            raise Conflict("工作狀態已更新，請重新載入")
    return get_job(store,owner,jid)


def non_silent(path, seconds):
    result = subprocess.run(["ffmpeg","-v","info","-threads","1",*input_args(path),"-vn","-t",str(seconds),
        "-af","silencedetect=noise=-32dB:d=0.3","-f","null","-"], check=False,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=45)
    if result.returncode:
        raise StudioError("無法讀取台詞音訊")
    silence_starts = [float(v) for v in re.findall(r"silence_start: (-?[\d.]+)",result.stderr)]
    silence_ends = [float(v) for v in re.findall(r"silence_end: ([\d.]+)",result.stderr)]
    spans, cursor = [], 0
    for a,b in zip(silence_starts, silence_ends+[seconds]*len(silence_starts)):
        a,b = max(0,a),min(seconds,b)
        if a-cursor > .08:
            spans.append([cursor,a])
        cursor = b
    if seconds-cursor > .08:
        spans.append([cursor,seconds])
    return spans


def evidence(words, spans, seconds, expected, *, transcript=None):
    if not isinstance(words,list) or len(words)>500:
        raise StudioError("此鏡頭逐字資料超過上限")
    clean, previous = [], 0
    for word in words:
        start = number(word["start"],0,seconds+.1,"辨識字詞開始")
        end = number(word["end"],0,seconds+.1,"辨識字詞結束")
        text(word["text"],200,"辨識字詞",empty=False)
        start, end = round(max(previous,start),3), round(min(seconds,end),3)
        if end <= start:
            continue
        # Preserve spaces in Whisper English tokens; punctuation normalization is
        # only for script comparison, never destructive subtitle replacement.
        clean.append({"start":start,"end":end,"text":word["text"]})
        previous = end
    heard = "".join(w["text"] for w in clean).strip()
    if transcript is not None and not clean:
        heard = text(transcript, 10000, "辨識文字")
    normalized = lambda value: "".join(c for c in unicodedata.normalize("NFKC",value).casefold() if c.isalnum())
    want, got = normalized(expected), normalized(heard)
    match = round(difflib.SequenceMatcher(None,want,got,autojunk=False).ratio(),3) if want else None
    speech = None
    if clean:
        start,end = clean[0]["start"],clean[-1]["end"]
        onset = [a for a,b in spans if start-.15<=a<=clean[0]["end"]]
        tail = [b for a,b in spans if clean[-1]["start"]<=b<=end+.6]
        speech = [min(start,onset[0]) if onset else start,max(end,tail[-1]) if tail else end]
    flags = []
    if not heard: flags.append("no_words")
    if heard and not clean: flags.append("untimed_transcript")
    if not spans: flags.append("silent")
    if match is not None and match < .5: flags.append("text_mismatch")
    if speech and speech[1] > seconds-.25: flags.append("possible_cut_tail")
    return {"words":clean,"heard":heard,"match":match,"speech":speech,"sound_spans":spans,"flags":flags,
            "note":("此引擎只提供轉錄文字，沒有逐字時間；無法自動建立字幕或裁切。" if heard and not clean else
                    "文字相似度不能保證發音或口型；環境聲也可能通過非靜音偵測。請試聽標記片段。")}


def analyze(store, owner, job):
    a = store.asset(owner,job["asset"])
    store.verify_inventory(owner,{a["id"]:job["sha256"]})
    engine = job["spec"].get("engine", "whisper")
    interpreter,model,weights,ready = selected_runtime(engine)
    if not ready or model!=job["spec"]["model"] or runtime_stamp(engine,weights)!=job["spec"]["weights_stamp"]:
        raise Conflict("語音模型已變更，請重新建立辨識工作")
    path = store.asset_path(a)
    spans = non_silent(path,a["duration"])
    if not spans:
        return {**evidence([],[],a["duration"],job["spec"]["expected"]),"engine":"silence-only","device":"cpu"}
    scratch = store.root/"scratch"
    scratch.mkdir(exist_ok=True,mode=0o700)
    with tempfile.TemporaryDirectory(prefix="speech-",dir=scratch) as tmp:
        folder = Path(tmp)
        pcm = run(["ffmpeg","-v","error","-threads","1",*input_args(path),"-t",str(a["duration"]),"-vn","-ac","1","-ar","16000","-f","f32le","pipe:1"],45)
        (folder/"audio.pcm").write_bytes(pcm)
        spec = {"pcm":str(folder/"audio.pcm"),"output":str(folder/"words.json"),
                "weights":str(asr_runtime.model_directory() if engine == "qwen-asr" else weights),"model":model,
                "language":None if job["spec"]["language"]=="auto" else job["spec"]["language"]}
        (folder/"request.json").write_text(json.dumps(spec))
        try:
            runner = "qwen_asr_runner.py" if engine == "qwen-asr" else "speech_runner.py"
            run([str(interpreter),str(Path(__file__).with_name(runner)),str(folder/"request.json")],600)
        except subprocess.TimeoutExpired:
            raise StudioError("本機辨識超過 10 分鐘；可縮短素材再試") from None
        result = json.loads((folder/"words.json").read_text())
    store.verify_inventory(owner,{a["id"]:job["sha256"]})
    if engine == "qwen-asr":
        pinned = asr_runtime.specification()
        if (not isinstance(result, dict) or result.get("engine") != engine
                or result.get("model") != model or result.get("model_revision") != pinned["revision"]
                or result.get("engine_version") != pinned["packages"]["transformers"]
                or result.get("device") != "cpu" or result.get("words") != []
                or result.get("timestamps_available") is not False
                or not isinstance(result.get("transcript"), str)):
            raise StudioError("辨識結果與已核准的語音引擎不符，請檢查本機環境")
    return {**result,**evidence(result["words"],spans,a["duration"],job["spec"]["expected"],
                               transcript=result.get("transcript") if engine == "qwen-asr" else None)}


def draft(doc, job, clip_id, trim, assets):
    if type(trim) is not bool or job["state"]!="done":
        raise StudioError("請先完成辨識")
    clip = next((c for c in doc["clips"] if c["id"]==clip_id),None)
    if not clip or clip["asset_id"]!=job["asset"] or assets[job["asset"]]["sha256"]!=job["sha256"]:
        raise Conflict("辨識結果與目前鏡頭素材不符")
    result = job["result"]
    if not result.get("words") or not result.get("speech"):
        raise StudioError("沒有辨識到台詞，請試聽後手動剪輯")
    updated = copy.deepcopy(doc)
    c = next(c for c in updated["clips"] if c["id"]==clip_id)
    if trim:
        if doc["captions"] or doc["effects"] or doc["cutaways"]:
            raise Conflict("目前有固定時間的字幕、音效或補充畫面；請先只加入逐字字幕，再手動裁切並核對這些軌道")
        # Pad outwards to frame boundaries; never shave the recognized last word.
        a,b = result["speech"]
        c["in"] = max(c["in"],math.floor(max(0,a-.15)*doc["fps"])/doc["fps"])
        c["out"] = min(c["out"],math.ceil((b+.35)*doc["fps"])/doc["fps"],assets[c["asset_id"]]["duration"])
        c["fade"] = min(c["fade"],max(0,(c["out"]-c["in"])/c["speed"]/2))
    c["review"] = "pending"
    updated["source_captions"] = [q for q in updated["source_captions"] if q["clip_id"]!=clip_id]
    groups = []
    for w in result["words"]:
        if not groups or len(groups[-1])>=12 or w["start"]-groups[-1][-1]["end"]>.7 or re.search(r"[。！？.!?]$",groups[-1][-1]["text"].strip()):
            groups.append([])
        groups[-1].append(w)
    for words in groups:
        updated["source_captions"].append({"clip_id":clip_id,"start":words[0]["start"],"end":words[-1]["end"],"text":"".join(w["text"] for w in words).strip(),"words":copy.deepcopy(words)})
    audit = [{"op":"speech-draft","analysis_id":job["id"],"asset_sha256":job["sha256"],"clip_id":clip_id,
              "trim":trim,"flags":result["flags"],"match":result["match"],"model_sha256":result.get("model_sha256"),"review_required":True}]
    return validate(updated,assets), audit


def process_queue(store):
    with (store.root/"speech.lock").open("a") as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: return False
        with store.db() as db:
            db.execute("UPDATE speech_jobs SET state='interrupted',result=?,updated=? WHERE state='running'",(json.dumps({"error":"服務重啟中斷台詞辨識；可重試"}),time.time()))
        while True:
            with store.db() as db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT * FROM speech_jobs WHERE state='queued' ORDER BY created LIMIT 1").fetchone()
                if not row: return
                db.execute("UPDATE speech_jobs SET state='running',updated=? WHERE id=?",(time.time(),row["id"]))
            job = get_job(store,row["owner"],row["id"])
            try:
                result, state = analyze(store,row["owner"],job), "done"
            except Exception as error:
                result, state = {"error":str(error) if isinstance(error,StudioError) else "台詞辨識失敗，請檢查模型與素材後重試"}, "failed"
            with store.db() as db:
                db.execute("UPDATE speech_jobs SET state=?,result=?,updated=? WHERE id=?",(state,json.dumps(result,ensure_ascii=False),time.time(),job["id"]))


def ensure_worker(store):
    start_lane(store, "speech", process_queue)
