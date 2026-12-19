"""Keyboard-only acceptance for local setup, login, and a workflow download."""
import json
from pathlib import Path
import shutil

import pytest


def tab_to(page, wanted, limit=30, within=None):
    seen = []
    for _ in range(limit):
        if wanted.evaluate("(el) => el === document.activeElement"):
            return seen
        page.keyboard.press("Tab")
        if within is not None:
            assert within.evaluate("(el) => el.contains(document.activeElement)"), seen
        seen.append(page.evaluate("document.activeElement.outerHTML.slice(0,175)"))
    pytest.fail(f"Never reached {wanted!r} by Tab: {seen}")


@pytest.mark.parametrize("test_server,width", [
    ("first_launch_mobile", 390), ("first_launch_desktop", 1440)
], indirect=["test_server"])
def test_keyboard_first_launch_and_workflow_download(test_server, width):
    pw = pytest.importorskip("playwright.sync_api")
    binary = shutil.which("chromium")
    if not binary:
        pytest.skip("Chromium unavailable")
    base, _, _ = test_server
    password = "synthetic-keyboard-password"
    with pw.sync_playwright() as driver:
        with driver.chromium.launch(executable_path=binary, args=[
            "--no-sandbox", "--disable-dev-shm-usage",
        ]) as browser:
            page = browser.new_page(viewport={"width": width, "height": 900})
            language = "zh-Hant" if width == 390 else "en"
            if language == "en":
                page.add_init_script("localStorage.setItem('webcomfy.language', 'en')")
            page.goto(base)
            pw.expect(page.locator("#authPassword")).to_be_focused()
            # Traverse beyond the last visible setup control, then back again.
            # Browser chrome can receive focus; covered app controls must not.
            auth_focus = []
            for key in ("Tab", "Tab", "Tab", "Shift+Tab", "Shift+Tab"):
                page.keyboard.press(key)
                auth_focus.append(page.evaluate("""() => ({
                    inApp: !!document.activeElement.closest(".app"),
                    name: document.activeElement.getAttribute("aria-label") ||
                          document.activeElement.id || document.activeElement.tagName
                })"""))
            assert not any(item["inApp"] for item in auth_focus), auth_focus
            tab_to(page, page.locator("#authPassword"), limit=6)
            page.keyboard.insert_text(password)
            tab_to(page, page.locator("#authSubmit"), limit=5)
            page.keyboard.press("Enter")
            pw.expect(page.locator("#authGate")).to_be_hidden()
            pw.expect(page.locator("html")).to_have_attribute("lang", language)
            label = "工作庫" if width == 390 else "Workflows"
            workflow_tab = page.get_by_role("button", name=label, exact=True)
            tab_to(page, workflow_tab)
            page.keyboard.press("Enter")
            filter_label = "收錄狀態" if width == 390 else "Availability"
            availability = page.get_by_label(filter_label, exact=True)
            availability.wait_for()
            tab_to(page, availability)
            page.keyboard.press("ArrowDown")
            pw.expect(availability).to_have_value("local")
            card = page.locator(".workflow-card").first
            card.wait_for()
            tab_to(page, card)
            page.keyboard.press("Enter")
            dialog = page.get_by_role("dialog")
            pw.expect(dialog.locator("h2")).to_be_focused()
            page.keyboard.press("Shift+Tab")
            pw.expect(dialog).to_be_visible()
            assert dialog.evaluate("(el) => el.contains(document.activeElement)")
            download_label = "下載 JSON" if width == 390 else "Download JSON"
            download = dialog.get_by_role("link", name=download_label, exact=True)
            tab_to(page, download, within=dialog)
            with page.expect_download() as event:
                page.keyboard.press("Enter")
            file = event.value
            assert file.suggested_filename.endswith(".json")
            assert isinstance(json.loads(Path(file.path()).read_bytes()), dict)
            page.keyboard.press("Escape")
            pw.expect(dialog).to_be_hidden()
            pw.expect(card).to_be_focused()

            # A fresh browser session must use the password, not start setup again.
            fresh = browser.new_page(viewport={"width": width, "height": 900})
            fresh.goto(base)
            pw.expect(fresh.get_by_role("heading", name="本機管理登入")).to_be_visible()
            pw.expect(fresh.locator("#authPassword")).to_be_focused()
            fresh.keyboard.insert_text(password)
            tab_to(fresh, fresh.locator("#authSubmit"), limit=5)
            fresh.keyboard.press("Enter")
            pw.expect(fresh.locator("#authGate")).to_be_hidden()
            tab_to(fresh, fresh.get_by_role("button", name="工作庫", exact=True))
