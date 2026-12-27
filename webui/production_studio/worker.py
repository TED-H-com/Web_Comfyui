"""One durable CPU render lane; never competes for the generation GPU."""
from __future__ import annotations

import fcntl
import json
import shutil
import threading
import time

from .media import render
from .model import StudioError

_guard = threading.Lock()
_active: dict[tuple[str, str], bool] = {}


def process_queue(store):
    with (store.root / "render.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        # A prior process can only leave a running row after releasing this lock.
        # Interrupted local work is explicit; no paid provider task is touched.
        with store.db() as db:
            db.execute("UPDATE jobs SET state='interrupted',result=?,updated=? WHERE state='running'", (json.dumps({"error": "服務重啟中斷本機輸出；可重試這一版本"}), time.time()))
        while True:
            with store.db() as db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT * FROM jobs WHERE state='queued' ORDER BY created LIMIT 1").fetchone()
                if not row:
                    return
                job = dict(row)
                db.execute("UPDATE jobs SET state='running',updated=? WHERE id=?", (time.time(), job["id"]))
            folder = store.root / "renders" / job["id"]
            staging = store.root / "renders" / (job["id"] + ".partial")
            try:
                if shutil.disk_usage(store.root).free < 2 * 1024 ** 3:
                    raise StudioError("磁碟可用空間不足 2 GB，請先釋放空間")
                shutil.rmtree(staging, ignore_errors=True)
                p = store.project(job["owner"], job["project"], job["revision"])
                result = render(p["document"], store.assets(job["owner"]), store.asset_path, staging)
                result["document_hash"] = p["hash"]
                result["revision"] = job["revision"]
                (staging / "edit.json").write_text(json.dumps(p, ensure_ascii=False, indent=2))
                (staging / "receipt.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
                # A crash after publish/before DB update is reconciled by explicit retry.
                if folder.exists():
                    shutil.rmtree(folder)
                staging.rename(folder)
                state = "done"
            except Exception as error:
                result = {"error": str(error) if isinstance(error, StudioError) else "本機輸出失敗；請檢查素材或重試"}
                state = "failed"
                shutil.rmtree(staging, ignore_errors=True)
            with store.db() as db:
                db.execute("UPDATE jobs SET state=?,result=?,updated=? WHERE id=?", (state, json.dumps(result, ensure_ascii=False), time.time(), job["id"]))


def start_lane(store, lane, process):
    """One thread per root and queue. A concurrent enqueue requests another pass."""
    key = (str(store.root), lane)
    with _guard:
        if key in _active:
            _active[key] = True
            return
        _active[key] = False

    def work():
        try:
            while True:
                acquired = process(store) is not False
                pending = False
                if acquired:
                    # Check after unlocking, including requests from other processes.
                    table = {"render": "jobs", "speech": "speech_jobs", "separation": "separation_jobs"}[lane]
                    with store.db() as db:
                        pending = db.execute(
                            f"SELECT 1 FROM {table} WHERE state='queued' LIMIT 1"
                        ).fetchone() is not None
                with _guard:
                    if not pending and not _active[key]:
                        del _active[key]
                        return
                    _active[key] = False
        except BaseException:
            with _guard:
                _active.pop(key, None)
            raise

    try:
        threading.Thread(target=work, name=f"castle-studio-{lane}", daemon=True).start()
    except BaseException:
        with _guard:
            _active.pop(key, None)
        raise


def ensure_worker(store):
    start_lane(store, "render", process_queue)
