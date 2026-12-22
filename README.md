# Web_Comfyui

Explore 107 prepared cases in the [interactive demo](https://ted-h-com.github.io/Web_Comfyui/demo/). Choose a case, inspect its inputs and run the simulation to see the recorded result or labeled interface example. For a seven-second photo sequence, try four stills with cuts at 1.75, 3.50 and 5.25 seconds in your own editor. The static demo does not render video.

[Unified compute placement and multi-step production](docs/compute-platforms.md) keep task controls in one Web UI across local ComfyUI, Colab, AutoIP, Comfy Cloud and RunningHub. Remote availability is checked per feature and configured recipe; showing a provider does not imply every model has been deployed or GPU-tested there.

The installed app also includes [character portrait composition](docs/character-portraits.md): Qwen 2.1 identity-image conditioning, separate anime/realistic clothing references, scene and pose choices, and compact previews.

Five lanes, in short:

- **Local** is the reference lane. Every catalog workflow runs on your own ComfyUI. Hosted time estimates start from your own completed Local runs or an estimate the owner enters; the repository ships no measurements.
- **Google Colab** opens one work session per connected Google account. Real-account video jobs (dance and video replace) completed on A100 work sessions on 2026-11-13. Voice on Colab is not available yet: the voice environment still fails to build there, and this repository does not ship the pinned VoxCPM wheel, so that environment fails closed (`voice_env_mismatch`). See [Colab](docs/colab.md).
- **AutoIP** quotes credits before dispatch and settles afterwards. Real-account dance generations completed on 2026-11-11 and 2026-11-12. Identity similarity to Local varies by character. The seven media operations are covered by contract and synthetic tests in CI.
- **Comfy Cloud** takes your own API key and submits the same graph bundle through the `/api/v2` jobs and assets API, after an object-info readiness check. Real-account dance jobs completed on 2026-11-11 and 2026-11-12. The API reported settlement as pending, so the UI shows an estimate until the provider reports an actual cost.
- **RunningHub** takes your own membership API key and runs the same graph through its ComfyUI-compatible API (`/proxy-plus/` prompt, object info, upload, history, queue and interrupt) plus an account-status check. A real-account calibration produced 8 of 8 outputs on 2026-11-12. Identity similarity to Local ranged from close to clearly lower for realistic characters, and anime characters drifted toward a realistic face, so identity parity with Local is not reached yet.

Since 2026-11-10 the installed app adds Colab work sessions and an independent lease sweeper, cross-lane graph bundles with readiness checks, estimates and a local journal, a provider console for bring-your-own keys, and hosted readiness and inventory checks. [Compute platforms](docs/compute-platforms.md) is the current description. The [upstream audit](docs/workflow-audit/README.md) remains a historical snapshot from 2026-11-10.

A local front end for your own ComfyUI: image and video forms, a searchable workflow library, generation queues, and user-managed character, voice and media collections. Use the top-right **繁中 / English** control to switch the interface language on the documentation site or in the installed app.

[Project overview](https://ted-h-com.github.io/Web_Comfyui/) · [Interactive demo](https://ted-h-com.github.io/Web_Comfyui/demo/) · [Install locally](docs/installation.md) · [繁體中文安裝與操作](README.zh-TW.md)

The website root introduces the project and installation choices. Its **`./demo/` interactive demo is not a live generation service**: it uses the same interface and forms as the app, with 23 source-backed feature guides. Each tool has two help buttons: **查看流程與模型** explains its actual builder, models and defaults; **查看 ComfyUI 範本與節點** opens its node diagram. Diagrams distinguish actual ComfyUI graph structure from explanatory service-process diagrams.

The demo is a closed loop: it never reads your files and never generates anything live. Each generation tool opens with a strip of prerecorded cases starring four fictional adult demo characters (two women and two men; two realistic, two anime), with three supporting fictional performers in the source material. Picking a case fills the form, and **Generate (demo)** reveals that case's result after labeled simulated progress. An upload slot opens a simulated demo disk of prepared photos, scenes, videos and voices; the library picker and the listed demo URLs offer the same materials, and dropped files are refused. Picking a different material switches to the case that uses it; a combination that was never run is explained instead of generated. Background replacement shows whole-scene changes: each of the four characters in three scenes, realistic characters with real scenes and anime characters with anime scenes. Character creation accepts only demo character photos and opens a session workspace with that character's cases and voice; characters remain in memory until deletion, clearing or refresh, no database is written and no model is trained. The site does not queue work, run models, upload files or call providers.

Recorded cases are actual ComfyUI runs whose execution evidence is tied to the correct workflow. Prepared cases are labeled, name the engine or recorded run that actually produced their media, and do not claim the displayed workflow was tested. Twenty-five original synthetic voice tracks were rendered locally with VoxCPM2 on CPU, with no private recordings: Chinese greetings and cloned-voice continuations for the four demo characters, two English greetings with continuations, a male station announcement, three slides of a mountain-scenery presentation and the earlier set of nine female clips. The voice library lists the demo characters' voices for auditioning and selection. [Demo provenance](webui/docs/examples/provenance.json) records the reviewed assets and execution evidence. Publication permits only explicitly pinned bytes and paths; personal/runtime media remains excluded. See [the site guide](docs/site.md) and [the voice examples](docs/voice-examples.md).

The working application runs on **your computer**, with a separately installed ComfyUI. Models, custom nodes, accounts, personal media and API credentials are not bundled.

**Reference blending now preserves the original subject:** SAM3 creates a subject mask and composites the original person over your second image as the background. It does not redraw the face, change clothes or add lighting/shadows. See the [model setup, actual GPU example and pixel comparison](docs/subject-blend.md). Recorded demos display labeled simulated progress before revealing their results.

The demo's hardware selector offers no NVIDIA GPU, common 8/12/16/24/32 GB VRAM tiers, and two 24 GB cards. These are planning estimates, not measured minimums or benchmarks; two 24 GB cards are not treated as a pooled 48 GB device. Selecting a profile changes only the static demo's availability hints, never your installed app's configuration or permissions. Choosing **AutoIP** enables all 23 demo forms for exploration; real cloud support remains limited to available provider services and implemented integrations. The [cloud/demo guide](docs/autoip-cloud-demo.md) explains those boundaries and discloses referral code `TEDH2FND` used by the optional AutoIP registration link and QR code. The RunningHub card uses referral code `qqgzxufp` and the link `https://www.runninghub.ai?inviteCode=qqgzxufp`; the disclosure is in [docs/runninghub-referral.md](docs/runninghub-referral.md).

## Try a case or follow your own job

If the hardware menu marks a case unavailable, select **AutoIP · cloud demo**
to see the prepared result without signing up or spending credits. The phone
illustration is a reviewed 96,650-byte WebP. Larger screens keep the original
296,614-byte image.

In the installed app, choose a recipe and a compatible provider in the
compute console. Check the estimate before submitting. The journal keeps
the original request ID if a reply is lost. Return to that job to check
its status. The preview stream uses the signed-in viewer's job access.
Verified local outputs enter the library as they arrive. Late results
appear once, and refreshing the character list preserves your first input.

The pipeline worker reads eligible jobs in one SQLite snapshot. With 250
completed and 10 pending jobs, one poll opened 1 connection instead of 261.
Over 15 local runs after two warmups, median polling time fell from 14.08 to
1.01 ms. Model execution and network time were outside this measurement.

## Start locally

Use **Linux or WSL2 and Python 3.11+**. Under WSL2, run both applications in the same Linux distribution. Native Windows and macOS are not supported by this launcher.

**1. Start ComfyUI.** Follow the [official installation guide](https://docs.comfy.org/installation/manual_install) if needed. From its own environment, start it on loopback:

```bash
python main.py --listen 127.0.0.1 --port 8188
```

Confirm that **http://127.0.0.1:8188** opens the node editor. Keep this process running.

**2. Install Web_Comfyui in a separate terminal and environment.**

If you used the [main source ZIP](https://github.com/TED-H-com/Web_Comfyui/archive/refs/heads/main.zip), extract it and open a terminal in the extracted folder. You do not need to clone it. On WSL2, extract into your Linux home directory, not under `/mnt/c`.

If you prefer Git:

```bash
git clone https://github.com/TED-H-com/Web_Comfyui.git
cd Web_Comfyui
```

Then run these commands in either source folder. They leave an existing `.env` in place.

```bash
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-webui.txt
if [ ! -e .env ] && [ ! -L .env ]; then
  (umask 077; set -C; cat .env.example > .env)
fi
```

`python3 --version` must report 3.11 or newer. Edit `COMFY_HOME` in `.env` to match your ComfyUI directory; the default is `~/comfyui`. Then:

```bash
.venv/bin/python run.py --check
.venv/bin/python run.py
```

**3. Open http://127.0.0.1:8190.** Set a local administrator password of at least eight characters. First-time setup signs you in; there is no preset username or password.

`--check` reports basic dependency and ComfyUI connectivity status without installing software or running a model. A passing check does not qualify every workflow. See [installation and troubleshooting](docs/installation.md) if it fails. Ctrl+C stops the Web UI; ComfyUI is managed separately.

## Use the workflow library

Open **工作庫** and filter by category, source, or content type. The public catalog has 248 entries, including 46 downloadable graphs: 24 curated community imports and 22 baseline examples.

| Label | Meaning |
| --- | --- |
| 可下載工作流 | A local JSON is available to download. Visual graphs can also be loaded by an operator. |
| 方法與參數 | A recipe with settings and prerequisites; it is not an executable graph. |
| 上游參考 | A source link; the JSON is not bundled. |

Open a card, inspect its models/nodes/license, then choose **檢查 ComfyUI 節點與模型**. This compares registered nodes and recognized loader selections with ComfyUI’s reported model options. Missing dependencies and unknown checks are shown separately; a match does not verify weight integrity, memory capacity or render quality. **載入 ComfyUI** saves a visual graph into ComfyUI's `webui-library` workflow folder. Open it in the native editor, select your models and inputs, and run it there. Loading does not queue a job or install dependencies. Reimporting an identical saved graph succeeds; a different graph at the same destination is a conflict and is not overwritten. Follow the [first-workflow walkthrough](docs/getting-started.md).

The application’s generation forms usually compile their own graphs in Python. They are distinct from the community JSON collection; a similar workflow name does not make it the form’s template. Optional API/voice integrations remain available. Advanced H3, training, voice and orchestration paths need their own models, workers and local qualification. Features may remain unavailable until those prerequisites are met. [Workflow coverage and limits](docs/workflow-coverage.md).

## Your configuration and data

API features are optional. Configure your own supported provider accounts or `.env` credentials; imported API nodes may require separate setup in ComfyUI. No single key enables every workflow. [API setup](docs/autoip-api.md).

State defaults to `~/.local/share/web-comfyui`, cache to `~/.cache/web-comfyui`, and generated media to ComfyUI's configured output directory. Keep `.env`, credentials and personal data out of Git. The launcher reads only this checkout's `.env`, without executing shell commands or expanding `$VARIABLES`; process environment values take precedence.

Keep both listeners on loopback. The separate `install.sh` is an **advanced ComfyUI provisioner** that can change packages, nodes and workflow links; it is not needed for the installation above. Review [its scope](docs/installation.md#optional-advanced-provisioner) before using it.

WebUI code is GPL-3.0. Third-party workflows retain their own licenses: see [NOTICE.md](NOTICE.md) and [source coverage](docs/workflow-coverage.md). Model and runtime licenses remain separate.
