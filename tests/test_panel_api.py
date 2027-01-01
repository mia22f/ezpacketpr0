import base64
import os
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp(prefix="ultra-test-"))
os.environ.setdefault("ADMIN_PASSWORD", "test-password-123")
os.environ.setdefault("PUBLIC_BASE_URL", "https://ultra.example")
os.environ.setdefault("EZPACKET_BETA_BASE_URL", "https://beta.example")
os.environ.setdefault("ULTRA_PENDING_TOKEN_ENCRYPTION_KEY", base64.b64encode(b"k" * 32).decode())

import main  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

PANEL_KEY = "ezpb_" + "P" * 43
CALLS = []
TOKEN_RAW = "ezpt_" + "T" * 43


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


class FakeAsyncClient:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, url, json=None, headers=None):
        CALLS.append(("POST", url, json, headers))
        if url == "https://beta.example/api/ultra/enroll":
            return FakeResponse(201, {"ok": True, "instance_id": json["instance_id"], "panel_key": PANEL_KEY})
        raise AssertionError("unexpected POST " + url)

    async def request(self, method, url, json=None, headers=None):
        CALLS.append((method, url, json, headers))
        assert headers["authorization"] == f"Bearer {PANEL_KEY}"
        path = url.replace("https://beta.example", "")
        if path == "/api/panel/v1/labels":
            return FakeResponse(200, {"labels": [{"id": "plab_test0001", "name": "Ali"}]})
        if path == "/api/panel/v1/tokens" and method == "GET":
            return FakeResponse(200, {"tokens": [{"id": "papi_test0001", "name": "api-1", "label_name": "Ali", "status": "created"}]})
        if path == "/api/panel/v1/tokens" and method == "POST":
            return FakeResponse(201, {"token": TOKEN_RAW, "shown_once": True, "token_meta": {"id": "papi_test0001", "status": "created"}})
        if path == "/api/panel/v1/tokens/papi_test0001/configure":
            return FakeResponse(200, {"token": {"id": "papi_test0001", "status": "configured"}})
        return FakeResponse(404, {"error": {"code": "NOT_FOUND"}})


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(main.httpx, "AsyncClient", FakeAsyncClient)
    CALLS.clear()
    main.AUTH["password_hash"] = main.hash_password("test-password-123")
    return TestClient(main.app, base_url="http://testserver")


def login(client, password="test-password-123"):
    response = client.post("/api/login", json={"password": password})
    assert response.status_code == 200, response.text
    return response


def same_origin():
    return {"origin": "http://testserver"}


def test_pair_then_generate_token_and_configure(client):
    login(client)
    status = client.get("/api/panel/status").json()
    assert status["paired"] is False
    assert status["beta_configured"] is True

    paired = client.post("/api/panel/pair", headers=same_origin(), json={"name": "پنل اصلی", "pairing_code": "c" * 24})
    assert paired.status_code == 200, paired.text
    assert paired.json()["ok"] is True
    enroll = [call for call in CALLS if call[1].endswith("/api/ultra/enroll")][0]
    assert enroll[2]["origin"] == "https://ultra.example"
    assert enroll[2]["pairing_code"] == "c" * 24
    assert main.ULTRA_CONTROL["panel_key"]["ciphertext"]
    assert PANEL_KEY not in str(main.ULTRA_CONTROL["panel_key"])

    paired_status = client.get("/api/panel/status").json()
    assert paired_status["paired"] is True
    assert paired_status["beta_configured"] is True

    labels = client.get("/api/panel/labels").json()
    assert labels == {"labels": [{"id": "plab_test0001", "name": "Ali"}]}

    created = client.post("/api/panel/tokens", headers=same_origin(), json={"label_id": "plab_test0001", "name": "api-1"})
    assert created.status_code == 200, created.text
    assert created.json()["token"] == TOKEN_RAW
    post_call = [call for call in CALLS if call[0] == "POST" and call[1].endswith("/api/panel/v1/tokens")][0]
    assert post_call[2] == {"label_id": "plab_test0001", "name": "api-1"}

    configured = client.post("/api/panel/tokens/papi_test0001/configure", headers=same_origin(), json={})
    assert configured.status_code == 200
    assert configured.json()["token"]["status"] == "configured"


