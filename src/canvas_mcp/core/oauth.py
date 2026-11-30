"""OIDC authentication for private, server-credential HTTP deployments."""

import os
from urllib.parse import urlsplit

from fastmcp.server.auth.oidc_proxy import OIDCProxy


def build_oidc_auth() -> OIDCProxy:
    """Bridge MCP discovery/DCR/PKCE to a confidential Kanidm OIDC client.

    FastMCP stores encrypted OAuth state under FASTMCP_HOME. Persist that
    directory and the signing key across restarts. The identity provider must
    restrict this client to the owner of the server-held Canvas credential.
    """
    names = (
        "MCP_OIDC_CONFIG_URL", "MCP_OIDC_CLIENT_ID", "MCP_OIDC_CLIENT_SECRET",
        "MCP_OAUTH_BASE_URL", "MCP_OAUTH_SIGNING_KEY",
    )
    values = {name: os.environ.get(name, "").strip() for name in names}
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise ValueError("OIDC authentication requires " + ", ".join(missing))
    for name in ("MCP_OIDC_CONFIG_URL", "MCP_OAUTH_BASE_URL"):
        url = urlsplit(values[name])
        if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
            raise ValueError(f"{name} must be an HTTPS URL without credentials, query or fragment")
    if urlsplit(values["MCP_OAUTH_BASE_URL"]).path not in ("", "/"):
        raise ValueError("MCP_OAUTH_BASE_URL must be an origin without a path")
    if len(values["MCP_OAUTH_SIGNING_KEY"]) < 32:
        raise ValueError("MCP_OAUTH_SIGNING_KEY must contain at least 32 random characters")

    return OIDCProxy(
        config_url=values["MCP_OIDC_CONFIG_URL"],
        client_id=values["MCP_OIDC_CLIENT_ID"],
        client_secret=values["MCP_OIDC_CLIENT_SECRET"],
        base_url=values["MCP_OAUTH_BASE_URL"],
        audience=values["MCP_OIDC_CLIENT_ID"],
        algorithm="ES256",
        required_scopes=["openid"],
        valid_scopes=["openid", "profile", "email"],
        token_endpoint_auth_method="client_secret_basic",
        jwt_signing_key=values["MCP_OAUTH_SIGNING_KEY"],
        forward_resource=False,
    )
