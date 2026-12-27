"""Versioned edit documents and audited, frame-aligned editing commands.

An independent Castle implementation, informed by Editkin's edit graph workflow.
See docs/production-studio-sources.md for provenance and capability boundaries.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
import uuid

SCHEMA = "castle.studio-edit.v3"
SDR_PROFILES = {"rec709": ("bt709", "tv"), "rec709-full": ("bt709", "pc"), "rec601": ("smpte170m", "tv")}
PAN_FITS = ("pan_right", "pan_left", "pan_up", "pan_down")
FORMATS = {"landscape": (1920, 1080), "portrait": (1080, 1920), "square": (1080, 1080)}
TEMPLATES = {
    "mv": {"label": "音樂 MV", "beats": ["前奏", "主歌", "副歌", "尾奏"], "style": "karaoke", "hint": "先加入音樂，分析節拍後調整鏡頭長度。"},
    "drama": {"label": "角色短劇", "beats": ["開場", "衝突", "轉折", "收尾"], "style": "clean", "hint": "保留角色與聲音設定，逐鏡選片後組成短劇。"},
    "explain": {"label": "知識解說", "beats": ["問題", "重點一", "重點二", "結論"], "style": "box", "hint": "圖片配旁白；字幕可匯入 SRT 或 VTT。"},
    "ad": {"label": "產品廣告", "beats": ["吸引注意", "需求", "產品證據", "行動呼籲"], "style": "pop", "hint": "為同一支廣告輸出橫版、直版與方形。"},
    "news": {"label": "新聞摘要", "beats": ["標題", "背景", "事實與來源", "後續"], "style": "band", "hint": "在製作筆記保留資料來源，發布前核對事實。"},
}
STYLES = {"clean": "簡潔描邊", "box": "解說字卡", "band": "底部暗帶", "pop": "重點大字", "karaoke": "逐字亮色", "ktv": "KTV 雙行交替"}
ID_RE = re.compile(r"[a-f0-9]{32}")


class StudioError(ValueError):
    status = 400


class Conflict(StudioError):
    status = 409


class Missing(StudioError):
    status = 404


def identifier(value):
    if not isinstance(value, str) or not ID_RE.fullmatch(value):
        raise StudioError("資料識別碼無效")
    return value


def number(value, low, high, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high or not math.isfinite(value):
        raise StudioError(f"{label}必須介於 {low} 與 {high}")
    return float(value)


def text(value, limit, label, *, empty=True):
    if not isinstance(value, str) or len(value) > limit or (not empty and not value.strip()) or any(ord(c) < 32 and c not in "\n\t" for c in value):
        raise StudioError(f"{label}格式無效（最多 {limit} 字）")
    return value.strip()


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def fresh(title="未命名作品", template="mv"):
    if not isinstance(template, str) or template not in TEMPLATES:
        raise StudioError("製作模板不存在")
    return {"schema": SCHEMA, "title": text(title, 160, "作品名稱", empty=False), "template": template,
            "fps": 30, "clips": [], "captions": [], "caption_style": TEMPLATES[template]["style"],
            "soundtrack": None, "effects": [], "formats": ["landscape"], "notes": "",
            "bible": {"characters": "", "voices": "", "continuity": "", "sources": ""},
            "source_captions": [], "cutaways": [], "origin": None, "voiceovers": []}


def migrate(doc):
    doc = copy.deepcopy(doc)
    if isinstance(doc, dict) and doc.get("schema") == "castle.studio-edit.v1":
        doc.update(schema="castle.studio-edit.v2", source_captions=[], cutaways=[], origin=None)
    if isinstance(doc, dict) and doc.get("schema") == "castle.studio-edit.v2":
        doc.update(schema=SCHEMA, voiceovers=[])
    return doc


def clip_duration(clip, fps):
    return round((clip["out"] - clip["in"]) / clip["speed"] * fps) / fps


def duration(doc):
    return round(sum(clip_duration(c, doc["fps"]) for c in doc["clips"]), 6)


# Minimum, neutral, maximum and UI step for each local FFmpeg adjustment.
FINISH = {
    "brightness": (-.25, 0, .25, .01),
    "contrast": (.5, 1, 1.5, .05),
    "saturation": (0, 1, 2, .05),
    "denoise": (0, 0, 6, .5),
    "sharpen": (0, 0, 1.5, .1),
}


def referenced_assets(doc):
    ids = {item["asset_id"] for track in ("clips", "effects", "cutaways", "voiceovers") for item in doc[track]}
    ids.update(c["parallax"]["background_id"] for c in doc["clips"] if "parallax" in c)
    if doc["soundtrack"]:
        ids.add(doc["soundtrack"]["asset_id"])
    return ids


def validate(doc, assets):
    """Validate a closed declarative document against this owner's immutable assets."""
    doc = migrate(doc)
    if not isinstance(doc, dict) or set(doc) - {"watermark", "color_profile"} != set(fresh()) or doc.get("schema") != SCHEMA:
        raise StudioError("不支援的剪輯文件格式")
    doc = copy.deepcopy(doc)
    doc["title"] = text(doc["title"], 160, "作品名稱", empty=False)
    if "color_profile" in doc and (
        not isinstance(doc["color_profile"], str) or doc["color_profile"] not in SDR_PROFILES
    ):
        raise StudioError("輸出色彩設定無效")
    if "watermark" in doc:
        mark = text(doc["watermark"], 40, "浮水印")
        if any(ord(ch) < 32 for ch in doc["watermark"]):
            raise StudioError("浮水印只能使用單行文字")
        doc["watermark"] = mark
    text(doc["notes"], 12000, "製作筆記")
    if (not isinstance(doc["template"], str) or doc["template"] not in TEMPLATES
            or not isinstance(doc["caption_style"], str) or doc["caption_style"] not in STYLES
            or doc["fps"] not in (24, 25, 30)):
        raise StudioError("模板、字幕樣式或幀率無效")
    if not isinstance(doc["formats"], list) or not 1 <= len(doc["formats"]) <= 3 or any(not isinstance(f, str) or f not in FORMATS for f in doc["formats"]) or len(set(doc["formats"])) != len(doc["formats"]):
        raise StudioError("請選擇一至三種輸出比例")
    if not isinstance(doc["bible"], dict) or set(doc["bible"]) != {"characters", "voices", "continuity", "sources"}:
        raise StudioError("角色與連貫設定格式無效")
    for value in doc["bible"].values():
        text(value, 6000, "連貫設定")
    if not isinstance(doc["clips"], list) or len(doc["clips"]) > 80:
        raise StudioError("每個作品最多 80 個鏡頭")
    seen = set()
    for c in doc["clips"]:
        if not isinstance(c, dict) or set(c) - {"match_previous", "chapter", "finish", "key", "mask", "parallax", "particles"} != {"id", "asset_id", "label", "in", "out", "speed", "gain_db", "fit", "focus_x", "focus_y", "fade", "review"}:
            raise StudioError("鏡頭格式無效")
        identifier(c["id"])
        if c["id"] in seen:
            raise StudioError("鏡頭識別碼重複")
        seen.add(c["id"])
        a = assets.get(identifier(c["asset_id"]))
        if not a or a["kind"] not in ("video", "image"):
            raise StudioError("鏡頭素材不存在或沒有存取權")
        text(c["label"], 160, "鏡頭名稱")
        if "chapter" in c:
            heading = text(c["chapter"], 48, "章節標題")
            if any(ord(ch) < 32 for ch in c["chapter"]):
                raise StudioError("章節標題只能使用單行文字")
            c["chapter"] = heading
        start = number(c["in"], 0, 3600, "入點")
        end = number(c["out"], 0, 3600, "出點")
        speed = number(c["speed"], .25, 4, "速度")
        if end - start < speed / doc["fps"] or (a["kind"] == "video" and end > a["duration"] + .04) or (a["kind"] == "image" and start != 0):
            raise StudioError("鏡頭長度太短或超過素材長度")
        number(c["gain_db"], -60, 12, "音量")
        number(c["focus_x"], 0, 1, "水平主體位置")
        number(c["focus_y"], 0, 1, "垂直主體位置")
        number(c["fade"], 0, min(2, (end - start) / speed / 2), "淡入淡出")
        if "particles" in c:
            particles = c["particles"]
            if (
                not isinstance(particles, dict) or set(particles) != {"style", "count"}
                or particles["style"] not in ("snow", "embers")
                or type(particles["count"]) is not int or not 1 <= particles["count"] <= 16
            ):
                raise StudioError("粒子效果需指定雪花或火星，數量 1 至 16")
        if "parallax" in c:
            layers = c["parallax"]
            if not isinstance(layers, dict) or set(layers) != {"background_id", "travel"}:
                raise StudioError("前後景設定格式無效")
            background = assets.get(identifier(layers["background_id"]))
            if not background or background["kind"] != "image" or layers["background_id"] == c["asset_id"]:
                raise StudioError("請選擇另一張可用的背景圖")
            if "key" not in c and a["suffix"] not in (".png", ".webp"):
                raise StudioError("請先啟用色鍵或使用透明圖片")
            number(layers["travel"], -.5, .5, "前景位移")
        if "mask" in c:
            mask = c["mask"]
            if not isinstance(mask, dict) or set(mask) != {"x", "y", "end_x", "end_y", "width", "height"}:
                raise StudioError("移動遮罩格式無效")
            for axis, value in mask.items():
                number(value, .02 if axis in ("width", "height") else 0, 1, "遮罩位置與尺寸")
        if "key" in c:
            key = c["key"]
            if (not isinstance(key, dict) or set(key) != {"color", "background", "tolerance"}
                    or any(not isinstance(key[k], str) or not re.fullmatch(r"[a-fA-F0-9]{6}", key[k])
                           for k in ("color", "background"))):
                raise StudioError("色鍵與背景必須是六位十六進位顏色")
            number(key["tolerance"], .01, .5, "色鍵容差")
        if "finish" in c:
            finish = c["finish"]
            if not isinstance(finish, dict) or finish.keys() - FINISH.keys():
                raise StudioError("未知的畫面調整項目")
            for key, value in finish.items():
                low, _, high, _ = FINISH[key]
                number(value, low, high, "畫面調整")
        if not isinstance(c.get("match_previous", False), bool):
            raise StudioError("自動對色設定無效")
        if c["fit"] == "panorama" and (a["kind"] != "video" or not a.get("height")
                                       or a.get("width") != 2 * a["height"]):
            raise StudioError("360° 取景需要 2:1 單眼等距柱狀影片")
        if c["fit"] not in ("contain", "cover", "push", "pull", "panorama", "band", "square", *PAN_FITS) or c["review"] not in ("pending", "keep", "drop"):
            raise StudioError("構圖或審片狀態無效")
    total = duration(doc)
    if not isinstance(doc['voiceovers'],list) or len(doc['voiceovers'])>80:
        raise StudioError('旁白最多 80 段')
    voiced=set()
    for v in doc['voiceovers']:
        if not isinstance(v,dict) or set(v)!={'clip_id','asset_id','offset','gain_db'} or not isinstance(v['clip_id'], str) or v['clip_id'] not in seen or v['clip_id'] in voiced:
            raise StudioError('每個鏡頭只能綁定一份旁白')
        voiced.add(v['clip_id']);a=assets.get(identifier(v['asset_id']))
        if not a or not a['has_audio']:raise StudioError('旁白素材不存在或沒有音軌')
        number(v['offset'],0,a['duration'],'旁白來源起點');number(v['gain_db'],-60,12,'旁白音量')
        c=next(c for c in doc['clips'] if c['id']==v['clip_id'])
        if v['offset']+c['out']>a['duration']+.001:raise StudioError('鏡頭超過綁定旁白的長度')
    if total > 1200:
        raise StudioError("單一時間軸最多 20 分鐘")
    if not isinstance(doc["captions"], list) or len(doc["captions"]) > 1200:
        raise StudioError("字幕最多 1200 段")
    for cue in doc["captions"]:
        if not isinstance(cue, dict) or set(cue) != {"start", "end", "text"}:
            raise StudioError("字幕格式無效")
        start = number(cue["start"], 0, 1200, "字幕開始")
        end = number(cue["end"], 0, 1200, "字幕結束")
        if end <= start:
            raise StudioError("字幕結束必須晚於開始")
        text(cue["text"], 1000, "字幕文字", empty=False)
    doc["captions"].sort(key=lambda c: (c["start"], c["end"]))
    if doc["soundtrack"] is not None:
        s = doc["soundtrack"]
        if not isinstance(s, dict) or set(s) != {"asset_id", "offset", "gain_db", "duck"}:
            raise StudioError("配樂格式無效")
        a = assets.get(identifier(s["asset_id"]))
        if not a or not a["has_audio"]:
            raise StudioError("配樂素材沒有音訊或無存取權")
        number(s["offset"], 0, max(0, a["duration"] - .05), "配樂起點")
        number(s["gain_db"], -60, 6, "配樂音量")
        if not isinstance(s["duck"], bool):
            raise StudioError("配樂避讓設定無效")
    if not isinstance(doc["effects"], list) or len(doc["effects"]) > 40:
        raise StudioError("音效最多 40 個")
    for e in doc["effects"]:
        if not isinstance(e, dict) or set(e) != {"asset_id", "start", "offset", "duration", "gain_db"}:
            raise StudioError("音效格式無效")
        a = assets.get(identifier(e["asset_id"]))
        if not a or not a["has_audio"]:
            raise StudioError("音效素材無效")
        number(e["start"], 0, 1200, "音效位置")
        number(e["offset"], 0, a["duration"], "音效來源起點")
        number(e["duration"], .05, a["duration"], "音效長度")
        number(e["gain_db"], -60, 12, "音效音量")
        if e["offset"] + e["duration"] > a["duration"] + .02:
            raise StudioError("音效範圍超過素材長度")
    if not isinstance(doc["source_captions"], list) or len(doc["source_captions"]) > 1200:
        raise StudioError("來源字幕最多 1200 段")
    for cue in doc["source_captions"]:
        if not isinstance(cue, dict) or set(cue) != {"clip_id", "start", "end", "text", "words"} or not isinstance(cue["clip_id"], str) or cue["clip_id"] not in seen:
            raise StudioError("來源字幕必須綁定時間軸鏡頭")
        number(cue["start"], 0, 3600, "來源字幕開始")
        number(cue["end"], cue["start"] + .001, 3600, "來源字幕結束")
        text(cue["text"], 1000, "來源字幕", empty=False)
        if not isinstance(cue["words"], list) or len(cue["words"]) > 500:
            raise StudioError("逐字時間格式無效")
        previous = cue["start"]
        for w in cue["words"]:
            if not isinstance(w, dict) or set(w) != {"start", "end", "text"}:
                raise StudioError("逐字時間格式無效")
            number(w["start"], previous, cue["end"], "字詞開始")
            number(w["end"], w["start"] + .001, cue["end"], "字詞結束")
            text(w["text"], 200, "字詞", empty=False)
            previous = w["end"]
    if not isinstance(doc["cutaways"], list) or len(doc["cutaways"]) > 80:
        raise StudioError("插入畫面最多 80 段")
    end = 0
    for o in sorted(doc["cutaways"], key=lambda o: o.get("start", 0)):
        if set(o) != {"asset_id", "start", "in", "duration", "fit", "focus_x", "focus_y", "review"}:
            raise StudioError("插入畫面格式無效")
        a = assets.get(identifier(o["asset_id"]))
        if not a or a["kind"] not in ("video", "image"):
            raise StudioError("插入畫面素材無效")
        number(o["start"], end, 1200, "插入位置（不可重疊）")
        number(o["duration"], 1/doc["fps"], 1200, "插入長度")
        number(o["in"], 0, 3600, "插入來源起點")
        number(o["focus_x"], 0, 1, "主體位置")
        number(o["focus_y"], 0, 1, "主體位置")
        end = o["start"] + o["duration"]
        if end > total + .001 or (a["kind"] == "video" and o["in"] + o["duration"] > a["duration"] + .001):
            raise StudioError("插入畫面超過時間軸或素材長度")
        if o["fit"] not in ("contain", "cover") or o["review"] not in ("pending", "keep", "drop"):
            raise StudioError("插入畫面構圖或審核無效")
    if doc["origin"] is not None:
        origin = doc["origin"]
        if not isinstance(origin, dict) or set(origin) != {"project_id", "state_hash", "pack_hash"}:
            raise StudioError("生成專案來源格式無效")
        text(origin["project_id"], 128, "生成專案", empty=False)
        if any(not re.fullmatch(r"[a-f0-9]{64}", str(origin[k])) for k in ("state_hash", "pack_hash")):
            raise StudioError("生成專案雜湊無效")
    return doc


