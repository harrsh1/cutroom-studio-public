from urllib.parse import parse_qs, urlsplit
import httpx
import pytest
from backend.app.config import settings
from backend.app.integrations.meta import Meta, UNIFIED_SCOPES


@pytest.mark.parametrize("me_has_id",[True,False])
def test_unified_configuration_and_verified_identity(monkeypatch,me_has_id):
    c = settings()
    for k, v in dict(
        meta_login_mode="unified",
        meta_app_id="123",
        meta_app_secret="test-only",
        meta_config_id="987",
        origin="https://studio.example.org",
    ).items():
        monkeypatch.setattr(c, k, v)
    rows = [{"id": "23", "username": "fixture"}]

    def answer(req):
        assert req.url.host == "graph.facebook.com"
        endpoint = req.url.path.split("/")[-1]
        result = {
            "access_token": {"access_token": "fixture-token"},
            "debug_token": {"data": {"is_valid": True, "app_id": "123", "type":"SYSTEM_USER","user_id":"system-user","scopes": list(UNIFIED_SCOPES)}},
            "me": {**({"id":"system-user"} if me_has_id else {}), "client_business_id": "456"},
            "assigned_instagram_accounts": {"data": rows},
        }
        return httpx.Response(200, json=result[endpoint])

    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        m = Meta(client)
        u = urlsplit(m.authorize("one-use-state"))
        assert (
            u.hostname == "www.facebook.com"
            and parse_qs(u.query)["state"] == ["one-use-state"]
            and parse_qs(u.query)["config_id"] == ["987"]
        )
        person, token, perms = m.exchange("test-code")
        assert (
            person["user_id"] == "23"
            and person["id"] == "system-user"
            and person["client_business_id"] == "456"
        )
        assert token["access_token"] == "fixture-token" and set(perms) == UNIFIED_SCOPES
        rows.append({"id": "24", "username": "other"})
        with pytest.raises(ValueError, match="exactly one"):
            m.exchange("another-test-code")
