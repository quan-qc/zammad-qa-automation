from __future__ import annotations

import os
import re

import allure
import pytest
from playwright.sync_api import sync_playwright


@pytest.fixture(scope="session")
def browser():
    headless = os.getenv("ZAMMAD_UI_HEADLESS", "true").lower() == "true"
    playwright = sync_playwright().start()
    browser = playwright.chromium.launch(headless=headless)
    yield browser
    browser.close()
    playwright.stop()


@pytest.fixture
def page(browser, config):
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    page.set_default_timeout(20000)
    yield page
    if not page.is_closed():
        allure.attach(
            page.screenshot(full_page=True),
            name="UI 用例结束截图",
            attachment_type=allure.attachment_type.PNG,
        )
    context.close()


@pytest.fixture
def login(page, config):
    def login_user(email, password):
        page.goto(config["base_url"], wait_until="domcontentloaded")
        page.locator("#username").fill(email)
        page.locator("#password").fill(password)
        page.locator("button[type=submit]").click()
        page.wait_for_url(re.compile(r".*#(dashboard|ticket/view/my_tickets)"))
        page.locator("a[href='#logout']").first.wait_for(state="attached")

    return login_user


@pytest.fixture
def ui_ticket_ids(admin_client):
    ticket_ids = []
    yield ticket_ids
    for ticket_id in reversed(ticket_ids):
        response = admin_client.delete(f"/tickets/{ticket_id}")
        assert response.status_code in {200, 404}, response.text