def resolved_captions(doc):
    """Project source-clock words onto the current edit, after trim/speed/reorder."""
    out, cursor = copy.deepcopy(doc["captions"]), 0.0
    by_clip: dict[str, list] = {}
    for cue in doc.get("source_captions", []):
        by_clip.setdefault(cue["clip_id"], []).append(cue)
    for clip in doc["clips"]:
        span = clip_duration(clip, doc["fps"])

        def at(t, offset=cursor, length=span, start=clip["in"], speed=clip["speed"]):
            return round(offset + min(length, max(0, (t - start) / speed)), 6)

        for cue in by_clip.get(clip["id"], ()):
            a, b = max(cue["start"], clip["in"]), min(cue["end"], clip["out"])
            if b <= a:
                continue
            start, end = at(a), at(b)
            if end <= start:
                continue
            words = []
            for word in cue["words"]:
                if word["end"] <= a or word["start"] >= b:
                    continue
                left, right = at(max(a, word["start"])), at(min(b, word["end"]))
                if right > left:
                    words.append({"start": left, "end": right, "text": word["text"]})
            if cue["words"] and not words:
                continue
            out.append({"start": start, "end": end, "text": "".join(w["text"] for w in words) if words else cue["text"],
                        "words": words})
        cursor += span
    return sorted(out, key=lambda c: (c["start"], c["end"]))


