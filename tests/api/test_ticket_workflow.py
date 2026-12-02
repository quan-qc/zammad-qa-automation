import allure
import pytest

from support.ticket_api import TicketApi


@allure.feature("工单处理流程")
@allure.story("客户报障到坐席处理并关闭工单")
@pytest.mark.workflow
def test_customer_agent_complete_ticket_workflow(ticket_factory, test_users):
    customer_api = TicketApi(test_users["customer"]["client"])
    agent_api = TicketApi(test_users["agent"]["client"])

    with allure.step("1. 客户提交故障工单"):
        ticket = ticket_factory(title="订单查询失败", body="客户输入订单号后页面提示系统异常。")
        ticket_id = ticket["id"]
        assert ticket["state_id"] == 1

    with allure.step("2. 坐席读取工单并公开回复"):
        agent_read = agent_api.get(ticket_id)
        assert agent_read.status_code == 200
        public_reply = agent_api.reply(ticket_id, "已定位到订单同步延迟，正在补偿同步。")
        assert public_reply.status_code == 201

    with allure.step("3. 坐席添加仅内部可见的排查备注"):
        internal_note = agent_api.reply(
            ticket_id,
            "内部备注：检查订单同步队列和重试次数。",
            internal=True,
        )
        assert internal_note.status_code == 201

    with allure.step("4. 坐席处理完成后关闭工单"):
        close_response = agent_api.close(ticket_id)
        assert close_response.status_code == 200
        assert close_response.json()["state_id"] == 4

    with allure.step("5. 客户查看处理结果且不能看到内部备注"):
        customer_view = customer_api.get(ticket_id)
        assert customer_view.status_code == 200
        assert customer_view.json()["state_id"] == 4
        articles_response = customer_api.list_articles(ticket_id)
        assert articles_response.status_code == 200
        bodies = [article["body"] for article in articles_response.json()]
        assert "已定位到订单同步延迟，正在补偿同步。" in bodies
        assert "内部备注：检查订单同步队列和重试次数。" not in bodies
        assert all(article["internal"] is False for article in articles_response.json())
