import base64
import time
from pathlib import Path

import allure
import pytest
import yaml

from support.ticket_api import TicketApi


with (Path(__file__).resolve().parents[2] / "config" / "test_data.yaml").open(encoding="utf-8") as file:
    TEST_DATA = yaml.safe_load(file)


@allure.feature("工单创建")
@allure.story("客户提交不同内容的有效工单")
@pytest.mark.api
@pytest.mark.parametrize("case", TEST_DATA["valid_ticket_cases"], ids=lambda case: case["name"])
def test_create_valid_ticket(case, ticket_factory, test_users):
    with allure.step("客户创建工单"):
        ticket = ticket_factory(title=case["title"], body=case["body"])

    assert ticket["title"].endswith(case["title"])
    assert ticket["customer_id"] == test_users["customer"]["id"]
    assert ticket["state_id"] == 1
    assert ticket["number"]

    with allure.step("核对初始正文与客户身份"):
        response = TicketApi(test_users["customer"]["client"]).list_articles(ticket["id"])
        assert response.status_code == 200
        articles = response.json()
        assert len(articles) == 1
        assert articles[0]["body"] == case["body"]
        assert articles[0]["internal"] is False


@allure.feature("工单创建")
@allure.story("必填字段为空时拒绝建单")
@pytest.mark.api
@pytest.mark.parametrize("case", TEST_DATA["invalid_ticket_cases"], ids=lambda case: case["name"])
def test_create_ticket_with_invalid_data(
    case,
    base_ticket_payload,
    test_users,
):
    payload = base_ticket_payload
    if case["field"] == "title":
        payload["title"] = case["value"]
    else:
        payload["article"]["body"] = case["value"]

    response = TicketApi(test_users["customer"]["client"]).create(payload)

    assert response.status_code == 422
    assert case["error_keyword"] in response.text


@allure.feature("工单创建")
@allure.story("纯空格标题是已知缺陷，后端未 trim 就判为合法")
@pytest.mark.api
@pytest.mark.parametrize("case", TEST_DATA["xfail_ticket_cases"], ids=lambda case: case["name"])
def test_create_ticket_with_whitespace_only_title_is_xfail(
    case,
    base_ticket_payload,
    test_users,
):
    payload = base_ticket_payload
    payload["title"] = case["value"]
    response = TicketApi(test_users["customer"]["client"]).create(payload)

    pytest.xfail(reason=case["reason"])
    assert response.status_code == 422


@allure.feature("工单附件")
@allure.story("客户上传错误日志并按原内容下载")
@pytest.mark.api
def test_ticket_attachment_upload_and_download(ticket_factory, test_users):
    content = "error code=AUTH-401\nrequest_id=qa-demo"
    attachment = {
        "filename": "evidence.txt",
        "data": base64.b64encode(content.encode()).decode(),
        "mime-type": "text/plain",
    }
    ticket = ticket_factory(title="附件上传与下载", body="错误日志见附件", attachments=[attachment])

    customer_api = TicketApi(test_users["customer"]["client"])
    articles_response = customer_api.list_articles(ticket["id"])
    assert articles_response.status_code == 200
    article = articles_response.json()[0]
    assert article["attachments"][0]["filename"] == "evidence.txt"
    attachment_id = article["attachments"][0]["id"]

    download = customer_api.download_attachment(ticket["id"], article["id"], attachment_id)
    assert download.status_code == 200
    assert download.text == content


@allure.feature("工单搜索")
@allure.story("新工单建立索引后可以通过唯一标识检索")
@pytest.mark.api
@pytest.mark.search
def test_new_ticket_can_be_searched(ticket_factory, admin_client, run_id):
    ticket = ticket_factory(title="异步搜索验证")
    found = False

    for attempt in range(1, 21):
        response = TicketApi(admin_client).search(run_id)
        assert response.status_code == 200, response.text
        ticket_ids = [item["id"] for item in response.json()]
        if ticket["id"] in ticket_ids:
            found = True
            break
        time.sleep(1)

    allure.attach(str(attempt), name="搜索等待轮询次数", attachment_type=allure.attachment_type.TEXT)
    assert found, "20 秒内仍未检索到新建工单"