def clip_for(asset, label=None):
    return {"id": uuid.uuid4().hex, "asset_id": asset["id"], "label": label or asset["name"],
            "in": 0, "out": min(5, asset["duration"]) if asset["kind"] == "video" else 5,
            "speed": 1, "gain_db": 0, "fit": "contain", "focus_x": .5, "focus_y": .5,
            "fade": 0, "review": "pending"}


def apply_commands(doc, commands, assets):
    """Preview and apply use the same evaluator; no filesystem or subprocess commands."""
    if not isinstance(commands, list) or not 1 <= len(commands) <= 100:
        raise StudioError("請提供 1 至 100 個剪輯指令")
    result = migrate(doc)
    audit = []
    for command in commands:
        if not isinstance(command, dict):
            raise StudioError("指令格式無效")
        op = command.get("op")
        if op == "replace" and set(command) == {"op", "document"}:
            result = copy.deepcopy(command["document"])
        elif op == "photo_story" and set(command) == {"op", "photos", "title", "line"}:
            photos = command["photos"]
            if not isinstance(photos, list) or len(photos) != 4:
                raise StudioError("四格日常需要四張照片")
            title = text(command["title"], 60, "段落標題", empty=False)
            line = text(command["line"], 120, "段落結語", empty=False)
            start = duration(result)
            fps = result["fps"]
            # Round boundaries, not individual durations, to end on frame 7 * fps.
            for i, fit in enumerate(("push", "cover", "pull", "contain")):
                asset = assets.get(identifier(photos[i]))
                if not asset or asset["kind"] != "image":
                    raise StudioError("找不到段落照片")
                frames = round((i+1)*7*fps/4) - round(i*7*fps/4)
                clip = clip_for(asset)
                clip.update(out=frames/fps, fit=fit, fade=.15)
                result["clips"].append(clip)
            result["captions"].extend([
                {"start": start, "end": start+1.5, "text": title},
                {"start": start+5, "end": start+7, "text": line},
            ])
        elif op == "add" and set(command) == {"op", "asset_id"}:
            a = assets.get(identifier(command["asset_id"]))
            if not a or a["kind"] not in ("video", "image"):
                raise StudioError("找不到可加入的影像素材")
            result["clips"].append(clip_for(a))
        elif op in ("trim", "review", "remove", "move", "split"):
            c = next((c for c in result["clips"] if c["id"] == command.get("clip_id")), None)
            if not c:
                raise StudioError("指令指定的鏡頭不存在")
            keys = {"trim": {"in", "out"}, "review": {"review"}, "remove": set(), "move": {"index"}, "split": {"at"}}[op]
            if set(command) != {"op", "clip_id"} | keys:
                raise StudioError("剪輯指令欄位無效")
            if op == "trim":
                c.update({k: round(number(command[k], 0, 3600, "剪輯點") * result["fps"]) / result["fps"] for k in ("in", "out")})
            elif op == "review":
                c["review"] = command["review"]
            elif op == "remove":
                result["clips"].remove(c)
                result["source_captions"] = [q for q in result["source_captions"] if q["clip_id"] != c["id"]]
                result['voiceovers']=[v for v in result['voiceovers'] if v['clip_id']!=c['id']]
            elif op == "move":
                i = command["index"]
                if type(i) is not int or not 0 <= i < len(result["clips"]):
                    raise StudioError("鏡頭位置無效")
                result["clips"].remove(c)
                result["clips"].insert(i, c)
            else:
                at = round(number(command["at"], c["in"], c["out"], "分割點") * result["fps"]) / result["fps"]
                right = {**c, "id": uuid.uuid4().hex, "in": at, "fade": 0}
                if assets[c["asset_id"]]["kind"] == "image":
                    right["in"], right["out"] = 0, c["out"] - at
                c["out"], c["fade"] = at, 0
                result["clips"].insert(result["clips"].index(c) + 1, right)
                for voice in list(result['voiceovers']):
                    if voice['clip_id']==c['id']:
                        result['voiceovers'].append({**voice,'clip_id':right['id'],'offset':voice['offset']+(at if assets[c['asset_id']]['kind']=='image' else 0)})
                copied = []
                for cue in result["source_captions"]:
                    if cue["clip_id"] != c["id"]:
                        continue
                    q = {**copy.deepcopy(cue), "clip_id": right["id"]}
                    if assets[c["asset_id"]]["kind"] == "image":
                        if q["end"] <= at:
                            continue
                        q["start"], q["end"] = max(0,q["start"]-at), q["end"]-at
                        q["words"] = [{**w,"start":max(0,w["start"]-at),"end":w["end"]-at} for w in q["words"] if w["end"]>at]
                    copied.append(q)
                result["source_captions"] += copied
        elif op == "auto_cut" and set(command) == {"op", "beats", "per_shot"}:
            if any(result[key] for key in ("captions", "source_captions", "voiceovers", "effects", "cutaways")):
                raise StudioError("自動剪輯會移動剪接點，請在加入字幕、旁白、音效與插圖前使用")
            clips, fps = result["clips"], result["fps"]
            beats, step = command["beats"], command["per_shot"]
            if len(clips) < 2 or type(step) is not int or not 1 <= step <= 16:
                raise StudioError("請加入至少兩個鏡頭，每鏡使用 1 至 16 拍")
            if not isinstance(beats, list) or not 1 <= len(beats) <= 6000:
                raise StudioError("節拍資料無效")
            frames = [round(number(b, 0, 1200, "節拍") * fps) for b in beats]
            if frames[0] != 0:
                frames.insert(0, 0)
            if len(frames) <= step * len(clips) or any(b <= a for a, b in zip(frames, frames[1:])):
                raise StudioError("節拍不足或重複，請減少每鏡拍數或修正時間")
            for index, c in enumerate(clips):
                length = (frames[(index+1)*step] - frames[index*step]) / fps
                end = c["in"] + length * c["speed"]
                asset = assets[c["asset_id"]]
                if asset["kind"] == "video" and end > asset["duration"]:
                    raise StudioError(f"第 {index+1} 鏡素材長度不足，請減少拍數或更換影片")
                c.update(out=end, fade=min(c["fade"], length/2), review="pending")
        elif op == "snap" and set(command) == {"op", "beats", "tolerance"}:
            beats = command["beats"]
            tolerance = number(command["tolerance"], 0, 1, "卡點範圍")
            if not isinstance(beats, list) or not 1 <= len(beats) <= 6000:
                raise StudioError("節拍資料無效")
            beats = sorted(number(b, 0, 1200, "節拍") for b in beats)
            elapsed = 0
            for c in result["clips"][:-1]:
                end = elapsed + (c["out"] - c["in"]) / c["speed"]
                target = min(beats, key=lambda b: abs(b - end))
                if abs(target - end) <= tolerance and target - elapsed >= 1 / result["fps"]:
                    proposed = round((c["in"] + (target - elapsed) * c["speed"]) * result["fps"]) / result["fps"]
                    asset = assets[c["asset_id"]]
                    if asset["kind"] == "image" or proposed <= asset["duration"]:
                        c["out"] = proposed
                        c["fade"] = min(c["fade"], (c["out"] - c["in"]) / c["speed"] / 2)
                elapsed += (c["out"] - c["in"]) / c["speed"]
        else:
            raise StudioError("不支援的剪輯指令")
        result = validate(result, assets)
        audit.append({"op": op, "duration": duration(result), "clips": len(result["clips"])})
    return result, audit


