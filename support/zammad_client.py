from __future__ import annotations

import json
from typing import Any

import allure
import requests


SENSITIVE_KEYS = {"password", "token", "authorization"}


def _safe_data(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: "***" if key.lower() in SENSITIVE_KEYS else _safe_data(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_safe_data(item) for item in value]
    return value


class ZammadClient:
    """只封装认证、请求日志和通用 HTTP 操作，业务断言留在测试用例中。"""

    def __init__(
        self,
        base_url: str,
        token: str | None = None,
        username: str | None = None,
        password: str | None = None,
        timeout: int = 30,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})
        if token:
            self.session.headers["Authorization"] = f"Token token={token}"
        elif username and password:
            self.session.auth = (username, password)

    def request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        url = f"{self.base_url}/api/v1{path}"
        kwargs.setdefault("timeout", self.timeout)
        request_body = kwargs.get("json")
        if request_body is not None:
            allure.attach(
                json.dumps(_safe_data(request_body), ensure_ascii=False, indent=2),
                name=f"{method.upper()} {path} 请求体",
                attachment_type=allure.attachment_type.JSON,
            )
        response = self.session.request(method, url, **kwargs)
        try:
            response_body = json.dumps(response.json(), ensure_ascii=False, indent=2)
            attachment_type = allure.attachment_type.JSON
        except ValueError:
            response_body = response.text
            attachment_type = allure.attachment_type.TEXT
        allure.attach(
            response_body[:12000],
            name=f"{method.upper()} {path} 响应（HTTP {response.status_code}）",
            attachment_type=attachment_type,
        )
        return response

    def get(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("POST", path, **kwargs)

    def put(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("PUT", path, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("DELETE", path, **kwargs)

    def close(self) -> None:
        self.session.close()