def test_token_endpoints_require_panel_pairing(client):
    login(client)
    main.ULTRA_CONTROL.pop("panel_key", None)
    response = client.get("/api/panel/labels")
    assert response.status_code == 409
    assert response.json()["detail"] == "panel_not_paired"

    rejected = client.post("/api/panel/tokens", headers=same_origin(), json={"label_id": "plab_test0001", "name": "api-1"})
    assert rejected.status_code == 409


def test_panel_password_change_and_relogin(client):
    login(client)
    changed = client.post("/api/change-password", json={"current_password": "test-password-123", "new_password": "new-password-456"})
    assert changed.status_code == 200, changed.text
    client.post("/api/logout")
    assert client.post("/api/login", json={"password": "test-password-123"}).status_code == 401
    assert client.post("/api/login", json={"password": "new-password-456"}).status_code == 200


def test_login_lands_on_ultra_beta_token_dashboard(client):
    login(client)
    page = client.get("/token")
    assert page.status_code == 200
    assert "API Token" in page.text
    assert "beta_configured" in page.text
    assert '<textarea id="secret" readonly' in page.text
    assert "تغییر گذرواژهٔ ورود پنل Ultra" in page.text


def test_ultra_user_create_replays_same_idempotency_key_without_duplicate(client):
    login(client)
    original_control = dict(main.ULTRA_CONTROL)
    original_inbounds = dict(main.INBOUNDS)
    original_users = dict(main.USERS)
    original_links = dict(main.LINKS)
    original_paths = dict(main.PATH_INDEX)
    try:
        salt = "a" * 64
        ultra_token = "ezpck_" + "U" * 43
        main.ULTRA_CONTROL.clear()
        main.ULTRA_CONTROL.update({
            "instance_id": "uzi_test_idempotency",
            "active": {"salt": salt, "digest": main._ultra_token_hash(ultra_token, salt)},
            "settings": {},
        })
        main.INBOUNDS.clear()
        main.INBOUNDS["sale-inbound"] = {"name": "Sale inbound", "protocol": "vless", "enabled": True, "network": "ws"}
        main.USERS.clear()
        main.LINKS.clear()
        main.PATH_INDEX.clear()

        body = {
            "username": "beta_sale_idempotent_01",
            "protocol": "vless",
            "inbound_ids": ["sale-inbound"],
            "traffic_limit_gb": 25,
            "expire_days": 30,
            "concurrent_connections": 1,
            "speed_limit_mbps": 20,
            "server": "Beta test",
            "idempotency_key": "papi_test_idempotency_1234567890",
        }
        first = client.post("/api/ultra/v1/users", headers={"authorization": f"Bearer {ultra_token}"}, json=body)
        replay = client.post("/api/ultra/v1/users", headers={"authorization": f"Bearer {ultra_token}"}, json=body)
        assert first.status_code == 200, first.text
        assert replay.status_code == 200, replay.text
        assert replay.json() == first.json()
        assert len(main.USERS) == 1

        changed = {**body, "username": "beta_sale_idempotent_changed"}
        conflict = client.post("/api/ultra/v1/users", headers={"authorization": f"Bearer {ultra_token}"}, json=changed)
        assert conflict.status_code == 409
        assert conflict.json()["detail"] == "idempotency_key_reused"
        assert len(main.USERS) == 1
    finally:
        main.ULTRA_CONTROL.clear()
        main.ULTRA_CONTROL.update(original_control)
        main.INBOUNDS.clear()
        main.INBOUNDS.update(original_inbounds)
        main.USERS.clear()
        main.USERS.update(original_users)
        main.LINKS.clear()
        main.LINKS.update(original_links)
        main.PATH_INDEX.clear()
        main.PATH_INDEX.update(original_paths)