def _subtitle_body(value: str) -> str:
    """Remove closed tags in one pass, preserving an unmatched final '<'."""
    parts = []
    offset = 0
    while (start := value.find("<", offset)) >= 0:
        end = value.find(">", start + 1)
        if end < 0:
            break
        parts.append(value[offset:start])
        offset = end + 1
    parts.append(value[offset:])
    return "".join(parts).strip()


def parse_subtitles(source):
    text(source, 256000, "字幕檔")
    cues = []
    pattern = re.compile(r"(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})")
    for block in re.split(r"\n\s*\n", source.replace("\r", "").lstrip("\ufeff").strip()):
        lines = block.splitlines()
        for i, line in enumerate(lines):
            if " --> " not in line:
                continue
            times = [pattern.fullmatch(part.strip().split()[0]) for part in line.split(" --> ")]
            if len(times) != 2 or not all(times):
                raise StudioError("字幕時間格式無效")
            vals = [int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3]) + int(m[4]) / 1000 for m in times]
            body = _subtitle_body("\n".join(lines[i + 1:]))
            if not body or vals[1] <= vals[0] or vals[1] > 1200:
                raise StudioError("字幕內容或時間無效")
            cues.append({"start": vals[0], "end": vals[1], "text": body})
            break
    if not cues or len(cues) > 1200:
        raise StudioError("找不到有效 SRT／VTT 字幕，或段數超過 1200")
    return sorted(cues, key=lambda c: c["start"])


