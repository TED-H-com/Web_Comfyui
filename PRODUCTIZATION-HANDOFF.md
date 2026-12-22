# Web_Comfyui productization handoff / 產品化交接

Snapshot: 2026-12-22. Base: `20fd4a957d1d2ebf3b2928e2e7000884ef6be7ad`. The product changes are in the open PRs below. This is a handoff, not a release: main and production were not changed. Separate review is still needed before merging, even when CI passes.

## Candidate pull requests

| PR | Scope | Exact verified head | GitHub Actions |
| --- | --- | --- | --- |
| [#18](https://github.com/TED-H-com/Web_Comfyui/pull/18) | Allow safe pin updates with unrelated local files | `713cef39fab41f54fb8f5f3f61cbe1cb8ec688e0` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/48877099907) |
| [#19](https://github.com/TED-H-com/Web_Comfyui/pull/19) | Make the local first-launch journey keyboard accessible | `199ad5426c61456676de31a620dba061015673ac` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/50415317474) |
| [#20](https://github.com/TED-H-com/Web_Comfyui/pull/20) | Clarify public demo inputs and local output paths | `b35d47e886d601c8d635bd6e7ab354ab06ef2c52` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/48922125156) |
| [#21](https://github.com/TED-H-com/Web_Comfyui/pull/21) | Show delayed task results once in the correct section | `a973612ac82f432739ab5f2f786c29d9fe953457` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/50496255051) |
| [#22](https://github.com/TED-H-com/Web_Comfyui/pull/22) | Test the first image from standalone local generation | `26f0fc817631bbfab355333e98d7207b92e7322e` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/51074425497) |
| [#23](https://github.com/TED-H-com/Web_Comfyui/pull/23) | Separate ZIP and Git install paths without overwriting local settings | `89221a7bb0a988f7651fb3298aa0daf08a1d3bf9` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/49679876859) |
| [#24](https://github.com/TED-H-com/Web_Comfyui/pull/24) | Characterize and isolate terminal task row selection | `e931891ae71436fab906ac06d24186345c2e2e81` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/48994333366) |
| [#25](https://github.com/TED-H-com/Web_Comfyui/pull/25) | Consolidate HTTP tests while preserving exact response contracts | `00b743b3b19cb9f8fd08b8429b668aba3f5d931b` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/49013270937) |
| [#26](https://github.com/TED-H-com/Web_Comfyui/pull/26) | Scope the frame policy to WebUI HTML documents | `fa1a182b8f26420468a74eab737a26def3051867` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/49119385941) |
| [#27](https://github.com/TED-H-com/Web_Comfyui/pull/27) | Let newcomers retry loading studio tools after a local outage | `b6ebfc2e5036bfa9f45fe64be303631759507d7d` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/49124932567) |
| [#28](https://github.com/TED-H-com/Web_Comfyui/pull/28) | Show the no-signup preview path in the static demo | `baafd73541894c0fb8c9e660ae414b32593dba79` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/49163061797) |
| [#29](https://github.com/TED-H-com/Web_Comfyui/pull/29) | Serve a lighter landing illustration on phones | `c1c8f702944d673525fb31e9da1efcbbe8adc715` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/49559127830) |
| [#30](https://github.com/TED-H-com/Web_Comfyui/pull/30) | Index newly recorded local outputs without waiting for full scan | `136ba0eb9fc00fa0a850f04531b7c81e2698b1f4` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/50070052845) |
| [#31](https://github.com/TED-H-com/Web_Comfyui/pull/31) | Keep first-image inputs while character lists load | `ef670d940779ede981b093c1c6fb2ae94e8b5e0c` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/50634994595) |
| [#32](https://github.com/TED-H-com/Web_Comfyui/pull/32) | Localize media-library search and image-preview controls | `acf91096cae189401dbb01643976e376d2301023` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/50557450011) |
| [#33](https://github.com/TED-H-com/Web_Comfyui/pull/33) | Explain how to recover when the WebUI port is occupied | `21fa1fcfcda0b7b1193e37a0f8381dcd156cf433` | [Pass](https://github.com/TED-H-com/Web_Comfyui/actions/runs/50667290267) |

## Historical pull requests

- #3: #18 covers the safe pinned-node checkout path. Close the old PR only after its replacement lands and its behavior is verified.
- #7: do not merge as-is. The proposed binary preview path does not fit the existing JSON event stream; treat any preview transport redesign separately.
- #9: do not merge as-is. Sampled performance did not justify changed serialization behavior or higher peak allocation.
- #14: #25 preserves the useful route test matrix without changing HTTP contracts. Revisit closure after the replacement lands.
- #15: #26 scopes the frame policy to the intended HTML documents. Revisit closure after the replacement lands.

## What was validated

- New install: Linux source ZIP with a clean virtual environment; paths with Chinese characters and spaces; occupied-port recovery; login and workflow downloads after restart. ZIP/Git instructions are separate and preserve existing settings.
- New user flow: first setup, keyboard navigation, workflow download, standalone local text-to-image, delayed results, preview and exact original download. Browser generation acceptance used synthetic ComfyUI, not a GPU.
- Media library: reopening the app and retrieving the original from the library without resubmitting; bilingual search and preview controls.
- Demo: browser-only examples, no provider signup or live generation; static project-path build; lighter mobile illustration.
- Historical integrated ZIP ran 93 targeted Python and 13 Chromium tests before the subsequent #22 edits. Do not treat it as validation of the current integrated tree.

## How to resume

1. Get an independent review of the individual PRs. Recheck the exact heads as they land. The table lists the source SHAs for a fresh integration worktree.
2. For a combined rehearsal, use a disposable branch from the pinned base and apply candidates in numerical order. Preserve all browser checks if check.yml conflicts: first launch, delayed task history, first image and bilingual readiness, offline registry, standalone input preservation and media catalogue.
3. Build a fresh source ZIP, check public source and generated site, and exercise install → first generation → find, preview and download the result. Repeat on WSL2 and a real GPU before claiming either is verified. There is no release tag, deployment, or provisioned GPU implied here.
4. Known follow-up: after a missing local model is supplied, “更新可用狀態” preserves the draft and enables submitting without reload, but the old missing-model warning remains visible. Refresh the display from actual prerequisites without remounting the form or changing admission. Do not hide local warnings solely because a remote lane is eligible.

## Recheck evidence (manual test probe)

The recorded probe below ran on #22 plus the #31 app.js change. It logged the stale warning, then proved an explicit click submitted exactly once and downloaded the original synthetic bytes. This is a reproduction probe, not a failing CI test. To rerun, put this snippet in a temporary test file under `tests/` of the integration checkout and use the repository's disk-backed browser test setup.

```python
from pathlib import Path
import pytest
from fixtures.local_first_image import write_fixture_asset, MODEL_OPTIONS
from test_compute_browser import compute_page

@pytest.mark.parametrize('test_server',['local_first_image'],indirect=True)
def test_recheck_keeps_draft(compute_page,test_server):
    from playwright.sync_api import expect
    page, errors = compute_page
    base,_,_ = test_server
    upstream = test_server.first_image_comfy
    page.set_viewport_size({'width':390,'height':900})
    page.goto(base+'/#/studio/text2img')
    form = page.locator('form.gen-form:has(.compute-placement)')
    positive = form.locator('textarea[data-field-id=positive]')
    local = form.get_by_label('執行位置',exact=True)
    submit = form.locator('button[type=submit]')
    prompt = 'A paper kite against a cloudy sky.'
    positive.fill(prompt)
    local.select_option('local')
    expect(form.locator('.missing-box')).to_contain_text('ae.safetensors')
    expect(submit).to_be_disabled()
    page.wait_for_function("""() => {
      const state = window.ComputePlacement.getState(document.querySelector('form.gen-form'));
      return state && !state.loading && state.placement === 'local' && !state.eligible;
    }""")
    assert upstream.prompts == []
    write_fixture_asset(upstream.root, MODEL_OPTIONS['VAELoader'][1])
    with page.expect_response(lambda response: response.url==base+'/api/compute/preview') as preview:
        form.get_by_role('button',name='更新可用狀態',exact=True).click()
    assert preview.value.json()['selected_lane']=='local'
    expect(submit).to_be_enabled()
    expect(positive).to_have_value(prompt)
    expect(local).to_have_value('local')
    assert upstream.prompts==[]
    print('Missing notices after successful recheck:',form.locator('.missing-box').all_text_contents(),flush=True)
    with page.expect_response(lambda r:r.url==base+'/api/compute/jobs' and r.request.method=='POST') as sent:
        submit.click()
    assert sent.value.ok
    [(prompt_id, body)] = upstream.prompts
    assert body['prompt']['4']['inputs']['text'] == prompt
    upstream.finish(prompt_id)
    page.wait_for_function('(id) => historyItems.some(item => item.promptId === id)', arg=prompt_id, timeout=20000)
    page.locator('#statusPill').click()
    page.locator('.task-sheet .consumer-task-row').get_by_role('button',name='工具 · 文生圖').click()
    result=page.get_by_role('dialog',name=upstream.filename)
    with page.expect_download() as d:
        result.get_by_role('link',name='下載',exact=True).click()
    assert Path(d.value.path()).read_bytes()==upstream.image_bytes
    assert len(upstream.prompts)==1
    assert errors==[]
```
