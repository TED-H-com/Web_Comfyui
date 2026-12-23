"""The installed media catalogue localizes controls, not the user's media titles."""
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from PIL import Image
from test_compute_browser import compute_page as compute_page


def test_media_catalogue_language_preserves_search_and_original(compute_page, test_server):
    from playwright.sync_api import expect

    page, errors = compute_page
    base, _, _ = test_server
    filename = "synthetic-first-image.png"
    title = "文生圖"  # Also a dictionary token: never translate the stored title.
    output = test_server.root / "comfy" / "output"
    output.mkdir(parents=True, exist_ok=True)
    source = output / filename
    Image.new("RGB", (2, 2), "blue").save(source)
    url = f"/api/view?filename={filename}&type=output"
    item = {"libraryId": "synthetic-first-result", "kind": "image",
            "filename": filename, "title": title, "url": url,
            "downloadUrl": url + "&dl=1"}

    def catalogue(route):
        query = parse_qs(urlsplit(route.request.url).query).get("q", [""])[0]
        items = [item] if not query or query in filename else []
        route.fulfill(json={"items": items, "total": len(items),
                            "facets": {}, "index": {"updated": True}})

    page.route("**/api/library?*", catalogue)
    page.add_init_script("if (!localStorage.getItem('webcomfy.language')) "
                         "localStorage.setItem('webcomfy.language','en')")
    page.goto(base)
    page.get_by_role("button", name="Media library", exact=True).click()
    search = page.get_by_role("searchbox", name="Search assets", exact=True)
    expect(search).to_have_attribute("placeholder", "Search names, tags or scenes", timeout=2500)
    with page.expect_response(lambda r: "q=synthetic-first-image" in r.url):
        search.fill("synthetic-first-image")

    for locale, width, search_name, preview, close, action, previous, following, zoom, download_name in (
        ("en", 1440, "Search assets", "Image preview", "Close image preview", "View",
         "Previous image", "Next image", "Actual size", "Download"),
        ("zh-Hant", 390, "搜尋素材", "圖片預覽", "關閉圖片預覽", "查看",
         "上一張圖片", "下一張圖片", "原尺寸", "下載"),
    ):
        page.set_viewport_size({"width": width, "height": 900})
        page.locator("#languageSelect").select_option(locale)
        expect(page.locator("html")).to_have_attribute("lang", locale)
        expect(page.get_by_role("searchbox", name=search_name, exact=True)).to_have_value("synthetic-first-image")
        card = page.get_by_role("button", name=f"{action} {title}", exact=True)
        expect(card.locator("strong")).to_have_text(title)
        card.press("Enter")
        dialog = page.get_by_role("dialog", name=preview, exact=True)
        expect(dialog.locator("h2")).to_be_focused()
        expect(dialog.get_by_role("button", name=close, exact=True)).to_be_visible()
        expect(dialog.get_by_role("button", name=previous, exact=True)).to_be_disabled()
        expect(dialog.get_by_role("button", name=following, exact=True)).to_be_disabled()
        expect(dialog.get_by_role("button", name=zoom, exact=True)).to_be_enabled()
        expect(dialog.get_by_role("img", name=title, exact=True)).to_be_visible()
        with page.expect_download() as event:
            dialog.get_by_role("link", name=download_name, exact=True).press("Enter")
        file = event.value
        assert file.suggested_filename == filename
        assert Path(file.path()).read_bytes() == source.read_bytes()
        page.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        expect(card).to_be_focused()
    page.locator("#languageSelect").select_option("en")
    expect(page.get_by_role("searchbox", name="Search assets", exact=True)).to_have_value("synthetic-first-image")
    expect(page.get_by_role("button", name=f"View {title}", exact=True)).to_be_visible()
    assert not errors
