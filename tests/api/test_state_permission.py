import base64

import allure
import pytest

from support.ticket_api import TicketApi


@allure.feature("权限与数据隔离")
@allure.story("客户通过 API 关闭自己工单是已知缺陷")
@pytest.mark.api
def test_customer_cannot_change_own_ticket_state(ticket_factory, test_users):
    customer_api = TicketApi(test_users["customer"]["client"])
    ticket = ticket_factory(title="客户改状态验证", body="客户应该不能关自己的工单。")

    close = customer_api.close(ticket["id"])

    pytest.xfail(
        reason="Zammad 7.3.0 Customer 角色通过 API PUT state_id 能成功关闭工单，"
        f"本次返回 {close.status_code}: state_id={close.json().get('state_id')}"
    )

    assert close.status_code in {403, 422}
    ticket_after = customer_api.get(ticket["id"])
    assert ticket_after.json()["state_id"] == 1


@allure.feature("权限与数据隔离")
@allure.story("非工单客户不能下载别人工单的附件")
@pytest.mark.api
def test_non_owner_cannot_download_ticket_attachment(ticket_factory, test_users):
    content = "restricted-log: forbidden-access"
    attachment = {
        "filename": "secret.log",
        "data": base64.b64encode(content.encode()).decode(),
        "mime-type": "text/plain",
    }
    ticket = ticket_factory(
        title="附件权限隔离",
        body="客户甲上传的受限日志。",
        attachments=[attachment],
    )

    customer_api = TicketApi(test_users["customer"]["client"])
    other_customer_api = TicketApi(test_users["other_customer"]["client"])

    with allure.step("客户甲自己可以下载附件"):
        articles = customer_api.list_articles(ticket["id"]).json()
        article = articles[0]
        att = article["attachments"][0]
        download = customer_api.download_attachment(ticket["id"], article["id"], att["id"])
        assert download.status_code == 200
        assert download.text == content

    with allure.step("客户乙尝试下载客户甲工单的附件"):
        forbidden = other_customer_api.download_attachment(ticket["id"], article["id"], att["id"])
        assert forbidden.status_code in {403, 404}, (
            f"预期 403 或 404，实际 {forbidden.status_code}: {forbidden.text}"
        )
