import allure

from support.user_api import UserApi
from support.zammad_client import ZammadClient


@allure.feature("接口认证")
@allure.story("有效管理员凭证可以访问当前用户")
def test_admin_authentication(admin_client):
    response = UserApi(admin_client).me()

    assert response.status_code == 200
    assert response.json()["active"] is True
    assert response.json()["email"]


@allure.feature("接口认证")
@allure.story("无效 Token 不允许访问受保护接口")
def test_invalid_token_is_rejected(config):
    client = ZammadClient(config["base_url"], token="invalid-token")
    try:
        response = UserApi(client).me()
    finally:
        client.close()

    assert response.status_code == 401
