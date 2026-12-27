"""Small authenticated handler adapter, shared by source and immutable releases."""
from __future__ import annotations

import hashlib
import importlib.util
import re
import shutil
import sys
import urllib.parse

from .model import FINISH, FORMATS, STYLES, TEMPLATES, Conflict, Missing, StudioError, apply_commands, duration, parse_subtitles, render_warnings
from .store import MAX_UPLOAD, Store
from .worker import ensure_worker
from . import speech

PREFIX = "/api/production-studio"


def owner_key(handler):
    user = handler.current_user()
    identity = (user or {}).get("email")
    if not isinstance(identity, str) or not identity.strip():
        raise StudioError("使用者身分無效")
    return hashlib.sha256(identity.strip().casefold().encode()).hexdigest()


def public_job(job):
    result = job.get("result", {})
    if job["state"] == "done":
        for output in result.get("outputs", []):
            base = f"{PREFIX}/jobs/{job['id']}/files/{output['format']}/"
            output["url"] = base + "output.mp4"
            output["contact_url"] = base + "contact.jpg"
            output["thumbnail_url"] = base + "thumbnail.jpg"
            output["subtitles_url"] = base + "captions.srt"
        result["edit_url"] = f"{PREFIX}/jobs/{job['id']}/files/edit.json"
        result["receipt_url"] = f"{PREFIX}/jobs/{job['id']}/files/receipt.json"
    return job


