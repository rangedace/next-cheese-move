"""Run against a disposable Compose deployment with playwright installed."""

import os
from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL") or None)
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(os.getenv("STUDIO_URL", "http://127.0.0.1:3000"))
    action = page.get_by_role("button", name="Lancer l’analyse")
    expect(action).to_be_enabled()
    green_board = page.get_by_role("button", name="Échiquier vert")
    expect(green_board).to_have_attribute("aria-pressed", "true")
    green_board.click()
    expect(green_board).to_have_attribute("aria-pressed", "false")
    board = page.locator(".board")
    capture = board.screenshot()
    page.locator("input[type=file]").set_input_files(
        {"name": "position.png", "mimeType": "image/png", "buffer": capture}
    )
    page.get_by_text("Profil et cadrage de la capture", exact=True).click()
    page.get_by_label("Jeu de pièces", exact=True).select_option("default")
    page.get_by_role("button", name="Reconnaître les pièces").click()
    expect(page.get_by_text("Éditeur de position", exact=True)).to_be_visible(
        timeout=15000
    )
    expect(action).to_be_enabled()
    assert (
        page.locator("#fen").input_value().split()[0]
        == "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR"
    )
    action.click()
    expect(page.get_by_role("alert").filter(has_text="joueur au trait")).to_be_visible()
    expect(page.get_by_label("Trait", exact=True)).to_be_focused()
    page.get_by_label("Trait", exact=True).select_option("w")
    page.get_by_role("button", name="Rapide", exact=True).click()
    action.click()
    expect(page.locator(".variation").first).to_be_visible(timeout=15000)
    expect(page.get_by_text("Éditeur de position", exact=True)).to_have_count(0)
    expect(action).to_be_enabled(timeout=15000)
    page.get_by_role("button", name="Réinitialiser").click()
    green_board.click()
    expect(green_board).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".board-green")).to_be_visible()
    page.reload()
    expect(green_board).to_have_attribute("aria-pressed", "true")
    board.get_by_role("button", name="e2 P", exact=True).click()
    board.get_by_role("button", name="e4 vide", exact=True).click()
    expect(board.locator(".last-move")).to_have_count(2)
    expect(page.get_by_role("button", name="e4", exact=True)).to_have_attribute(
        "aria-current", "step"
    )
    board.get_by_role("button", name="e7 p", exact=True).click()
    board.get_by_role("button", name="e5 vide", exact=True).click()
    previous = page.get_by_role("button", name="Coup précédent")
    following = page.get_by_role("button", name="Coup suivant")
    previous.click()
    expect(board.get_by_role("button", name="e7 p", exact=True)).to_be_visible()
    following.click()
    expect(board.get_by_role("button", name="e5 p", exact=True)).to_be_visible()
    page.get_by_role("button", name="e4", exact=True).click()
    expect(following).to_be_enabled()
    green_board.click()
    expect(green_board).to_have_attribute("aria-pressed", "false")
    expect(page.get_by_role("button", name="Exporter le PGN")).to_be_visible()
    with page.expect_download() as downloaded:
        page.get_by_role("button", name="Exporter le PGN").click()
    assert "1. e4 e5" in downloaded.value.path().read_text()
    board.get_by_role("button", name="c7 p", exact=True).click()
    board.get_by_role("button", name="c5 vide", exact=True).click()
    expect(page.get_by_role("button", name="c5", exact=True)).to_have_attribute(
        "aria-current", "step"
    )
    expect(page.get_by_role("button", name="e5", exact=True)).to_have_count(0)
    expect(following).to_be_disabled()
    page.get_by_role("button", name="Historique", exact=True).click()
    expect(page.get_by_role("button", name="Relancer").first).to_be_visible()
    page.get_by_role("button", name="Système", exact=True).click()
    page.get_by_role("button", name="Lancer le benchmark").click()
    expect(page.get_by_text("NPS · profondeur", exact=False)).to_be_visible(
        timeout=15000
    )
    page.set_viewport_size({"width": 390, "height": 844})
    page.get_by_role("button", name="Atelier", exact=True).click()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    expect(board).to_be_visible()
    assert not errors, errors
    browser.close()
    print(
        "Recognition, manual validation, analysis, move, history, benchmark and mobile layout OK"
    )
