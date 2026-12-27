# Changelog

Notable changes to Web_Comfyui are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.1.1] - 2026-12-27

### Qwen ASR

- Migrated offline Qwen ASR to native Transformers with a pinned CPU build. A new runtime receipt is required. Whisper and saved transcripts remain available.
- 離線辨識改用原生 Transformers 與固定版本的 CPU 套件，移除獨立網頁服務等相依項。升級後需要重新驗證。既有轉錄與 Whisper 不受影響。


## [1.1.0] - 2026-12-27

### Added

- Local media import, shot ordering, trims, offline speech, subtitle preview and reviewed MP4 export. Saved revisions survive restarts.
- 加入本機素材、鏡頭排序、裁切、離線辨識、字幕預覽與審片後 MP4 輸出。重啟後可讀回歷史版本。

- MiniMax-Music3 and YuE2 creation forms and local workflow adapters.
- Pinned local Qwen text and IndexTTS adapters, with console dispatch disabled until runtime qualification is complete. Installed files alone do not enable inference.


### Fixed

- The guide and demo pages declare a site icon. Browsers no longer request a missing
  `/favicon.ico` and log a 404 on every page view.

## [1.0.0] - 2026-12-23

First formal release: a local Web UI for a separately installed ComfyUI, with Traditional Chinese
and English interfaces and a static guide and demo site.

### Features

- Image forms: Z-Image and Qwen 2.1 text-to-image, instruction editing, identity portraits, angle
  references and subject-preserving background composition.
- Video forms: image-to-video, first/last frames, dance, face replacement, lip sync, loops and H3
  native-audio video.
- Local voice generation, voice cloning, presentation narration and a voice library, each with its
  own optional runtime dependencies.
- Character reference photos, workspaces, portrait composition and media management.
- Compute placement for local, Google Colab, AutoIP, Comfy Cloud and RunningHub, with readiness per
  feature and recipe, account settings, estimates and job tracking. Listing a platform does not
  qualify every workflow on it.
- A workflow library with 248 entries and 46 downloadable graphs.
- A static site with 23 tool guides plus character creation and 107 prepared demo cases. The site
  never runs live generation and never calls a provider.
- Complete English mode on the compute screens, including server reason texts and labels built
  from several parts.
- Standard development commands: `make lint`, `make typecheck`, `make test` and `make check`, shared
  with CI through one CPU suite manifest. The time limit of `make test` is configurable.

### Security and reliability

- One filesystem containment helper (`webui/safe_paths.py`) guards upload, import, gallery,
  character, wardrobe, thumbnail, voice-over and hosted job paths. Data roots reached through a
  symlink, for example a media folder on another disk, stay supported. Rename, replace and delete
  act on the directory entry itself and never follow a link.
- Outbound fetches use one egress guard that judges IPv4 addresses carried inside IPv6 by the
  embedded address. Outbound TLS clients require TLS 1.2 or newer.
- Mutating requests need an allow-listed `Origin`, and the loopback origin follows the port the
  server listens on. Forwarding headers are trusted only from a loopback peer, and the session
  cookie is `Secure` on every non-local lane.
- Workers retry a transient SQLite lock while opening their stores instead of exiting. No
  transaction body is ever replayed. Provider store migrations are serialised across processes.
- Presenter voice requests are at-most-once across a crash, and two processes answering the same
  request return the same batch.
- Colab admission fails closed on the host, before any GPU is allocated. A missing, empty,
  unreadable, linked or malformed verified catalogue refuses sessions and native jobs. A runner that
  differs from the approved bundles is refused. An interrupted approval refuses all Colab work
  until the backup is restored.
- Compute routes keep answering when ComfyUI returns a truncated, malformed, empty or failed node
  list, and show Local as unavailable. The tool list answers such a failure with a plain refusal,
  and the studio offers a retry instead of a reload. Opening the page and the readiness refresh
  button always read the current node list. Every `/api/compute` answer is `private, no-store`.
- Voice library files, experimental wardrobes and refused uploads are contained and cleaned up. A
  failed request removes only the files it created itself.
- The compute settings sheet keeps keyboard focus inside it while an action such as a connection
  test runs, so Escape still closes it. Closing the sheet returns focus to the control that opened
  the menu.
- Guarded voice results carry a signed ownership receipt.
- All code-scanning findings were fixed in code. None were dismissed.

### Performance (measured)

| Area | Before | After |
| --- | --- | --- |
| Queue scan, 250 completed and 10 pending jobs | 14.08 ms, 261 connections | 1.01 ms, 1 connection |
| Masked WebSocket frame, 524,291 bytes | 15.59 ms | 0.34 ms |
| Colab audio preparation, 64 MiB | 70.1 ms, 89,964 KiB peak RSS | 46.8 ms, 27,008 KiB peak RSS |
| Guide site hero image on mobile | 296,614 bytes | 96,650 bytes |

Figures come from the project's benchmark scripts on one development machine. They show the size
of each change, not a guarantee for other hardware.

### Preview / 試演模式

- The Colab-hosted voice lane is **Preview / 試演模式**: labelled in the console, available to
  administrators only, never selected automatically, and not yet qualified.
- The Colab runner shipped in this release has not been run on real Colab hardware. Treat every
  Colab path as unverified. On an install that has a verified catalogue, Colab jobs are refused on
  the host, before any GPU allocation, until an administrator approves the runner with
  `python3 scripts/colab_runner_repin.py --apply`. An install without a catalogue has no approval
  record to compare against: it refuses sessions and native jobs, and ordinary jobs run the shipped
  runner as it is. See `docs/colab.md`.

### Verification status

Verified on native Linux with the automated CPU test suite and browser tests. Not yet verified:
WSL2, and end-to-end runs on a real GPU for this exact release.

已驗證：原生 Linux 上的自動化 CPU 測試與瀏覽器測試。尚未驗證：WSL2，以及本版本在真實 GPU 上的完整執行。

### Upgrade notes

- Use Python 3.11 or newer on native Linux, with ComfyUI installed and running separately.
- Keep the existing `.env`, virtual environment and application data when upgrading. Install the
  changed requirements, run `run.py --check`, then start `run.py`.
- No external key is required. Optional integrations are listed by name in `.env.example`.
- Close every Colab session before upgrading. Sessions opened by an older version are not checked
  again.
- Approving the Colab runner changes every bundle id. Local measurements are kept. RunningHub,
  Comfy Cloud and AutoIP readiness and quote records need to be confirmed again.

[Unreleased]: https://github.com/TED-H-com/Web_Comfyui/compare/v1.1.1...HEAD
[1.1.1]: https://github.com/TED-H-com/Web_Comfyui/releases/tag/v1.1.1
[1.1.0]: https://github.com/TED-H-com/Web_Comfyui/releases/tag/v1.1.0
[1.0.0]: https://github.com/TED-H-com/Web_Comfyui/releases/tag/v1.0.0
