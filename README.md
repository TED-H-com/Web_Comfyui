# Web_Comfyui

**v1.1.1** · [Releases](https://github.com/TED-H-com/Web_Comfyui/releases) · [Changelog](CHANGELOG.md) · [Guide site](https://ted-h-com.github.io/Web_Comfyui/) · [Interactive demo](https://ted-h-com.github.io/Web_Comfyui/demo/) · [繁體中文](README.zh-TW.md)

Offline Qwen speech recognition uses a dedicated CPU environment. [Qualify the updated model and runtime](docs/qwen-asr.md) when upgrading.

A local Web UI for a separately installed ComfyUI. Manage characters, media, workflows and generation jobs from one console. Models, custom nodes, accounts and personal media are not bundled. The interface and guide site support Traditional Chinese and English.

## Features

- **Images:** Z-Image and Qwen 2.1 text-to-image, instruction editing, character portraits, angle references and subject-preserving background compositing. Each path needs its documented models and nodes.
- **Video:** image-to-video, first/last-frame video, dance, face replacement, lip sync, loops and H3 native-audio video forms.
- **Voice:** local speech generation, voice cloning, presentation narration and a voice library; the IndexTTS 2.5 adapter remains gated pending inference qualification. Optional voice runtimes must be installed separately.
- **Music:** explicit MiniMax-Music3 and YuE2 local forms, plus workflow-library sources such as StarCandyMusic. Models and runtimes are installed separately; the three new audio tools have guides but no public recorded demos. See [sources and qualification](docs/audio-model-integration.md).
- **Characters:** reference photos, character workspaces, portrait composition and user-managed media collections. Creating a character record does not train a model.
- **Compute placement / hosted lanes:** Local, Google Colab, AutoIP, Comfy Cloud and RunningHub. Availability depends on the feature, recipe, account and backend readiness. Estimates and job journals track submissions; a listed provider does not qualify every workflow.
- **Workflow library:** 248 entries with 46 downloadable graphs, plus recipes and upstream references. Inspect source revisions, models, nodes, licenses and validation level before use.
- **Guides:** 26 source-backed tool guides, plus character creation, with node graphs or explicitly labelled service-process diagrams. Guide-only tools clearly disable generation demos.

The [static demo](https://ted-h-com.github.io/Web_Comfyui/demo/) contains 107 prepared cases. It uses the app's forms, a simulated Demo Disk and labelled progress; it never queues generation, reads your local files or calls providers. Recorded runs and prepared interface examples are labelled separately. Prepared media does not verify the displayed workflow. [Provenance](webui/docs/examples/provenance.json) records the actual engine and CPU/GPU device. The hardware selector is a planning estimate, not a benchmark; two GPUs do not pool their VRAM.

## Start locally

Use Python 3.11+ on native Linux. WSL2 is an unverified target; if trying it, run both applications in the same Linux distribution, with source and state on a Linux filesystem. This launcher does not support native Windows or macOS.

1. Install ComfyUI separately following its [official guide](https://docs.comfy.org/installation/manual_install). From its own Python environment, run `python main.py --listen 127.0.0.1 --port 8188`. Confirm that http://127.0.0.1:8188 opens the node editor and leave it running.
2. In a separate terminal, extract the [main source ZIP](https://github.com/TED-H-com/Web_Comfyui/archive/refs/heads/main.zip) and enter that folder, or clone with Git:

```bash
git clone https://github.com/TED-H-com/Web_Comfyui.git
cd Web_Comfyui
```

In either source folder, create the Web UI environment. This preserves an existing `.env`:

```bash
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-webui.txt
if [ ! -e .env ] && [ ! -L .env ]; then
  (umask 077; set -C; cat .env.example > .env)
fi
```

The version must be 3.11 or newer. Edit `COMFY_HOME` in `.env` to match your ComfyUI installation (default `~/comfyui`), then run:

```bash
.venv/bin/python run.py --check
.venv/bin/python run.py
```

3. Open http://127.0.0.1:8190 and set a local administrator password of at least eight characters. Setup signs you in; there is no preset username or password.

`--check` reports basic dependencies and loopback ComfyUI connectivity without installing software or running models. Passing it does not qualify a workflow or prove GPU generation. Ctrl+C stops the UI; ComfyUI is managed separately. [Installation and troubleshooting](docs/installation.md).

`install.sh` is a separate advanced, hardware-specific ComfyUI provisioner for the pinned Blackwell/CUDA stack. It changes dependencies, nodes, patches and workflow links; it is not required for this quick start. Optional flags provision model assets and Ollama components. [Review its scope first](docs/installation.md#optional-advanced-provisioner).

## Verification status

Verified on native Linux with the automated CPU test suite and browser tests. Not yet verified: WSL2, and end-to-end runs on a real GPU for this exact release. Treat both as unverified until a later release note says otherwise.

Historical demo receipts describe only their recorded engines, devices and workflows. They do not qualify all features or an end-to-end GPU run of v1.1.1. Static graph checks and simulated provider tests do not prove GPU execution.

## Preview

The Colab-hosted VOICE lane is **Preview / 試演模式**. It has not passed qualification, is labelled `Preview / 試演模式` in the console (`Preview mode` in the English interface), is available to admins only, and never starts on its own. It requires explicit administrator action and environment qualification; missing pinned dependencies fail closed. Local voice generation is a regular feature with its own dependencies. See [Colab setup and limits](docs/colab.md).

## Use the workflow library

Open **工作庫 / Workflow library**, filter by category, source or content type, and inspect a card's requirements and license.

| Label | Meaning |
| --- | --- |
| 可下載工作流 | A local JSON is available to download. |
| 方法與參數 | A recipe with settings and prerequisites, not an executable graph. |
| 上游參考 | An upstream link; no JSON is bundled. |

**檢查 ComfyUI 節點與模型** compares registered nodes and recognized loader options against ComfyUI. Missing and unknown checks remain distinct; a match does not verify weight integrity, memory capacity or render quality. **載入 ComfyUI** saves a visual graph for the native editor without queuing it or installing dependencies. Identical reimports succeed; conflicting saved graphs are not overwritten. App generation forms usually compile their own graphs, separately from community JSON. [First workflow](docs/getting-started.md) · [Coverage and limits](docs/workflow-coverage.md).

## External services and keys

The product runs without any external key. Local ComfyUI still needs the models and nodes for the chosen workflow. Optional APIs, hosted accounts and voice installations require your explicit setup; no sibling project is searched for credentials. Provider accounts for AutoIP, Comfy Cloud and RunningHub are configured in the console with your own credentials; there are no fixed environment-key names for them. No single key enables every workflow.

`run.py` parses **only this checkout's `.env`**, using simple `KEY=VALUE` assignments. It does not execute shell commands or expand `$VARIABLES`; do not `source` it. Existing process environment settings take precedence, including public/legacy aliases. Restart the UI after edits, or use a one-line process setting below. Replace placeholders locally; these commands set configuration, while OAuth clients, callbacks, controllers and accounts still need their documented setup. Google Drive needs both client credentials; register the local callback or set your registered callback explicitly. `WEB_COMFYUI_*` names map to legacy `CASTLE_*` names at startup.

| Variable | Purpose and empty behavior | One-line launch example |
| --- | --- | --- |
| `OPENAI_API_KEY` | OpenAI post generation; empty leaves it off unless the explicit secrets file supplies a key. | `OPENAI_API_KEY='<your-key>' .venv/bin/python run.py` |
| `GEMINI_API_KEY` | Gemini post generation; empty leaves it off unless the explicit secrets file supplies a key. | `GEMINI_API_KEY='<your-key>' .venv/bin/python run.py` |
| `WEB_COMFYUI_VOICE_LAB_ENV` | Explicit local KEY=VALUE secrets file for those two APIs; empty skips it. | `WEB_COMFYUI_VOICE_LAB_ENV='/absolute/private/api-settings' .venv/bin/python run.py` |
| `WEB_COMFYUI_GOOGLE_CLIENT_ID` | Google Drive OAuth client ID; empty disables Drive OAuth. | `WEB_COMFYUI_GOOGLE_CLIENT_ID='<your-client-id>' .venv/bin/python run.py` |
| `WEB_COMFYUI_GOOGLE_CLIENT_SECRET` | Google Drive OAuth client secret; empty disables Drive OAuth. | `WEB_COMFYUI_GOOGLE_CLIENT_SECRET='<your-client-secret>' .venv/bin/python run.py` |
| `WEB_COMFYUI_GOOGLE_REDIRECT_URI` | Registered Google Drive callback; empty uses the local callback, with OAuth off unless client credentials are set. | `WEB_COMFYUI_GOOGLE_REDIRECT_URI='<your-registered-callback>' .venv/bin/python run.py` |
| `WEB_COMFYUI_BREEZY_URL` | Separately installed BreezyVoice endpoint; empty disables this voice backend. | `WEB_COMFYUI_BREEZY_URL='http://127.0.0.1:8231' .venv/bin/python run.py` |
| `WEB_COMFYUI_COLAB_PYTHON` | Absolute Python path for the separately installed Colab controller; empty disables its bridge. | `WEB_COMFYUI_COLAB_PYTHON='/absolute/path/to/colab-controller/bin/python' .venv/bin/python run.py` |
| `AISISTER_BASE` | Explicit scene-art service origin; empty leaves the remote worker unconfigured and off by default. | `AISISTER_BASE='<your-service-origin>' .venv/bin/python run.py` |
| `WEB_COMFYUI_AUTOIP_WEBHOOK_ACCOUNT_ID` | Optional AutoIP webhook account mapping; leave the empty example commented to retain `local-autoip`. An active empty ID is invalid. | `WEB_COMFYUI_AUTOIP_WEBHOOK_ACCOUNT_ID='<your-account-id>' .venv/bin/python run.py` |
| `WEB_COMFYUI_AUTOIP_WEBHOOK_URL` | Optional AutoIP callback URL; empty omits the callback. | `WEB_COMFYUI_AUTOIP_WEBHOOK_URL='<your-callback-url>' .venv/bin/python run.py` |
| `WEB_COMFYUI_ACCESS_TEAM_DOMAIN` | Optional Cloudflare Access team verification; empty disables this identity source. | `WEB_COMFYUI_ACCESS_TEAM_DOMAIN='<your-team-domain>' .venv/bin/python run.py` |
| `WEB_COMFYUI_CANONICAL_WEB_ORIGIN` | Optional canonical browser origin; empty leaves canonical redirects off. | `WEB_COMFYUI_CANONICAL_WEB_ORIGIN='<your-ui-origin>' .venv/bin/python run.py` |
| `WEB_COMFYUI_ALLOWED_ORIGIN_HOSTS` | Additional allowed browser hosts; empty keeps the loopback defaults. | `WEB_COMFYUI_ALLOWED_ORIGIN_HOSTS='<your-ui-host>' .venv/bin/python run.py` |
| `WEB_COMFYUI_OPERATOR_EMAIL` | Optional restricted-tool operator identity; empty adds no account identity (local admin still works). | `WEB_COMFYUI_OPERATOR_EMAIL='<your-operator-identity>' .venv/bin/python run.py` |
| `WEB_COMFYUI_CLAUDE_CLI` | Optional authenticated Claude CLI for post generation; empty disables this choice. | `WEB_COMFYUI_CLAUDE_CLI='/absolute/path/to/claude' .venv/bin/python run.py` |
| `WEB_COMFYUI_POST_OPENAI_MODEL` | OpenAI model selector; leave the empty example commented to retain `gpt-4o-mini`. No key means no API call. | `WEB_COMFYUI_POST_OPENAI_MODEL='<your-model>' .venv/bin/python run.py` |
| `WEB_COMFYUI_POST_GEMINI_MODEL` | Gemini model selector; leave the empty example commented to retain `gemini-2.5-flash`. No key means no API call. | `WEB_COMFYUI_POST_GEMINI_MODEL='<your-model>' .venv/bin/python run.py` |

The scene-art service remains off by default and requires its separate worker activation, manifest and restricted token file. An origin alone does not start it. A webhook URL alone does not configure an AutoIP account. Keep the UI and ComfyUI listeners on loopback; origin settings do not change that binding. Optional referral links on the guide site disclose their referral codes and relationship: [AutoIP](docs/autoip-cloud-demo.md) · [RunningHub](docs/runninghub-referral.md).

## Your configuration and data

Persistent state defaults to `~/.local/share/web-comfyui`, cache to `~/.cache/web-comfyui`, and temporary files to the cache's `tmp` directory on disk. `WEB_COMFYUI_DATA_DIR`, `WEB_COMFYUI_CACHE_DIR` and `WEB_COMFYUI_TMP_DIR` override them. Generated media goes to ComfyUI's configured output directory. Keep `.env`, credentials, databases and personal character/voice/media assets out of Git. The reviewed, hash-pinned public documentation examples are a limited exception, not a runtime-data directory exception.

Optional local runtimes use explicit settings. Leave the commented empty IndexTTS examples in `.env.example` commented unless supplying a real path; an active empty path does not select its default. These settings do not install models, start a runtime or prove inference quality.

| Variable | Purpose and unset/empty behavior |
| --- | --- |
| `WEB_COMFYUI_LOCAL_TEXT_URL` | Explicit loopback Ollama HTTP origin, such as `http://127.0.0.1:18134`; unset or empty disables probes and local-text requests. Requires the pinned `qwen3.8:27b-q4_K_M` model on an already-running service. |
| `WEB_COMFYUI_INDEXTTS_PYTHON` | Absolute executable path for a separate IndexTTS Python environment; unset leaves IndexTTS unavailable. |
| `WEB_COMFYUI_INDEXTTS_SOURCE_DIR` | Absolute path to the clean source checkout pinned in `webui/index_tts.py`; unset leaves IndexTTS unavailable. |
| `WEB_COMFYUI_INDEXTTS_MODEL_DIR` | Absolute directory containing the files and receipt pinned by `webui/index_tts_lock.json`; unset uses `~/comfyui/models/tts/indextts-2.5`. Missing or changed files leave the runtime unavailable. |
| `WEB_COMFYUI_INDEXTTS_WORKER` | Optional absolute worker-script override; unset uses this checkout's `scripts/indextts_worker.py`. Normally leave it unset. |
| `WEB_COMFYUI_REEL_VOICE_LAB_ROOT` | Optional existing directory containing the Reel voice runtime and `refs.json`; unset or empty follows the configured video source link's parent. It does not resume a schedule by itself. |

IndexTTS runs through the separately installed `comfy_nodes/castle_indextts` node and requires Linux bubblewrap plus its isolated dependencies. Configure the same paths for the ComfyUI process using the corresponding `CASTLE_INDEXTTS_*` names; `run.py` translates public aliases for the UI process, but does not reconfigure an independently running ComfyUI. The internal offline-worker launch marker is set by the parent process, not a user activation option. A ready installation remains distinct from a verified speech-generation run.

For daily use, start ComfyUI and run `.venv/bin/python run.py` from this checkout. Preserve your environment and data when updating; follow the [Git and ZIP upgrade instructions](docs/installation.md#daily-use-and-updates).

## Development

Use `make lint`, `make typecheck`, `make test` and `make check` as the standard development commands. See [development setup and checks](docs/development.md). Build the guide with `python3 scripts/build_docs.py`; publication also requires `python3 scripts/check_public_release.py --root .site` and `python3 scripts/check_public_release.py`.

## License

WebUI source is GPL-3.0: [LICENSE](LICENSE). Third-party workflows, model weights, custom nodes and runtimes retain their own licenses. See [NOTICE.md](NOTICE.md), [workflow source coverage](docs/workflow-coverage.md) and the pinned source manifests. Do not infer redistribution permission from a catalog link.

### Local editor and transcription

After signing in as an administrator or operator, open **Edit & export** at `#/edit`. Use FFmpeg and ffprobe with H.264/AAC and libass. Upload local media, choose shots, trim and approve them, add SRT/VTT captions and export MP4. Each saved revision is checked before rendering. Data stays under the configured data directory. No publication service is connected.

- `WEB_COMFYUI_STUDIO_DAILY_RENDER_SECONDS` sets the local render allowance in seconds (unset means uncapped).
- `WEB_COMFYUI_STUDIO_ASR_PYTHON` selects a separate Python 3.11+ environment with OpenAI Whisper and CPU PyTorch. Set `WEB_COMFYUI_STUDIO_ASR_CACHE` to the pre-downloaded weights folder and `WEB_COMFYUI_STUDIO_ASR_MODEL` to tiny, base, small or medium. Timestamped speech can be previewed as subtitles.
- `WEB_COMFYUI_STUDIO_QWEN_ASR_PYTHON` and `WEB_COMFYUI_STUDIO_QWEN_ASR_MODEL_DIR` select the isolated Qwen ASR runtime and verified model directory. This engine returns untimed text only. See [local processing](docs/local-editing.md). Leave unused settings commented out.

[Local runtime verification and LTX activation](docs/local-runtimes.md)
