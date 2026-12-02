from __future__ import annotations

from typing import Any

import requests

from support.zammad_client import ZammadClient


class TicketApi:
    """封装工单业务接口；响应状态和业务结果仍由测试用例断言。"""

    def __init__(self, client: ZammadClient) -> None:
        self.client = client

    def create(self, payload: dict[str, Any]) -> requests.Response:
        return self.client.post("/tickets", json=payload)

    def get(self, ticket_id: int) -> requests.Response:
        return self.client.get(f"/tickets/{ticket_id}")

    def close(self, ticket_id: int) -> requests.Response:
        return self.client.put(f"/tickets/{ticket_id}", json={"state_id": 4})

    def reopen(self, ticket_id: int) -> requests.Response:
        return self.client.put(f"/tickets/{ticket_id}", json={"state_id": 2})

    def list_articles(self, ticket_id: int) -> requests.Response:
        return self.client.get(f"/ticket_articles/by_ticket/{ticket_id}")

    def reply(self, ticket_id: int, body: str, *, internal: bool = False) -> requests.Response:
        payload = {
            "ticket_id": ticket_id,
            "body": body,
            "type": "note",
            "internal": internal,
            "sender": "Agent",
        }
        return self.client.post("/ticket_articles", json=payload)

    def download_attachment(
        self,
        ticket_id: int,
        article_id: int,
        attachment_id: int,
    ) -> requests.Response:
        path = f"/ticket_attachment/{ticket_id}/{article_id}/{attachment_id}"
        return self.client.get(path)

    def search(self, query: str) -> requests.Response:
        return self.client.get("/tickets/search", params={"query": query})
