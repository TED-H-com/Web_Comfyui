"""Keep first-session input on the standalone studio while characters load."""

import pytest

from test_compute_browser import compute_page as compute_page, fake_router


@pytest.mark.parametrize("width", [390, 1440])
@pytest.mark.parametrize("endpoint", ["characters", "provider-characters"])
def test_text2img_keeps_prompt_and_placement_during_character_load(
    compute_page, test_server, width, endpoint
):
    from playwright.sync_api import expect

    page, errors = compute_page
    base, _, _ = test_server
    page.set_viewport_size({"width": width, "height": 900})
    language = "zh-Hant" if width == 390 else "en"
    if language == "en":
        page.add_init_script("localStorage.setItem('webcomfy.language', 'en')")
    page.route("**/api/events", lambda route: None)
    _, submissions, _, _, _, _ = fake_router(page)

    # Delay just one response. The genuine studio and registry can load first.
    pending = []
    url = f"{base}/api/{endpoint}"
    page.route(url, lambda route: pending.append(route))
    page.goto(base + "/#/studio/text2img")
    form = page.locator("form.gen-form:has(.compute-placement)")
    field = form.locator("textarea[data-field-id=positive]")
    prompt = ("藍色風箏飛過草地" if language == "zh-Hant"
              else "A blue paper kite above a meadow.")
    expect(page.locator("html")).to_have_attribute("lang", language)
    field.fill(prompt)
    placement = form.locator(".compute-placement select").first
    placement.select_option("local")
    field.focus()
    assert len(pending) == 1
    pending[0].continue_()

    # The boot marker is set after registry and both character requests settle.
    page.wait_for_function("Boolean(window.castleTimers)")
    expect(field).to_have_value(prompt, timeout=2000)
    expect(placement).to_have_value("local")
    expect(field).to_be_focused()
    with page.expect_response(lambda r: r.url == base + "/api/compute/jobs"
                              and r.request.method == "POST"):
        form.locator('button[type="submit"]').click()
    assert len(submissions) == 1
    assert submissions[0]["placement"] == "local"
    assert submissions[0]["request"]["settings"]["positive"] == prompt
    assert submissions[0]["request"]["characterId"] == ""
    assert errors == []
