"""Optional Playwright demo test. Run against a fresh local sandbox only."""
import os
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    browser = p.chromium.launch()
    for width in (1366, 390):
        page = browser.new_page(viewport={"width":width, "height":960})
        errors = []
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.goto(os.getenv('TEST_URL','http://127.0.0.1:8765'))
        page.get_by_role("button", name="New run", exact=True).click()
        page.get_by_label("Simulate a failure").select_option("outage")
        page.get_by_text("Create run",exact=True).click()
        page.get_by_role("button", name="Approve & run").click()
        page.get_by_role("button", name="Retry failed step").click()
        expect(page.locator('#detail')).to_contain_text("Workflow completed")
        page.get_by_role("link", name="Workflows").click()
        page.get_by_text("Build workflow",exact=True).click()
        page.get_by_label("Workflow name").fill("Weekend delivery")
        page.get_by_text("Generate proposal",exact=True).click()
        expect(page.locator("#source")).to_have_text("Local rules")
        page.get_by_text("Save workflow",exact=True).click()
        expect(page.locator(".cards")).to_contain_text("Weekend delivery")
        assert not errors, errors
        page.close()
    browser.close()
