"""OAuth transport tests use the real FastMCP HTTP authentication boundary."""

from unittest.mock import patch

import httpx
import pytest
from fastmcp import FastMCP
from fastmcp.server.auth.providers.jwt import StaticTokenVerifier

from canvas_mcp.core.credentials import get_request_credentials


@pytest.fixture
def oauth_env(monkeypatch):
    monkeypatch.setenv("MCP_AUTH_MODE", "oidc")
    monkeypatch.setenv("MCP_HTTP_CREDENTIAL_MODE", "server")
    monkeypatch.setenv("CANVAS_API_URL", "https://canvas.example.edu/api/v1")
    monkeypatch.setenv("CANVAS_API_TOKEN", "private-canvas-token")
    monkeypatch.delenv("MCP_ACCESS_KEYS", raising=False)


@pytest.mark.asyncio
async def test_http_oauth_rejects_spoofing_and_installs_server_credentials(oauth_env):
    from canvas_mcp.server import create_http_app

    verifier = StaticTokenVerifier(tokens={"valid-oauth-token": {"client_id": "test", "scopes": ["openid"]}})
    mcp = FastMCP("test", auth=verifier)
    calls = []

    @mcp.tool
    def probe() -> str:
        calls.append(get_request_credentials())
        return "ok"

    app = create_http_app(mcp)
    transport = httpx.ASGITransport(app=app)
    async with app.lifespan(app):
        async with httpx.AsyncClient(transport=transport, base_url="https://mcp.example.com") as client:
            headers = {"Accept": "application/json, text/event-stream"}
            body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "probe", "arguments": {}}}
            for extra in [{}, {"Authorization": "Bearer invalid"}, {"X-MCP-Access-Key": "valid-oauth-token", "X-MS-CLIENT-PRINCIPAL-ID": "admin"}]:
                response = await client.post("/mcp", headers=headers | extra, json=body)
                assert response.status_code == 401
            assert calls == []
            response = await client.post("/mcp", headers=headers | {"Authorization": "Bearer valid-oauth-token"}, json=body)
            assert response.status_code == 200
            assert len(calls) == 1
            assert calls[0].api_token == "private-canvas-token"
            assert calls[0].api_url == "https://canvas.example.edu/api/v1"
            response = await client.post("/mcp", headers=headers | {"Authorization": "Bearer valid-oauth-token", "X-Canvas-Token": "replacement"}, json=body)
            assert response.status_code == 400
            assert len(calls) == 1
            assert (await client.get("/healthz")).json() == {"status": "ok"}


def test_oauth_mode_cannot_serve_without_auth(oauth_env):
    from canvas_mcp.server import create_http_app

    with pytest.raises(ValueError, match="auth"):
        create_http_app(FastMCP("unprotected"))


@pytest.mark.asyncio
async def test_discovery_and_registration_are_public(oauth_env, monkeypatch, tmp_path):
    from fastmcp import settings

    from canvas_mcp.server import create_http_app, create_server

    monkeypatch.setattr(settings, "home", tmp_path)
    monkeypatch.setenv("MCP_OIDC_CONFIG_URL", "https://id.example.com/oauth2/openid/canvas_mcp/.well-known/openid-configuration")
    monkeypatch.setenv("MCP_OIDC_CLIENT_ID", "canvas_mcp")
    monkeypatch.setenv("MCP_OIDC_CLIENT_SECRET", "upstream-secret")
    monkeypatch.setenv("MCP_OAUTH_BASE_URL", "https://mcp.example.com")
    monkeypatch.setenv("MCP_OAUTH_SIGNING_KEY", "test-signing-key-with-at-least-32-characters")
    metadata = {
        "issuer": "https://id.example.com/oauth2/openid/canvas_mcp",
        "authorization_endpoint": "https://id.example.com/ui/oauth2",
        "token_endpoint": "https://id.example.com/oauth2/token",
        "jwks_uri": "https://id.example.com/oauth2/openid/canvas_mcp/public_key.jwk",
        "response_types_supported": ["code"],
        "subject_types_supported": ["public"],
        "id_token_signing_alg_values_supported": ["ES256"],
        "scopes_supported": ["openid", "profile"],
    }
    with patch("fastmcp.server.auth.oidc_proxy.httpx2.get") as get:
        get.return_value.json.return_value = metadata
        mcp = create_server(http=True)
    app = create_http_app(mcp)
    async with app.lifespan(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://mcp.example.com") as client:
            response = await client.post("/mcp")
            assert response.status_code == 401
            assert 'resource_metadata="https://mcp.example.com/.well-known/oauth-protected-resource/mcp"' in response.headers["www-authenticate"]
            prm = (await client.get("/.well-known/oauth-protected-resource/mcp")).json()
            assert prm["resource"] == "https://mcp.example.com/mcp"
            assert prm["authorization_servers"] == ["https://mcp.example.com/"]
            discovery = (await client.get("/.well-known/oauth-authorization-server")).json()
            assert discovery["registration_endpoint"] == "https://mcp.example.com/register"
            assert "S256" in discovery["code_challenge_methods_supported"]
            response = await client.post("/register", json={"redirect_uris": ["https://chatgpt.com/connector/oauth/test"], "token_endpoint_auth_method": "none"})
            assert response.status_code == 201
            assert response.json()["client_id"]
