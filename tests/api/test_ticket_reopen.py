import allure
import pytest

from support.ticket_api import TicketApi


@allure.feature("工单状态流转")
@allure.story("坐席关闭工单后可以重新打开")
@pytest.mark.api
def test_agent_can_reopen_closed_ticket(ticket_factory, test_users):
    agent_api = TicketApi(test_users["agent"]["client"])
    customer_api = TicketApi(test_users["customer"]["client"])
    ticket = ticket_factory(title="reopen 流程验证", body="客户请求关闭后又要求继续。")

    with allure.step("客户确认初始状态为 open"):
        assert ticket["state_id"] == 1

    with allure.step("坐席关闭工单"):
        close = agent_api.close(ticket["id"])
        assert close.status_code == 200
        assert close.json()["state_id"] == 4

    with allure.step("客户视角看到已关闭"):
        customer_view = customer_api.get(ticket["id"])
        assert customer_view.json()["state_id"] == 4

    with allure.step("坐席重新打开"):
        reopen = agent_api.reopen(ticket["id"])
        assert reopen.status_code == 200, reopen.text
        assert reopen.json()["state_id"] == 2, f"reopen 后 state_id 应为 2，实际 {reopen.json()['state_id']}"

    with allure.step("客户视角确认工单回到 open"):
        customer_reopen_view = customer_api.get(ticket["id"])
        assert customer_reopen_view.json()["state_id"] == 2
