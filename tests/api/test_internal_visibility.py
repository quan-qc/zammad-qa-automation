import allure
import pytest

from support.ticket_api import TicketApi


@allure.feature("内部备注可见性")
@allure.story("坐席写内部备注后自己能看到，客户看不到")
@pytest.mark.api
def test_internal_article_bidirectional_visibility(ticket_factory, test_users):
    agent_api = TicketApi(test_users["agent"]["client"])
    customer_api = TicketApi(test_users["customer"]["client"])
    ticket = ticket_factory(title="内部备注双向可见性", body="客户原始描述。")
    internal_content = "内部排查：服务日志显示数据库连接超时。"

    with allure.step("坐席写内部备注"):
        reply = agent_api.reply(ticket["id"], internal_content, internal=True)
        assert reply.status_code == 201, reply.text
        article_id = reply.json()["id"]

    with allure.step("坐席查文章列表能看到内部备注"):
        agent_articles = agent_api.list_articles(ticket["id"])
        assert agent_articles.status_code == 200
        agent_bodies = [a["body"] for a in agent_articles.json()]
        assert internal_content in agent_bodies, "坐席应该能看到自己写的内部备注"
        agent_internal = [a for a in agent_articles.json() if a["id"] == article_id][0]
        assert agent_internal["internal"] is True

    with allure.step("客户查文章列表看不到内部备注"):
        customer_articles = customer_api.list_articles(ticket["id"])
        assert customer_articles.status_code == 200
        customer_bodies = [a["body"] for a in customer_articles.json()]
        assert internal_content not in customer_bodies, "客户不应该看到内部备注正文"
        assert all(a["internal"] is False for a in customer_articles.json())


@allure.feature("内部备注可见性")
@allure.story("其他客户通过工单详情也看不到内部备注")
@pytest.mark.api
def test_other_customer_cannot_see_internal_article(ticket_factory, test_users):
    agent_api = TicketApi(test_users["agent"]["client"])
    other_customer_api = TicketApi(test_users["other_customer"]["client"])
    ticket = ticket_factory(title="跨客户内部备注隔离", body="客户甲的工单。")
    agent_api.reply(ticket["id"], "内部：不对外的排查线索。", internal=True)

    detail = other_customer_api.get(ticket["id"])
    assert detail.status_code == 403, "非工单客户不应读取工单详情"