def handle(handler, method, path, query=""):
    if path != PREFIX and not path.startswith(PREFIX + "/"):
        return False
    if not handler.require_auth() or not handler.require_operator_or_admin():
        return True
    try:
        if query:
            raise StudioError("此介面不接受查詢參數")
        owner = owner_key(handler)
        route = path[len(PREFIX):]
        store = Store()
        if method == "GET":
            # Recover persisted work after a restart without opening idle writers.
            with store.db() as db:
                render_due, speech_due = db.execute("""
                    SELECT EXISTS(SELECT 1 FROM jobs WHERE state IN ('queued','running')),
                           EXISTS(SELECT 1 FROM speech_jobs WHERE state IN ('queued','running'))
                """).fetchone()
            if render_due:
                ensure_worker(store)
            if speech_due:
                speech.ensure_worker(store)
            if (m := re.fullmatch(r"/jobs(?:/before/([a-f0-9]{32}))?", route)):
                handler.send_json({"ok": True, "value": store.queue(owner, m[1])}, cache_control="no-store")
                return True
            if route == "":
                handler.send_json({"ok": True, "templates": TEMPLATES, "styles": STYLES,
                                   "formats": FORMATS, "finish": FINISH, "projects": store.projects(owner), "assets": list(store.assets(owner).values()),
                                   "capabilities": {"render": bool(shutil.which("ffmpeg") and shutil.which("ffprobe")), "audio_analysis": bool(importlib.util.find_spec("numpy")),
                                                    "speech": speech.capability()}}, cache_control="no-store")
                return True
            m = re.fullmatch(r"/speech/([a-f0-9]{32})", route)
            if m:
                handler.send_json({"ok":True,"value":speech.get_job(store,owner,m[1])},cache_control="no-store")
                return True
            m = re.fullmatch(r"/assets/([a-f0-9]{32})/speech", route)
            if m:
                handler.send_json({"ok":True,"value":speech.asset_jobs(store,owner,m[1])},cache_control="no-store")
                return True
            m = re.fullmatch(r"/assets/([a-f0-9]{32})/file", route)
            if m:
                asset = store.asset(owner, m[1])
                handler.send_local_file(store.asset_path(asset), inline_filename=asset["name"], cache_control="private, no-store")
                return True
            m = re.fullmatch(r"/projects/([a-f0-9]{32})(?:/(history|jobs))?", route)
            if m:
                value = store.history(owner, m[1]) if m[2] == "history" else [public_job(j) for j in store.jobs(owner, m[1])] if m[2] == "jobs" else store.project(owner, m[1])
                handler.send_json({"ok": True, "value": value}, cache_control="no-store")
                return True
            m = re.fullmatch(r"/jobs/([a-f0-9]{32})(?:/files/(edit.json|receipt.json|(?:landscape|portrait|square)/(?:output.mp4|contact.jpg|thumbnail.jpg|captions.srt|captions.ass)))?", route)
            if m:
                job = store.job(owner, m[1])
                if m[2]:
                    if job["state"] != "done":
                        raise Missing("輸出尚未完成")
                    if m[2] == "receipt.json":
                        # Include the current human review, not the pre-review disk snapshot.
                        handler.send_json({"job_id": job["id"], "project": job["project"], "revision": job["revision"], **job["result"]}, cache_control="private, no-store")
                    else:
                        handler.send_local_file(store.root / "renders" / m[1] / m[2], inline_filename=m[2].split("/")[-1], cache_control="private, no-store")
                else:
                    handler.send_json({"ok": True, "value": public_job(job)}, cache_control="no-store")
                return True
        elif method == "POST":
            if route == "/assets":
                name = urllib.parse.unquote(handler.headers.get("X-Castle-Filename", ""))
                asset = store.add_asset(owner, name, handler.read_body(MAX_UPLOAD))
                handler.send_json({"ok": True, "value": asset}, 201)
                return True
            body = handler.read_provider_json(512 * 1024)
            if not isinstance(body, dict):
                raise StudioError("請求必須為 JSON 物件")
            if route == "/projects":
                value = store.create(owner, body.get("title", "未命名作品"), body.get("template", "drama"), body.get("document"))
            elif (m := re.fullmatch(r"/assets/([a-f0-9]{32})/speech",route)):
                value = speech.enqueue(store,owner,m[1],body.get("expected",""),body.get("language","auto"),body.get("engine","whisper"))
                speech.ensure_worker(store)
            elif (m := re.fullmatch(r"/speech/([a-f0-9]{32})/retry",route)):
                value = speech.retry(store,owner,m[1])
                speech.ensure_worker(store)
            elif (m := re.fullmatch(r"/projects/([a-f0-9]{32})/speech-preview",route)):
                p = store.project(owner,m[1])
                if type(body.get("revision")) is not int or body["revision"] != p["revision"]:
                    raise Conflict("作品已更新，請重新預覽")
                job = speech.get_job(store,owner,body.get("analysis_id"))
                doc,audit = speech.draft(p["document"],job,body.get("clip_id"),body.get("trim",False),store.assets(owner))
                value = store.preview_plan(owner,m[1],p["revision"],doc,audit)
            elif route == "/subtitles":
                value = parse_subtitles(body.get("text"))
            elif route == "/import-history":
                server = sys.modules[handler.__class__.__module__]
                filename, subfolder, typ = server.validate_view_parts(body.get("filename", ""), body.get("subfolder", ""), body.get("type", "output"))
                prompt = str(body.get("promptId", ""))
                if not server.user_can_access_view_item(handler.current_user(), filename, subfolder, typ, prompt):
                    raise Missing("找不到可存取的生成素材")
                source = server.resolve_view_path(filename, subfolder, typ)
                if source is None or not source.is_file() or source.stat().st_size > MAX_UPLOAD:
                    raise StudioError("素材不存在或超過 256 MB")
                value = store.add_asset(owner, filename, source.read_bytes(), source={"kind": "castle-history", "prompt_id": prompt, "filename": filename})
            elif (m := re.fullmatch(r"/assets/([a-f0-9]{32})/delete", route)):
                store.delete_asset(owner, m[1])
                value = {"deleted": True}
            elif (m := re.fullmatch(r"/projects/([a-f0-9]{32})/apply", route)):
                if set(body) != {"plan_id"}:
                    raise StudioError("套用時只能提供已預覽的計畫 ID")
                value = store.apply_plan(owner, m[1], body["plan_id"])
            elif (m := re.fullmatch(r"/projects/([a-f0-9]{32})/(save|preview|commands|restore|render)", route)):
                p = store.project(owner, m[1])
                if type(body.get("revision")) is not int or body["revision"] != p["revision"]:
                    raise Conflict("作品已更新，請重新載入後重試")
                action = m[2]
                if action == "render":
                    value = public_job(store.enqueue(owner, m[1], body.get("revision")))
                    ensure_worker(store)
                elif action == "restore":
                    rev = body.get("restore_revision")
                    if type(rev) is not int or rev < 1:
                        raise StudioError("還原版本無效")
                    old = store.project(owner, m[1], rev)
                    value = store.save(owner, m[1], p["revision"], old["document"], [{"op": "restore", "from_revision": rev}])
                else:
                    commands = [{"op": "replace", "document": body.get("document")}] if action == "save" else body.get("commands")
                    doc, audit = apply_commands(p["document"], commands, store.assets(owner))
                    if action == "preview":
                        value = {**store.preview_plan(owner, m[1], p["revision"], doc, audit), "duration": duration(doc), "warnings": render_warnings(doc)}
                    else:
                        value = store.save(owner, m[1], p["revision"], doc, audit)
            elif (m := re.fullmatch(r"/jobs/([a-f0-9]{32})/(review|retry|cancel)", route)):
                if m[2] == "review":
                    value = public_job(store.review(owner, m[1], body.get("decision"), body.get("note", "")))
                elif m[2] == "cancel":
                    value = store.cancel(owner, m[1])
                else:
                    value = public_job(store.retry(owner, m[1]))
                    ensure_worker(store)
            else:
                raise Missing("找不到這個操作")
            handler.send_json({"ok": True, "value": value}, cache_control="no-store")
            return True
        raise Missing("找不到剪輯工作台資源")
    except Exception as error:
        message = str(error) if isinstance(error, StudioError) else "無法處理剪輯資料，請檢查格式與素材後重試"
        handler.send_json({"ok": False, "error": message}, getattr(error, "status", 400))
    return True
