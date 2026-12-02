import re

import allure
import pytest


@pytest.mark.ui
@allure.feature("客户门户 UI")
@allure.story("客户登录并通过浏览器创建工单")
def test_customer_creates_ticket_in_browser(login, page, config, test_users, run_id, ui_ticket_ids):
    customer = test_users["customer"]
    title = f"[{run_id}] 浏览器提交客户门户故障"
    body = "浏览器 UI 用例：客户无法打开订单详情页。"

    with allure.step("客户登录并打开新建工单页"):
        login(customer["email"], customer["password"])
        page.goto(f"{config['base_url']}/#customer_ticket_new")
        page.locator("form.ticket-create input[name=title]").wait_for()

    with allure.step("填写标题、正文并提交"):
        page.locator("form.ticket-create input[name=title]").fill(title)
        page.locator("form.ticket-create [data-name=body][contenteditable=true]").fill(body)
        page.locator("form.ticket-create button[type=submit]").click()
        page.wait_for_url(re.compile(r".*#ticket/zoom/\d+"))
        ticket_id = int(page.url.rsplit("/", 1)[-1])
        ui_ticket_ids.append(ticket_id)

    with allure.step("检查工单详情页展示"):
        page.get_by_text(title, exact=True).first.wait_for()
        page.get_by_text(body, exact=True).last.wait_for()
        assert re.search(r"#ticket/zoom/\d+", page.url)


@pytest.mark.ui
@allure.feature("坐席工作台 UI")
@allure.story("坐席公开回复客户并关闭工单")
def test_agent_replies_and_closes_ticket_in_browser(
    login,
    page,
    ticket_factory,
    test_users,
    config,
):
    ticket = ticket_factory(title="坐席 UI 处理流程", body="客户反馈订单状态长时间未更新。")
    reply = "订单状态已补偿同步，请客户刷新页面确认。"
    agent = test_users["agent"]

    with allure.step("坐席登录并打开待处理工单"):
        login(agent["email"], agent["password"])
        onboarding_close = page.locator(".modal--clue .js-close")
        onboarding_close.wait_for(state="visible")
        onboarding_close.click()
        page.goto(f"{config['base_url']}/#ticket/zoom/{ticket['id']}")
        page.locator("form.article-add [data-name=body]").wait_for()

    with allure.step("填写公开回复，选择已关闭并更新"):
        page.locator("form.article-add [data-name=body]").fill(reply)
        internal = page.locator("form.article-add input[name=internal]")
        if internal.input_value() == "true":
            page.locator("form.article-add .js-toggleVisibility").click()
        assert "is-internal" not in page.locator("form.article-add").get_attribute("class")
        page.locator("select[name=state_id]").select_option("4")
        with page.expect_response(
            lambda response: response.request.method == "PUT"
            and f"/api/v1/tickets/{ticket['id']}" in response.url
        ) as update_info:
            page.locator("button.js-submit").click()
        update_response = update_info.value
        assert update_response.status == 200, update_response.text()
        page.get_by_text(reply, exact=True).last.wait_for()

    with allure.step("通过客户视角 API 校验关单与公开回复"):
        customer_client = test_users["customer"]["client"]
        ticket_response = customer_client.get(f"/tickets/{ticket['id']}")
        articles_response = customer_client.get(f"/ticket_articles/by_ticket/{ticket['id']}")
        assert ticket_response.status_code == 200
        assert ticket_response.json()["state_id"] == 4
        assert articles_response.status_code == 200
        matching_articles = [item for item in articles_response.json() if item["body"] == reply]
        assert len(matching_articles) == 1
        assert matching_articles[0]["internal"] is False