def short_edition(source, cut, assets):
    """Rebase timeline-clock tracks while preserving each source-clock binding."""
    if not isinstance(cut, dict) or set(cut) != {"title", "first", "last", "layout"}:
        raise StudioError("短片需指定標題、起訖鏡頭與構圖")
    first, last = cut["first"], cut["last"]
    if type(first) is not int or type(last) is not int or not 1 <= first <= last <= len(source["clips"]):
        raise StudioError("短片鏡頭範圍無效")
    if cut["layout"] not in ("band", "square", "cover"):
        raise StudioError("短片構圖無效")
    doc = migrate(source)
    doc.update(title=text(cut["title"], 100, "短片標題", empty=False), formats=["portrait"], origin=None)
    fps = doc["fps"]
    frames = [round(clip_duration(c, fps) * fps) for c in doc["clips"]]
    start, end = sum(frames[:first-1]) / fps, sum(frames[:last]) / fps
    if end - start > 180:
        raise StudioError("每支短片最多 180 秒")
    doc["clips"] = doc["clips"][first-1:last]
    for clip in doc["clips"]:
        if clip["review"] != "keep":
            raise StudioError("請先確認選取範圍內的鏡頭均已保留")
        clip.update(fit=cut["layout"], review="pending")
    doc["clips"][0].pop("match_previous", None)
    selected = {c["id"] for c in doc["clips"]}
    for track in ("source_captions", "voiceovers"):
        doc[track] = [item for item in doc[track] if item["clip_id"] in selected]
    doc["captions"] = [
        {**cue, "start":max(0, cue["start"]-start), "end":min(end, cue["end"]) - start}
        for cue in doc["captions"] if cue["end"] > start and cue["start"] < end
    ]
    for track, offset, minimum in (("effects", "offset", .05), ("cutaways", "in", 1/fps)):
        retained = []
        for item in doc[track]:
            lo, hi = max(start, item["start"]), min(end, item["start"]+item["duration"])
            if hi-lo < minimum:
                continue
            if track == "cutaways":
                if item["review"] != "keep":
                    raise StudioError("請先審核短片內的插入畫面")
                item["review"] = "pending"
            item[offset] += lo - item["start"]
            item.update(start=lo-start, duration=hi-lo)
            retained.append(item)
        doc[track] = retained
    music = doc["soundtrack"]
    if music:
        music["offset"] += start
        if music["offset"] > assets[music["asset_id"]]["duration"]-.05:
            doc["soundtrack"] = None
    return validate(doc, assets)


def render_warnings(doc):
    out = []
    if not doc["clips"]:
        out.append("請先加入鏡頭")
    if any(c["review"] != "keep" for c in doc["clips"]):
        out.append("每個時間軸鏡頭都需標示保留；請移除棄用鏡頭")
    if any(o["review"] != "keep" for o in doc.get("cutaways", [])):
        out.append("插入畫面尚未完成選片")
    if any(c["end"] > duration(doc) + .04 for c in doc["captions"]):
        out.append("有字幕超過影片結尾")
    if any(e["start"] + e["duration"] > duration(doc) + .04 for e in doc["effects"]):
        out.append("有音效超過影片結尾")
    return out
