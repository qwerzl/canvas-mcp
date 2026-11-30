# Private Canvas MCP with Kanidm

This mode exposes one server-held Canvas account through OAuth. Restrict the
Kanidm client to that account's owner. It does not provision separate Canvas
credentials for other Kanidm users.

Register a confidential Kanidm client with PKCE enabled, strict redirect checking,
and the callback `https://canvas.example.com/auth/callback`. Map `openid`, `profile`
and `email` to a group containing only the owner. Keep the client secret in a
runtime secret file.

Set these environment variables:

```ini
MCP_HTTP_CREDENTIAL_MODE=server
MCP_AUTH_MODE=oidc
MCP_OAUTH_BASE_URL=https://canvas.example.com
MCP_OIDC_CONFIG_URL=https://id.example.com/oauth2/openid/canvas_mcp/.well-known/openid-configuration
MCP_OIDC_CLIENT_ID=canvas_mcp
MCP_OIDC_CLIENT_SECRET=<Kanidm client secret>
MCP_OAUTH_SIGNING_KEY=<at least 32 random characters>
CANVAS_API_URL=https://your-institution.instructure.com/api/v1
CANVAS_API_TOKEN=<Canvas token>
CANVAS_ROLE=student
ALLOWED_WRITE_TOOLS=none
EXECUTE_TYPESCRIPT_ENABLED=false
FASTMCP_HOME=/data/fastmcp
```

Do not set `MCP_ACCESS_KEYS`, `ENTRA_AUTH_ENABLED` or
`MCP_ALLOW_UNAUTHENTICATED` with OIDC. The existing access-key mode remains
available when `MCP_AUTH_MODE` is unset.

Persist `/data` with permissions for UID/GID 1000 and keep the signing key stable.
FastMCP encrypts its OAuth registrations and tokens in that directory. Terminate
HTTPS at a reverse proxy and expose the container only on loopback. Disable access
logging or redact OAuth codes, state and redirect headers.

In ChatGPT, enter `https://canvas.example.com/mcp`, select OAuth, and use dynamic
client registration. Leave client ID and secret empty. Discovery is available at
`/.well-known/oauth-protected-resource/mcp` and
`/.well-known/oauth-authorization-server`. FastMCP handles client registration,
consent, PKCE and callback forwarding. Kanidm handles the account login.

Build the locked private image from the repository root:

```sh
podman build -f deploy/kanidm/Dockerfile -t canvas-mcp .
```

`/healthz` is public and contains only liveness status. `/mcp` requires a valid
OAuth access token. Uvicorn request logging is disabled to keep callback codes
out of logs. Use application logs for errors and lifecycle events.
