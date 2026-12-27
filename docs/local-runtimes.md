# Local runtime verification

Run these commands as the service owner in the same environment and home as the console. Use Python 3.11 or later. Recheck after upgrading a model, worker, interpreter or endpoint. Keep the resulting machine receipts outside Git.

* For the pinned local Ollama server, run `python3 scripts/qualify_local.py --ollama http://127.0.0.1:18234`. Use the same loopback URL in the console. The check performs real inference. If a request ends ambiguously the shared GPU lock retains an adjacent `.ollama-pending` marker. Do not retry. Drain the queue, stop the dedicated runtime and confirm all its workers have exited. Only then remove that specific marker while holding the same exclusive GPU file lock. Restart and verify the unloaded state before reopening the queue.
* For IndexTTS 2.5, export `CASTLE_INDEXTTS_SOURCE_DIR`, `CASTLE_INDEXTTS_MODEL_DIR` and `CASTLE_INDEXTTS_PYTHON` for the standalone verifier. Use `python3 scripts/qualify_local.py --authorized-wav /path/to/authorized.wav` with a recording you have permission to use. The worker requires the pinned dependencies and offline sandbox. Success is specific to this installation.
* For LTX 2.5, use `umask 077` and run `python3 scripts/activate_ltx25.py > ~/ltx25.json` with the reviewed templates installed. Exit status 2 means activation is withheld. The owner must review the license, set `owner_accepted_ltx_2_5` to true and supply independent SHA-256 pins for every required model. Keep the receipt private with `chmod 600 ~/ltx25.json`. With all local weights present, run `python3 scripts/activate_ltx25.py --receipt ~/ltx25.json --enable`. The command verifies and installs three workflows. It neither downloads weights nor qualifies execution.

## 本機執行驗證

請用服務帳號和相同的環境執行上列指令。文字模型與語音模型都要通過真實推論，升級後請重新驗證。若文字請求結果不明，先排空佇列並確認專用服務及工作程序全部退出，持有同一把 GPU 排他鎖時才可移除對應的待確認標記。切勿自動重送。

LTX 2.5 預設停用。擁有者確認授權並從獨立來源填入所有權重雜湊後，才可使用上列啟用指令安裝三份工作流。安裝成功不代表已通過生成驗證。
