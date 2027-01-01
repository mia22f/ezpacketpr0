import copy
import pytest
import pytest_asyncio
import httpx

import main


@pytest_asyncio.fixture
async def client(monkeypatch):
    state = {
        "STORE_API_CREDENTIAL": copy.deepcopy(main.STORE_API_CREDENTIAL),
        "STORE_API_RATE": copy.deepcopy(main.STORE_API_RATE),
        "USERS": copy.deepcopy(main.USERS), "LINKS": copy.deepcopy(main.LINKS),
        "PATH_INDEX": copy.deepcopy(main.PATH_INDEX), "INBOUNDS": copy.deepcopy(main.INBOUNDS),
        "SETTINGS": copy.deepcopy(main.SETTINGS), "activity_logs": copy.deepcopy(main.activity_logs),
        "dependency_overrides": dict(main.app.dependency_overrides),
    }

    async def no_save():
        return None

    async def admin_session():
        return "test-admin-session-one"

    monkeypatch.setattr(main, "save_state", no_save)
    main.app.dependency_overrides.clear()
    main.app.dependency_overrides[main.require_auth] = admin_session
    main.STORE_API_CREDENTIAL.clear()
    main.STORE_API_RATE.clear()
    main.SETTINGS["panel_api_key"] = "fake-replication-key-for-test"
    main.SETTINGS["security_token"] = "fake-legacy-key-for-test"
    main.INBOUNDS.clear()
    main.INBOUNDS.update({
        "store-test-in": {"name": "Store test inbound", "protocol": "vless", "enabled": True,
                          "domain": "internal.invalid", "private_key": "do-not-return"},
        "Node": {"name": "Node", "protocol": "node", "enabled": True, "system": True},
    })
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://local.test") as c:
        yield c
    for name in ("STORE_API_CREDENTIAL", "STORE_API_RATE", "USERS", "LINKS", "PATH_INDEX", "INBOUNDS", "SETTINGS", "activity_logs"):
        target = getattr(main, name)
        target.clear()
        target.update(state[name]) if isinstance(target, dict) else target.extend(state[name])
    main.app.dependency_overrides.clear()
    main.app.dependency_overrides.update(state["dependency_overrides"])


async def issue(client, scopes=("inbounds:read",)):
    response = await client.post("/api/store/v1/credentials", json={"scopes": list(scopes)})
    assert response.status_code == 200
    return response.json()["credential"]


@pytest.mark.asyncio
async def test_store_auth_scopes_and_separation(client):
    assert (await client.get("/api/store/v1/inbounds")).status_code == 401
    token = await issue(client)
    assert (await client.get("/api/store/v1/inbounds", headers={"Authorization": "Bearer invalid"})).status_code == 401
    for other in ("fake-replication-key-for-test", "fake-legacy-key-for-test", "config-uuid-test-only"):
        response = await client.get("/api/store/v1/inbounds", headers={"Authorization": f"Bearer {other}"})
        assert response.status_code == 401
    for header in ({"X-API-Key": "fake-replication-key-for-test"}, {"X-Node-Key": "fake-legacy-key-for-test"}, {"config_uuid": "config-uuid-test-only"}):
        assert (await client.get("/api/store/v1/inbounds", headers=header)).status_code == 401
    assert (await client.get("/api/store/v1/inbounds", headers={"Authorization": f"Bearer {token}"})).status_code == 200
    second = await client.post("/api/store/v1/credentials", json={"scopes": ["users:create"]})
    assert second.status_code == 200
    assert second.json()["credential_id"] != (await client.get("/api/store/v1/credentials")).json()["credentials"][0]["credential_id"]
    credentials = (await client.get("/api/store/v1/credentials")).json()["credentials"]
    cid = next(row["credential_id"] for row in credentials if row["scopes"] == ["users:create"])
    selected = next(row for row in credentials if row["credential_id"] == cid)
    manager_ref = selected["manager_ref"]
    rotated = await client.post("/api/store/v1/credentials/rotate", json={"credential_id": cid, "scopes": ["users:create"]})
    assert rotated.status_code == 200
    assert rotated.json()["manager_ref"] == manager_ref
    assert (await client.get("/api/store/v1/inbounds", headers={"Authorization": f"Bearer {rotated.json()['credential']}"})).status_code == 403


