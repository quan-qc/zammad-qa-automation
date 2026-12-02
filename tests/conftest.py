from __future__ import annotations

import os
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import allure
import pytest
from dotenv import load_dotenv

from support.zammad_client import ZammadClient


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")


@pytest.fixture(scope="session")
def config() -> dict[str, Any]:
    token = os.getenv("ZAMMAD_ADMIN_TOKEN", "")
    if token == "replace_with_your_api_token":
        token = ""
    return {
        "base_url": os.getenv("ZAMMAD_BASE_URL", "http://localhost:18080"),
        "admin_token": token,
        "admin_email": os.getenv("ZAMMAD_ADMIN_EMAIL", "info@zammad.org"),
        "admin_password": os.getenv("ZAMMAD_ADMIN_PASSWORD", "Zammad"),
        "test_group": os.getenv("ZAMMAD_TEST_GROUP", "Users"),
        "test_password": os.getenv("ZAMMAD_TEST_PASSWORD", "QaUser!2026"),
    }


@pytest.fixture(scope="session")
def run_id() -> str:
    return f"QA-{uuid.uuid4().hex[:8]}"


@pytest.fixture(scope="session")
def admin_client(config: dict[str, Any]) -> Iterator[ZammadClient]:
    client = ZammadClient(
        config["base_url"],
        token=config["admin_token"] or None,
        username=config["admin_email"],
        password=config["admin_password"],
    )
    yield client
    client.close()


@pytest.fixture(scope="session", autouse=True)
def check_environment(admin_client: ZammadClient, run_id: str) -> None:
    response = admin_client.get("/users/me")
    assert response.status_code == 200, f"环境或管理员认证不可用：{response.text}"
    allure.attach(
        f"run_id={run_id}\nbase_url={admin_client.base_url}\nzammad_user={response.json().get('email')}",
        name="测试环境",
        attachment_type=allure.attachment_type.TEXT,
    )


@pytest.fixture(scope="session")
def group_id(admin_client: ZammadClient, config: dict[str, Any]) -> int:
    response = admin_client.get("/groups")
    assert response.status_code == 200, response.text
    group = next((item for item in response.json() if item["name"] == config["test_group"]), None)
    assert group is not None, f"找不到测试分组 {config['test_group']}"
    return group["id"]


@pytest.fixture(scope="session")
def test_users(
    admin_client: ZammadClient,
    config: dict[str, Any],
    run_id: str,
    group_id: int,
) -> Iterator[dict[str, dict[str, Any]]]:
    roles_response = admin_client.get("/roles")
    assert roles_response.status_code == 200, roles_response.text
    role_ids = {role["name"]: role["id"] for role in roles_response.json()}
    definitions = {
        "agent": ("Agent", "坐席"),
        "customer": ("Customer", "客户甲"),
        "other_customer": ("Customer", "客户乙"),
    }
    users: dict[str, dict[str, Any]] = {}

    for key, (role_name, display_name) in definitions.items():
        email = f"{run_id.lower()}-{key}@example.com"
        payload = {
            "login": email,
            "firstname": run_id,
            "lastname": display_name,
            "email": email,
            "password": config["test_password"],
            "role_ids": [role_ids[role_name]],
            "active": True,
        }
        if key == "agent":
            payload["group_ids"] = {str(group_id): ["full"]}
        response = admin_client.post("/users", json=payload)
        assert response.status_code == 201, response.text
        user = response.json()
        users[key] = {
            **user,
            "password": config["test_password"],
            "client": ZammadClient(
                config["base_url"],
                username=email,
                password=config["test_password"],
            ),
        }

    yield users

    for user in users.values():
        user["client"].close()
    for user in reversed(list(users.values())):
        response = admin_client.delete(f"/users/{user['id']}")
        if response.status_code == 422:
            deactivate = admin_client.put(f"/users/{user['id']}", json={"active": False})
            assert deactivate.status_code == 200, deactivate.text
            allure.attach(
                f"用户 {user['email']} 存在业务引用，无法物理删除，已停用。",
                name="数据清理说明",
                attachment_type=allure.attachment_type.TEXT,
            )
        else:
            assert response.status_code in {200, 404}, response.text


@pytest.fixture
def ticket_factory(
    admin_client: ZammadClient,
    test_users: dict[str, dict[str, Any]],
    group_id: int,
    run_id: str,
) -> Iterator[Callable[..., dict[str, Any]]]:
    created_ticket_ids: list[int] = []

    def create_ticket(
        title: str = "客户反馈业务异常",
        body: str = "请协助排查并提供处理结果。",
        client: ZammadClient | None = None,
        attachments: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        article = {
            "subject": title,
            "body": body,
            "type": "note",
            "internal": False,
            "sender": "Customer",
        }
        if attachments:
            article["attachments"] = attachments
        payload = {
            "title": f"[{run_id}] {title}",
            "group_id": group_id,
            "customer_id": test_users["customer"]["id"],
            "article": article,
        }
        response = (client or test_users["customer"]["client"]).post("/tickets", json=payload)
        assert response.status_code == 201, response.text
        ticket = response.json()
        created_ticket_ids.append(ticket["id"])
        return ticket

    yield create_ticket

    for ticket_id in reversed(created_ticket_ids):
        response = admin_client.delete(f"/tickets/{ticket_id}")
        assert response.status_code in {200, 404}, response.text


@pytest.fixture
def base_ticket_payload(
    test_users: dict[str, dict[str, Any]],
    group_id: int,
    run_id: str,
) -> dict[str, Any]:
    return {
        "title": f"[{run_id}] 参数校验工单",
        "group_id": group_id,
        "customer_id": test_users["customer"]["id"],
        "article": {
            "subject": "参数校验",
            "body": "有效的工单正文",
            "type": "note",
            "internal": False,
            "sender": "Customer",
        },
    }
