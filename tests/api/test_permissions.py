import allure
import pytest

from support.ticket_api import TicketApi


@allure.feature("权限与数据隔离")
@allure.story("客户不能读取其他客户的工单和回复")
@pytest.mark.permission
def test_customer_cannot_access_another_customers_ticket(ticket_factory, test_users):
    ticket = ticket_factory(title="客户数据隔离验证", body="该工单只属于客户甲。")
    other_customer_api = TicketApi(test_users["other_customer"]["client"])

    ticket_response = other_customer_api.get(ticket["id"])
    articles_response = other_customer_api.list_articles(ticket["id"])

    assert ticket_response.status_code == 403
    assert articles_response.status_code == 403