@pytest.mark.asyncio
async def test_store_inbound_projection_and_secret_free_audit(client):
    before = len(main.activity_logs)
    token = await issue(client)
    response = await client.get("/api/store/v1/inbounds", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json() == {"inbounds": [{"id": "store-test-in", "name": "Store test inbound", "protocol": "vless", "enabled": True}]}
    assert "do-not-return" not in response.text
    audit = list(main.activity_logs)[before:]
    assert token not in repr(audit)
    assert token not in repr(main.STORE_API_CREDENTIAL)


@pytest.mark.asyncio
async def test_revoke_invalidates_store_credential(client):
    token = await issue(client)
    cid = (await client.get("/api/store/v1/credentials")).json()["credentials"][0]["credential_id"]
    assert (await client.request("DELETE", "/api/store/v1/credentials", json={"credential_id": cid})).json()["revoked"] is True
    assert (await client.get("/api/store/v1/inbounds", headers={"Authorization": f"Bearer {token}"})).status_code == 401
    assert (await client.request("DELETE", "/api/store/v1/credentials", json={"credential_id": cid})).json()["revoked"] is False


@pytest.mark.asyncio
async def test_admin_credential_management_requires_panel_session(client):
    main.app.dependency_overrides.pop(main.require_auth)
    response = await client.post("/api/store/v1/credentials", json={"scopes": ["inbounds:read"]})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_independent_credentials_rotate_revoke_and_owner_binding(client):
    first = await issue(client, ("users:create", "users:read", "users:edit"))
    # The single admin principal keeps ownership across session changes.
    main.app.dependency_overrides[main.require_auth] = lambda: "test-admin-session-two"
    second_response = await client.post("/api/store/v1/credentials", json={"scopes": ["users:create", "users:read", "users:edit"]})
    second = second_response.json()["credential"]
    second_cid = second_response.json()["credential_id"]
    main.app.dependency_overrides[main.require_auth] = lambda: "test-admin-session"
    listed = (await client.get("/api/store/v1/credentials")).json()["credentials"]
    assert len(listed) == 2
    assert second_cid in {row["credential_id"] for row in listed}
    assert len({row["manager_ref"] for row in listed}) == 2
    first_cid = next(row["credential_id"] for row in listed if row["credential_id"] != second_cid)
    rotated = await client.post("/api/store/v1/credentials/rotate", json={"credential_id": first_cid, "scopes": ["users:create", "users:read", "users:edit"]})
    new_first = rotated.json()["credential"]
    assert (await client.post("/api/store/v1/users", headers={"Authorization": f"Bearer {second}"}, json={"username":"owner-b", "inbound_id":"store-test-in"})).status_code == 200
    created = await client.post("/api/store/v1/users", headers={"Authorization": f"Bearer {new_first}"}, json={"username":"owner-a", "inbound_id":"store-test-in"})
    uid = created.json()["user_id"]
    assert (await client.get(f"/api/store/v1/users/{uid}", headers={"Authorization": f"Bearer {second}"})).status_code == 404
    assert (await client.get(f"/api/store/v1/users/{uid}", headers={"Authorization": f"Bearer {new_first}"})).status_code == 200
    assert (await client.patch(f"/api/store/v1/users/{uid}", headers={"Authorization": f"Bearer {second}"}, json={"username":"stolen", "inbound_id":"store-test-in"})).status_code == 404
    assert (await client.patch(f"/api/store/v1/users/{uid}", headers={"Authorization": f"Bearer {new_first}"}, json={"username":"owner-a2", "inbound_id":"store-test-in"})).status_code == 200
    assert (await client.post("/api/store/v1/users", headers={"Authorization": f"Bearer {first}"}, json={"username":"old-token", "inbound_id":"store-test-in"})).status_code == 401
    assert (await client.request("DELETE", "/api/store/v1/credentials", json={"credential_id": second_cid})).json()["revoked"] is True
    assert (await client.post("/api/store/v1/users", headers={"Authorization": f"Bearer {second}"}, json={"username":"revoked", "inbound_id":"store-test-in"})).status_code == 401


@pytest.mark.asyncio
async def test_store_create_edit_validation_and_probe_cleanup(client, monkeypatch):
    token = await issue(client, ("users:probe", "users:create", "users:read", "users:edit"))
    auth = {"Authorization": f"Bearer {token}"}
    probe = await client.post("/api/store/v1/users/probe", headers=auth, json={"username":"probe", "inbound_id":"store-test-in"})
    assert probe.status_code == 200
    assert not any(u.get("username") == "probe" for u in main.USERS.values())
    assert (await client.post("/api/store/v1/users", headers=auth, json={"username":"bad-in", "inbound_id":"Node"})).status_code == 400
    assert (await client.post("/api/store/v1/users", headers=auth, json={"username":"bad-field", "inbound_id":"store-test-in", "config_uuid":"forbidden"})).status_code == 400
    created = await client.post("/api/store/v1/users", headers=auth, json={"username":"store-user", "inbound_id":"store-test-in"})
    assert created.status_code == 200
    uid = created.json()["user_id"]
    assert "config_uuid" not in created.json()
    assert (await client.patch(f"/api/store/v1/users/{uid}", headers=auth, json={"username":"store-user-2", "inbound_id":"store-test-in"})).status_code == 200
    created_user = main.USERS[uid]
    assert created_user["store_manager_ref"] == main.STORE_API_CREDENTIAL["credentials"][next(k for k, v in main.STORE_API_CREDENTIAL["credentials"].items() if v["credential_id"] == created_user["store_credential_id"])]["manager_ref"]
    assert created_user["config_uuid"] not in repr(main.activity_logs)
    assert created_user["config_uuid"] not in probe.text
    original = main._store_user_service
    async def fail_after_create(data, credential, *, user_id=None, probe_id=None):
        obj = await original(data, credential, user_id=user_id, probe_id=probe_id)
        raise RuntimeError("expected probe failure")
    monkeypatch.setattr(main, "_store_user_service", fail_after_create)
    failed = await client.post("/api/store/v1/users/probe", headers=auth, json={"username":"probe-fails", "inbound_id":"store-test-in"})
    assert failed.status_code == 500
    assert not any(u.get("username") == "probe-fails" for u in main.USERS.values())


@pytest.mark.asyncio
async def test_store_traffic_limits_are_finite_and_in_range(client):
    token = await issue(client, ("users:create",))
    auth = {"Authorization": f"Bearer {token}"}
    base = {"username": "limits", "inbound_id": "store-test-in"}
    for value in (float("nan"), float("inf"), float("-inf"), -0.01, 1_000_000_001, "1e9999"):
        response = await client.post("/api/store/v1/users", headers=auth,
                                     json={**base, "username": f"limits-{str(value)}", "traffic_limit_gb": value})
        assert response.status_code == 400
        assert response.json()["detail"] == "invalid_limits"
    zero = await client.post("/api/store/v1/users", headers=auth, json={**base, "traffic_limit_gb": 0})
    assert zero.status_code == 200
    positive = await client.post("/api/store/v1/users", headers=auth,
                                 json={**base, "username": "limits-positive", "traffic_limit_gb": 1.5})
    assert positive.status_code == 200
    uid = positive.json()["user_id"]
    assert main.USERS[uid]["traffic_limit_bytes"] == int(1.5 * 1024 ** 3)


@pytest.mark.asyncio
async def test_store_patch_preserves_omitted_fields_and_updates_supplied_fields(client):
    token = await issue(client, ("users:create", "users:read", "users:edit"))
    auth = {"Authorization": f"Bearer {token}"}
    created = await client.post("/api/store/v1/users", headers=auth, json={
        "username": "partial-user", "inbound_id": "store-test-in", "traffic_limit_gb": 8,
        "expire_days": 30, "concurrent_connections": 4, "speed_limit_mbps": 12,
    })
    assert created.status_code == 200
    uid = created.json()["user_id"]
    user = main.USERS[uid]
    cfg = user["config_uuid"]
    original = {key: user[key] for key in (
        "protocol", "inbound_id", "inbound_ids", "traffic_limit_bytes", "expire_at",
        "concurrent_connections", "speed_limit_mbps", "server",
    )}
    original_link = copy.deepcopy(main.LINKS[cfg])

    renamed = await client.patch(f"/api/store/v1/users/{uid}", headers=auth,
                                 json={"username": "partial-user-renamed"})
    assert renamed.status_code == 200
    assert {key: main.USERS[uid][key] for key in original} == original
    assert main.LINKS[cfg]["limit_bytes"] == original_link["limit_bytes"]
    assert main.LINKS[cfg]["expires_at"] == original_link["expires_at"]
    assert main.LINKS[cfg]["inbound_id"] == original_link["inbound_id"]
    assert main.LINKS[cfg]["label"] == "partial-user-renamed"

    changed = await client.patch(f"/api/store/v1/users/{uid}", headers=auth, json={
        "traffic_limit_gb": 2.5, "expire_days": 0, "concurrent_connections": 0,
        "speed_limit_mbps": 0,
    })
    assert changed.status_code == 200
    user = main.USERS[uid]
    assert user["traffic_limit_bytes"] == int(2.5 * 1024 ** 3)
    assert user["expire_at"] is None
    assert user["concurrent_connections"] == 0
    assert user["speed_limit_mbps"] == 0
    assert user["username"] == "partial-user-renamed"
    assert main.LINKS[cfg]["limit_bytes"] == int(2.5 * 1024 ** 3)
    assert main.LINKS[cfg]["expires_at"] is None


@pytest.mark.asyncio
async def test_store_patch_rejects_empty_ambiguous_and_invalid_updates(client):
    token = await issue(client, ("users:create", "users:edit"))
    auth = {"Authorization": f"Bearer {token}"}
    created = await client.post("/api/store/v1/users", headers=auth, json={
        "username": "patch-validation", "inbound_id": "store-test-in", "traffic_limit_gb": 6,
    })
    uid = created.json()["user_id"]
    before = copy.deepcopy(main.USERS[uid])
    invalid_payloads = (
        ({}, "empty_patch"),
        ({"username": "patch-validation"}, "no_op_patch"),
        ({"inbound_id": "store-test-in", "inbound_ids": ["store-test-in"]}, "ambiguous_inbounds"),
        ({"inbound_ids": []}, "inbound_required"),
        ({"inbound_id": "Node"}, "invalid_inbound"),
        ({"protocol": "unknown"}, "invalid_protocol"),
        ({"username": "  "}, "invalid_username"),
        ({"traffic_limit_gb": -1}, "invalid_limits"),
        ({"expire_days": "not-a-number"}, "invalid_limits"),
        ({"concurrent_connections": -1}, "invalid_limits"),
        ({"speed_limit_mbps": 1_000_001}, "invalid_limits"),
        ({"config_uuid": "forbidden"}, "unsupported_fields"),
    )
    for payload, detail in invalid_payloads:
        response = await client.patch(f"/api/store/v1/users/{uid}", headers=auth, json=payload)
        assert response.status_code == 400, payload
        assert response.json()["detail"] == detail
        assert main.USERS[uid] == before
    malformed = await client.patch(f"/api/store/v1/users/{uid}", headers={**auth, "Content-Type": "application/json"}, content=b"{")
    assert malformed.status_code == 400
    assert main.USERS[uid] == before
