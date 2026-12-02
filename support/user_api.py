from __future__ import annotations

import requests

from support.zammad_client import ZammadClient


class UserApi:
    """封装当前用户查询接口。"""

    def __init__(self, client: ZammadClient) -> None:
        self.client = client

    def me(self) -> requests.Response:
        return self.client.get("/users/me")
