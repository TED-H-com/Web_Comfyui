"""Private immutable inputs, append-only revisions and durable local render jobs."""
from __future__ import annotations

import contextlib
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import sqlite3
import time
import uuid

from .model import Conflict, Missing, StudioError, digest, fresh, identifier, migrate, referenced_assets, validate

EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".png", ".jpg", ".jpeg", ".webp", ".wav", ".mp3", ".m4a", ".flac", ".ogg"}
# Physical names come only from this fixed set, including on metadata reload.
SOURCE_FILES = {ext: "source" + ext for ext in EXTENSIONS}
MAX_UPLOAD = 256 * 1024 * 1024


class Store:
    def __init__(self, root=None):
        self.root = Path(root or Path(os.environ.get("WEB_COMFYUI_DATA_DIR", str(Path.home() / ".local/share/web-comfyui"))).expanduser() / "studio").resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, owner TEXT NOT NULL, revision INTEGER NOT NULL, updated REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS revisions(project TEXT NOT NULL, revision INTEGER NOT NULL, document TEXT NOT NULL, audit TEXT NOT NULL, created REAL NOT NULL, PRIMARY KEY(project,revision));
                CREATE TABLE IF NOT EXISTS assets(id TEXT PRIMARY KEY, owner TEXT NOT NULL, metadata TEXT NOT NULL, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, owner TEXT NOT NULL, project TEXT NOT NULL, revision INTEGER NOT NULL, state TEXT NOT NULL, result TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL, UNIQUE(owner,project,revision));
                CREATE INDEX IF NOT EXISTS project_jobs ON jobs(owner,project,created DESC);
                CREATE INDEX IF NOT EXISTS render_history ON jobs(owner,updated DESC,id DESC);
                CREATE TABLE IF NOT EXISTS render_admissions(
                    owner TEXT NOT NULL, day INTEGER NOT NULL, job TEXT NOT NULL,
                    seconds INTEGER NOT NULL, admitted REAL NOT NULL);
                CREATE INDEX IF NOT EXISTS render_quota ON render_admissions(owner,day);
                CREATE INDEX IF NOT EXISTS active_renders ON jobs(owner) WHERE state IN ('queued','running');
                CREATE INDEX IF NOT EXISTS owner_projects ON projects(owner,updated);
                CREATE INDEX IF NOT EXISTS owner_assets ON assets(owner,created);
                CREATE TABLE IF NOT EXISTS plans(id TEXT PRIMARY KEY, owner TEXT NOT NULL, project TEXT NOT NULL, revision INTEGER NOT NULL, document TEXT NOT NULL, audit TEXT NOT NULL, assets TEXT NOT NULL, expires REAL NOT NULL, applied_revision INTEGER);
                CREATE INDEX IF NOT EXISTS pending_reviews ON plans(owner,project,revision,expires)
                    WHERE applied_revision IS NULL;
                CREATE TABLE IF NOT EXISTS production_origins(owner TEXT NOT NULL, source_hash TEXT NOT NULL, project TEXT NOT NULL, PRIMARY KEY(owner,source_hash));
                CREATE TABLE IF NOT EXISTS speech_jobs(id TEXT PRIMARY KEY, owner TEXT NOT NULL, asset TEXT NOT NULL, identity TEXT NOT NULL, sha256 TEXT NOT NULL, state TEXT NOT NULL, spec TEXT NOT NULL, result TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL, UNIQUE(owner,identity));
                CREATE TABLE IF NOT EXISTS separation_jobs(id TEXT PRIMARY KEY, owner TEXT NOT NULL, asset TEXT NOT NULL, identity TEXT NOT NULL, sha256 TEXT NOT NULL, state TEXT NOT NULL, spec TEXT NOT NULL, result TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL, UNIQUE(owner,identity));
                CREATE INDEX IF NOT EXISTS pending_speech ON speech_jobs(created) WHERE state IN ('queued','running');
                CREATE INDEX IF NOT EXISTS pending_separation ON separation_jobs(created) WHERE state IN ('queued','running');
                CREATE INDEX IF NOT EXISTS speech_history ON speech_jobs(owner,asset,created DESC);
                CREATE INDEX IF NOT EXISTS separation_history ON separation_jobs(owner,asset,created DESC);
            """)

    @contextlib.contextmanager
    def db(self):
        db = sqlite3.connect(self.root / "studio.sqlite3", timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def asset_path(self, asset):
        return self.root / "assets" / identifier(asset["id"]) / SOURCE_FILES[asset["suffix"]]

    @staticmethod
    def asset_record(metadata):
        asset = json.loads(metadata)
        # Old simulation metadata already identifies its source; normalize on read only.
        if asset.get("source", {}).get("kind") == "local-simulation":
            asset["preview"] = True
        return asset

    def assets(self, owner):
        with self.db() as db:
            rows = db.execute("SELECT metadata FROM assets WHERE owner=? ORDER BY created DESC", (owner,))
            return {a["id"]: a for a in (self.asset_record(r[0]) for r in rows)}

    def asset(self, owner, asset_id):
        identifier(asset_id)
        with self.db() as db:
            row = db.execute("SELECT metadata FROM assets WHERE owner=? AND id=?", (owner, asset_id)).fetchone()
        if not row:
            raise Missing("找不到素材")
        return self.asset_record(row[0])

    def audio_history(self, owner, aid, lane):
        identifier(aid)
        table = {"speech": "speech_jobs", "separation": "separation_jobs"}[lane]
        with self.db() as db:
            rows = db.execute(f"""
                SELECT j.* FROM assets a LEFT JOIN {table} j
                  ON j.owner=a.owner AND j.asset=a.id
                WHERE a.owner=? AND a.id=? ORDER BY j.created DESC LIMIT 10
            """, (owner, aid)).fetchall()
        if not rows:
            raise Missing("找不到素材")
        return [self.audio_record(row) for row in rows if row["id"] is not None]

    @staticmethod
    def audio_record(row):
        return {k: json.loads(row[k]) if k in {"spec", "result"} else row[k]
                for k in row.keys() if k != "owner"}

    def add_asset(self, owner, name, data, *, source=None):
        from .media import probe
        name = str(name).replace("\\", "/").split("/")[-1][:160]
        suffix = Path(name).suffix.lower()
        if any(ord(c) < 32 or ord(c) == 127 for c in name) or suffix not in SOURCE_FILES or not data or len(data) > MAX_UPLOAD:
            raise StudioError("請使用支援的圖片、影片或音訊，單檔最多 256 MB")
        aid = uuid.uuid4().hex
        folder = self.root / "assets" / aid
        folder.mkdir(parents=True, mode=0o700)
        path = folder / SOURCE_FILES[suffix]
        try:
            with path.open("xb") as handle:
                handle.write(data)
            path.chmod(0o400)
            info = probe(path)
            kind = "image" if suffix in {".png", ".jpg", ".jpeg", ".webp"} else "video" if info["width"] else "audio"
            if kind == "image" and not info["width"]:
                raise StudioError("圖片素材無法解碼")
            if kind != "image" and not .05 <= info["duration"] <= 3600:
                raise StudioError("音訊或影片必須介於 0.05 秒與 60 分鐘")
            a = {"id": aid, "name": name, "kind": kind, "suffix": suffix, "sha256": hashlib.sha256(data).hexdigest(),
                 "bytes": len(data), **info, "source": source or {"kind": "upload"}}
            if a["source"].get("kind") == "local-simulation":
                a["preview"] = True
            with self.db() as db:
                db.execute("BEGIN IMMEDIATE")
                existing = [json.loads(r[0]) for r in db.execute("SELECT metadata FROM assets WHERE owner=?", (owner,))]
                if len(existing) >= 500 or sum(x["bytes"] for x in existing) + len(data) > 8 * 1024 ** 3:
                    raise StudioError("剪輯素材庫已達 500 件或 8 GB 上限，請移除未使用素材")
                db.execute("INSERT INTO assets VALUES(?,?,?,?)", (aid, owner, json.dumps(a, ensure_ascii=False), time.time()))
            return a
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise

    def delete_asset(self, owner, aid):
        a = self.asset(owner, aid)
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            # Historical revisions remain restorable, so all references count.
            rows = db.execute("SELECT document FROM revisions JOIN projects ON projects.id=revisions.project WHERE owner=?", (owner,))
            if any(aid in r[0] for r in rows):
                raise Conflict("素材仍被作品或歷史版本使用，無法刪除")
            if db.execute("SELECT 1 FROM speech_jobs WHERE owner=? AND asset=? AND state IN ('queued','running')",(owner,aid)).fetchone():
                raise Conflict("素材正在等待或進行台詞辨識，無法刪除")
            if db.execute("SELECT 1 FROM separation_jobs WHERE owner=? AND asset=? AND state IN ('queued','running')",(owner,aid)).fetchone():
                raise Conflict("素材正在等待或進行人聲分離，無法刪除")
            db.execute("DELETE FROM assets WHERE id=? AND owner=?", (aid, owner))
        shutil.rmtree(self.asset_path(a).parent)

    def create(self, owner, title, template, document=None, *, trusted_origin=False):
        doc = validate(document or fresh(title, template), self.assets(owner))
        pid = uuid.uuid4().hex
        now = time.time()
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if trusted_origin:
                key = digest(doc["origin"])
                old = db.execute("SELECT project FROM production_origins WHERE owner=? AND source_hash=?", (owner,key)).fetchone()
                if old:
                    return self.project(owner, old[0])
            validate(doc, {a['id']: a for a in (json.loads(r[0]) for r in db.execute("SELECT metadata FROM assets WHERE owner=?", (owner,)))})
            if db.execute("SELECT count(*) FROM projects WHERE owner=?", (owner,)).fetchone()[0] >= 100:
                raise StudioError("作品數量已達 100 件上限")
            db.execute("INSERT INTO projects VALUES(?,?,?,?)", (pid, owner, 1, now))
            db.execute("INSERT INTO revisions VALUES(?,?,?,?,?)", (pid, 1, json.dumps(doc, ensure_ascii=False), '[{"op":"create"}]', now))
            if trusted_origin:
                db.execute("INSERT INTO production_origins VALUES(?,?,?)",(owner,key,pid))
        return self.project(owner, pid)

    def create_shorts(self, owner, pid, revision, cuts):
        from .model import short_edition
        if not isinstance(cuts, list) or not 1 <= len(cuts) <= 8:
            raise StudioError("請指定 1 至 8 支短片")
        source = self.project(owner, pid)
        if type(revision) is not int or source["revision"] != revision:
            raise Conflict("原作品已更新，請重新選擇鏡頭")
        assets = self.assets(owner)
        docs = [short_edition(source["document"], cut, assets) for cut in cuts]
        if len({doc["title"].casefold() for doc in docs}) != len(docs):
            raise StudioError("短片標題不能重複")
        now = time.time()
        result = []
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM projects WHERE owner=? AND id=? AND revision=?", (owner, pid, revision)).fetchone():
                raise Conflict("原作品已更新，請重新選擇鏡頭")
            count = db.execute("SELECT count(*) FROM projects WHERE owner=?", (owner,)).fetchone()[0]
            for doc, cut in zip(docs, cuts):
                audit = {"op":"short", "source":pid, "revision":revision, **cut}
                key = uuid.uuid5(uuid.UUID(pid), digest(audit)).hex
                if not db.execute("SELECT 1 FROM projects WHERE owner=? AND id=?", (owner, key)).fetchone():
                    count += 1
                    if count > 100:
                        raise StudioError("作品數量已達 100 件上限")
                    db.execute("INSERT INTO projects VALUES(?,?,?,?)", (key, owner, 1, now))
                    db.execute("INSERT INTO revisions VALUES(?,?,?,?,?)", (key, 1, json.dumps(doc), json.dumps([audit]), now))
                result.append({"id":key, "title":doc["title"], "template":doc["template"]})
        return result

    def imported_production(self, owner, origin):
        with self.db() as db:
            row = db.execute("SELECT project FROM production_origins WHERE owner=? AND source_hash=?",(owner,digest(origin))).fetchone()
        return self.project(owner,row[0]) if row else None

    def projects(self, owner):
        with self.db() as db:
            rows = db.execute("SELECT p.*,r.document FROM projects p JOIN revisions r ON r.project=p.id AND r.revision=p.revision WHERE owner=? ORDER BY updated DESC", (owner,)).fetchall()
        return [{"id": r["id"], "revision": r["revision"], "updated": r["updated"], "title": json.loads(r["document"])["title"], "template": json.loads(r["document"])["template"]} for r in rows]

    def project(self, owner, pid, revision=None):
        identifier(pid)
        with self.db() as db:
            p = db.execute("SELECT * FROM projects WHERE id=? AND owner=?", (pid, owner)).fetchone()
            if not p:
                raise Missing("找不到作品")
            r = db.execute("SELECT * FROM revisions WHERE project=? AND revision=?", (pid, revision or p["revision"])).fetchone()
        if not r:
            raise Missing("找不到版本")
        doc = migrate(json.loads(r["document"]))
        return {"id": pid, "revision": r["revision"], "head_revision": p["revision"], "updated": r["created"], "document": doc, "hash": digest(doc)}

    def save(self, owner, pid, base_revision, doc, audit):
        identifier(pid)
        doc = validate(doc, self.assets(owner))
        if type(base_revision) is not int:
            raise StudioError("版本號無效")
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            validate(doc, {a['id']: a for a in (json.loads(r[0]) for r in db.execute("SELECT metadata FROM assets WHERE owner=?", (owner,)))})
            p = db.execute("SELECT revision FROM projects WHERE id=? AND owner=?", (pid, owner)).fetchone()
            if not p:
                raise Missing("找不到作品")
            if p[0] != base_revision:
                raise Conflict("作品已在其他視窗更新，請重新載入後再編輯")
            if base_revision >= 2000:
                raise StudioError("作品已達 2000 個版本，請另存作品繼續")
            revision, now = base_revision + 1, time.time()
            db.execute("INSERT INTO revisions VALUES(?,?,?,?,?)", (pid, revision, json.dumps(doc, ensure_ascii=False), json.dumps(audit), now))
            db.execute("UPDATE projects SET revision=?,updated=? WHERE id=?", (revision, now, pid))
        return self.project(owner, pid)

    def history(self, owner, pid):
        self.project(owner, pid)
        with self.db() as db:
            return [{"revision": r[0], "audit": json.loads(r[1]), "created": r[2]} for r in db.execute("SELECT revision,audit,created FROM revisions WHERE project=? ORDER BY revision DESC LIMIT 100", (pid,))]

    @staticmethod
    def render_quota(db, owner, now):
        try:
            limit = int(os.environ.get("CASTLE_STUDIO_DAILY_RENDER_SECONDS", "0"))
            if limit < 0:
                raise ValueError
        except ValueError:
            raise StudioError("每日輸出秒數必須為非負整數") from None
        day = int(now // 86400)
        used = db.execute("SELECT coalesce(sum(seconds),0) FROM render_admissions WHERE owner=? AND day=?",
                          (owner, day)).fetchone()[0]
        return {"day": day, "used": used, "limit": limit}

    def _admit(self, db, owner, jid, doc):
        from .model import duration
        active = db.execute("SELECT count(*),count(CASE WHEN owner=? THEN 1 END) FROM jobs WHERE state IN ('queued','running')", (owner,)).fetchone()
        if active[0] >= 64 or active[1] >= 8:
            raise Conflict("輸出佇列已滿，請等候現有工作完成")
        seconds = math.ceil(duration(doc) * len(doc["formats"]))
        now = time.time()
        quota = self.render_quota(db, owner, now)
        if quota["limit"] and quota["used"] + seconds > quota["limit"]:
            raise Conflict("超出今日輸出秒數上限，請於 UTC 午夜後再試")
        db.execute("INSERT INTO render_admissions VALUES(?,?,?,?,?)", (owner, quota["day"], jid, seconds, now))
        return now

    def enqueue(self, owner, pid, revision):
        from .model import render_warnings
        identifier(pid)
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            head = db.execute("""SELECT p.revision,r.document FROM projects p JOIN revisions r
                ON p.id=r.project AND p.revision=r.revision WHERE p.owner=? AND p.id=?""", (owner, pid)).fetchone()
            if not head:
                raise Missing("找不到作品")
            if type(revision) is not int or revision != head["revision"]:
                raise Conflict("作品已更新，請重新載入後輸出")
            old = db.execute("SELECT id FROM jobs WHERE owner=? AND project=? AND revision=?", (owner, pid, revision)).fetchone()
            if old:
                jid = old[0]
            else:
                doc = migrate(json.loads(head["document"]))
                warnings = render_warnings(doc)
                if warnings:
                    raise StudioError("；".join(warnings))
                jid = uuid.uuid4().hex
                now = self._admit(db, owner, jid, doc)
                db.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?)", (jid, owner, pid, revision, "queued", "{}", now, now))
        return self.job(owner, jid)

    def retry(self, owner, jid):
        identifier(jid)
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""SELECT j.state,r.document FROM jobs j JOIN revisions r
                ON j.project=r.project AND j.revision=r.revision WHERE j.owner=? AND j.id=?""", (owner, jid)).fetchone()
            if not row:
                raise Missing("找不到輸出工作")
            if row["state"] not in ("failed", "interrupted", "cancelled"):
                raise Conflict("只有失敗、中斷或取消的本機輸出可以重試")
            now = self._admit(db, owner, jid, migrate(json.loads(row["document"])))
            db.execute("UPDATE jobs SET state='queued',result='{}',updated=? WHERE id=?", (now, jid))
        return self.job(owner, jid)

    def cancel(self, owner, jid):
        identifier(jid)
        with self.db() as db:
            changed = db.execute("""UPDATE jobs SET state='cancelled',updated=?
                WHERE owner=? AND id=? AND state='queued'""", (time.time(), owner, jid))
            if not changed.rowcount:
                if not db.execute("SELECT 1 FROM jobs WHERE owner=? AND id=?", (owner, jid)).fetchone():
                    raise Missing("找不到輸出工作")
                raise Conflict("只能取消尚未開始的工作")
        return self.job(owner, jid)

    def queue(self, owner, before=None):
        with self.db() as db:
            db.execute("BEGIN")
            quota = self.render_quota(db, owner, time.time())
            sql = "SELECT id,project,revision,state,updated FROM jobs WHERE owner=?"
            args = [owner]
            if before:
                cursor = db.execute("SELECT updated FROM jobs WHERE owner=? AND id=?", (owner, before)).fetchone()
                if not cursor:
                    raise Missing("找不到輸出工作")
                sql += " AND (updated,id) < (?,?)"
                args.extend((cursor[0], before))
            rows = db.execute(sql + " ORDER BY updated DESC,id DESC LIMIT 51", args).fetchall()
        return {"jobs": [dict(row) for row in rows[:50]], "quota": quota,
                "next": rows[49]["id"] if len(rows) > 50 else None}

    def job(self, owner, jid):
        identifier(jid)
        with self.db() as db:
            r = db.execute("SELECT * FROM jobs WHERE id=? AND owner=?", (jid, owner)).fetchone()
        if not r:
            raise Missing("找不到輸出工作")
        return self._job_row(r)

    @staticmethod
    def _job_row(row):
        job = dict(row)
        del job["owner"]
        job["result"] = json.loads(job["result"])
        return job

    def jobs(self, owner, pid):
        identifier(pid)
        with self.db() as db:
            rows = db.execute("""SELECT j.* FROM projects p LEFT JOIN jobs j
                ON j.owner=p.owner AND j.project=p.id
                WHERE p.owner=? AND p.id=? ORDER BY j.created DESC LIMIT 20""", (owner, pid)).fetchall()
        if not rows:
            raise Missing("找不到作品")
        return [self._job_row(row) for row in rows if row["id"] is not None]

    def review(self, owner, jid, decision, note):
        from .model import text
        job = self.job(owner, jid)
        if job["state"] != "done" or decision not in ("pending", "approved", "changes"):
            raise StudioError("請先完成輸出再審核")
        result = job["result"]
        result["review"] = {"decision": decision, "note": text(note, 2000, "審片筆記"), "at": time.time()}
        with self.db() as db:
            db.execute("UPDATE jobs SET result=?,updated=? WHERE owner=? AND id=?", (json.dumps(result, ensure_ascii=False), time.time(), owner, jid))
        return self.job(owner, jid)

    def preview_plan(self, owner, pid, revision, doc, audit):
        p = self.project(owner, pid)
        if p["revision"] != revision:
            raise Conflict("作品已更新，請重新預覽")
        assets = self.assets(owner)
        doc = validate(doc, assets)
        ids = referenced_assets(doc)
        inventory = {aid: assets[aid]["sha256"] for aid in sorted(ids)}
        self.verify_inventory(owner, inventory)
        plan_id, expires = uuid.uuid4().hex, time.time() + 600
        with self.db() as db:
            db.execute("DELETE FROM plans WHERE expires<? AND applied_revision IS NULL", (time.time(),))
            db.execute("INSERT INTO plans VALUES(?,?,?,?,?,?,?,?,NULL)", (plan_id, owner, pid, revision, json.dumps(doc, ensure_ascii=False), json.dumps(audit), json.dumps(inventory), expires))
        return {"plan_id": plan_id, "revision": revision, "hash": digest(doc), "document": doc, "audit": audit, "expires": expires}

    def verify_inventory(self, owner, inventory):
        if not inventory:
            return
        ids = [identifier(aid) for aid in inventory]
        if len(ids) > 500:
            raise Missing("找不到素材")
        with self.db() as db:
            rows = db.execute(
                f"SELECT id,metadata FROM assets WHERE owner=? AND id IN ({','.join('?' for _ in ids)})",
                (owner, *ids),
            )
            assets = {row["id"]: json.loads(row["metadata"]) for row in rows}
        if len(assets) != len(ids):
            raise Missing("找不到素材")
        for aid, expected in inventory.items():
            asset = assets[aid]
            try:
                with self.asset_path(asset).open("rb") as stream:
                    actual = hashlib.file_digest(stream, "sha256").hexdigest()
            except OSError as error:
                raise Conflict("素材檔案無法讀取，必須重新匯入與預覽") from error
            if asset["sha256"] != expected or actual != expected:
                raise Conflict("素材內容已變更，必須重新匯入與預覽")

    def pending_plan(self, owner, pid):
        """Return the latest review for the current revision without extending its lease."""
        identifier(pid)
        with self.db() as db:
            row = db.execute("""
                SELECT p.id AS project, r.* FROM projects AS p LEFT JOIN plans AS r
                  ON r.project=p.id AND r.owner=p.owner AND r.revision=p.revision
                  AND r.applied_revision IS NULL AND r.expires>?
                WHERE p.id=? AND p.owner=? ORDER BY r.expires DESC, r.rowid DESC LIMIT 1
            """, (time.time(), pid, owner)).fetchone()
        if not row:
            raise Missing("找不到作品")
        if row["id"] is None:
            return None
        doc = json.loads(row["document"])
        return {"plan_id": row["id"], "revision": row["revision"], "hash": digest(doc),
                "document": doc, "audit": json.loads(row["audit"]), "expires": row["expires"]}

    def apply_plan(self, owner, pid, plan_id):
        identifier(plan_id)
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            r = db.execute("SELECT * FROM plans WHERE id=? AND owner=? AND project=?", (plan_id, owner, pid)).fetchone()
            if not r:
                raise Missing("找不到已審核的剪輯計畫")
            if r["applied_revision"] is not None:
                revision = r["applied_revision"]  # lost-response retry: same result, no new write
            else:
                p = db.execute("SELECT revision FROM projects WHERE id=? AND owner=?", (pid, owner)).fetchone()
                if not p or p[0] != r["revision"] or r["expires"] <= time.time():
                    raise Conflict("剪輯計畫已過期或作品已改變，請重新預覽")
                if p[0] >= 2000:
                    raise StudioError("作品已達版本上限")
                self.verify_inventory(owner, json.loads(r["assets"]))
                validate(json.loads(r["document"]), self.assets(owner))
                revision, now = p[0] + 1, time.time()
                db.execute("INSERT INTO revisions VALUES(?,?,?,?,?)", (pid, revision, r["document"], r["audit"], now))
                db.execute("UPDATE projects SET revision=?,updated=? WHERE id=?", (revision, now, pid))
                db.execute("UPDATE plans SET applied_revision=? WHERE id=?", (revision, plan_id))
        return self.project(owner, pid, revision)
