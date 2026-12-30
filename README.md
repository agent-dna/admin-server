# admin-server

Admin server to manage deployed agents.

## Overview

A service that registers admins, agents, users and admin services, manages agent policies, and keeps the safelist of actors that are allowed to take part in a workflow.

- **Admins** sign up with a username, organization, email and password (stored salted + hashed with bcrypt) and receive a Rubix DID. They can log in to obtain a JWT.
- **Agents** are created by a registered admin: the policy file is uploaded via multipart form data, stored on disk under `policy_store/<org_id>/<agent_name>/` with a UUID4 suffix (extension preserved), the agent card is created via AgentDNA, and the agent is recorded in Postgres.
- **Users** are identified by email and API key, and can own several user IDs.
- **Admin services**, such as the ADNA Gateway, are registered with a DID, a name and a type (`admin:gateway`).
- **Safelist**: every agent, user ID and admin service has an `is_active` flag. Active actors are safelisted, inactive or unknown ones are denylisted. Services query this before trusting an actor.

State lives in **Postgres** (`admin`, `agents`, `users`, `user_id` and `admin_services` tables). For agent cards and policies, the blockchain is the authoritative, append-only commit point and Postgres is a derived index: when a chain write succeeds but the follow-up DB write fails, the write stays journaled in `.log/` and is reconciled automatically on the next startup.

## Requirements

- Python 3.10 to 3.12
- [uv](https://docs.astral.sh/uv/)
- A reachable PostgreSQL instance (`docker-compose.yml` provides one, see [Setup](#setup))

## Setup

1. Install dependencies:

   ```bash
   uv sync
   ```

2. Copy the sample env file and edit values:

   ```bash
   cp .env.sample .env
   ```

   Available variables:

   - `ADMIN_SERVER_PORT`: the port the server listens on. Defaults to `8000`.
   - `CORS_ORIGINS`: comma-separated list of browser origins allowed to call the API. Defaults to `*` (any origin).
   - `AGENTDNA_API_KEY`: API key passed to the AgentDNA SDK.
   - `AGENTDNA_CHAIN_URL`: chain URL passed to the AgentDNA SDK.
   - `AGENTDNA_CONFIG_DIR`: directory where the AgentDNA SDK keeps its config. The SDK's default is used if empty.
   - `IS_CBAC_ENABLED`: set to `true` to upload agent policies to the CBAC server (`POST /cbac/v2/policies`) when an agent is created or its policy updated. Defaults to `false`.
   - `CBAC_URL`: base URL of the CBAC server. Required when `IS_CBAC_ENABLED` is `true`.
   - `CBAC_POLICY_KEY`: CBAC's policy key, sent as `X-CBAC-Key`. Required when `IS_CBAC_ENABLED` is `true`. Copy it from the file at the CBAC server's `CBAC_POLICY_KEY_FILE`. When CBAC rotates its key, update this value and restart the admin server; uploads fail with 401 until then.
   - `DATABASE_URL`: PostgreSQL connection string, e.g. `postgresql://postgres:postgres@localhost:5432/admin_server`.
   - `SERVICE_API_KEY`: shared secret that callers must send on every request (see [Authentication](#authentication)). Must be at least 64 characters; the server refuses to start otherwise. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(96))"`.
   - `JWT_SECRET`: secret used to sign login JWTs (HS256). Must be a long, random string of at least 32 bytes of entropy. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. **Tokens signed with an empty/weak secret can be forged.**
   - `JWT_EXPIRY_MINUTES`: token lifetime in minutes. `.env.sample` sets `60`; if the variable is unset, it defaults to `10000` (about 7 days).

3. Start Postgres, if you don't already have one running:

   ```bash
   docker compose up -d
   ```

   This starts only the database (`admin-server-db`), not the admin server. The default `DATABASE_URL` in `.env.sample` points at it.

   The required tables are created automatically on startup if they do not already exist.

## Running

Start the server:

```bash
uv run python main.py
```

The server will listen on `http://localhost:<ADMIN_SERVER_PORT>`.

You can also browse the auto-generated API docs at `http://localhost:<ADMIN_SERVER_PORT>/docs`.

## Authentication

Every endpoint requires the shared service key in the `X-Service-Key` header:

```bash
curl http://localhost:8000/agent-admin/v1/users -H "X-Service-Key: $SERVICE_API_KEY"
```

A missing or wrong key returns HTTP 401 with `{"detail": "Invalid or missing service key"}`.

- Give the key only to trusted backend services. Never put it in browser code or anything shipped to users.
- Use HTTPS outside local development, since the key is sent with each request.
- There is one key at a time: to rotate it, change `SERVICE_API_KEY` here and in every calling service, then restart them.

The auto-generated docs (`/docs`, `/redoc`, `/openapi.json`) load without the key. Use **Authorize** in `/docs` to enter the key before trying a request.

## Endpoints

All endpoints are under `/agent-admin/v1`. All except `/create-agent` share one response envelope, named `AgentResponse` or `BaseResponse` in the schemas:

- `status` (bool): whether the operation succeeded
- `message` (string): human-readable result
- `data` (any | null): optional payload — its shape depends on the endpoint

Failures such as an unknown ID or a conflict return HTTP 200 with `status: false`, so check `status` rather than only the HTTP code. Invalid requests return 422, and a missing or wrong service key returns 401.

### POST `/register-admin`

Registers an admin: initializes a Rubix signer, then stores `(did, username, org, password_hash, email)` in the `admin` table. The password is hashed with bcrypt before storage.

Request type: `application/json`

Request body:

- `username` (string): username of the admin to register
- `org` (string): organization the admin belongs to
- `email` (string): admin's email address
- `password` (string): admin password (stored salted and hashed)

Response: `AgentResponse`. On success, `message` is the admin's DID (IPFS CID v1) and `data` is `null`.

Sample success:

```json
{
  "status": true,
  "message": "bafybeigdyrzt5sfp7udm7hu76uh7y26nf3efuylqabf3oclgtqy55fbzdi",
  "data": null
}
```

Sample failure (conflict with existing record):

```json
{
  "status": false,
  "message": "Admin registration conflict: admin with did '...' or username 'admin-user' is already registered",
  "data": null
}
```

### POST `/login`

Verifies an admin's credentials and, on success, returns a signed JWT (HS256, expires after `JWT_EXPIRY_MINUTES`) in `data`.

Request type: `application/json`

Request body:

- `username` (string): admin username
- `password` (string): admin password

Response: `AgentResponse`. On success, `data` is the JWT. To avoid username enumeration, an unknown username and a wrong password return the same generic failure message.

Sample success:

```json
{
  "status": true,
  "message": "Login successful",
  "data": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.<...>.<signature>"
}
```

Sample failure:

```json
{
  "status": false,
  "message": "Invalid username or password",
  "data": null
}
```

### POST `/update-password`

Replaces an admin's password. The current password is not checked, so callers must verify that the request comes from that admin.

Request type: `application/json`

Request body:

- `username` (string): admin username
- `new_password` (string): new password (stored salted and hashed)

Response: `AgentResponse` (`data` is `null`).

```json
{
  "status": true,
  "message": "Password updated successfully",
  "data": null
}
```

If the username is unknown:

```json
{
  "status": false,
  "message": "No admin found with username 'admin-user'",
  "data": null
}
```

### POST `/create-agent`

Creates a new agent: stores its policy file (UUID-suffixed), creates the agent card via AgentDNA, and records the agent in the `agents` table. The caller's DID (`creator_did`) must already be registered via `/register-admin`.

Request type: `multipart/form-data`

Request fields:

- `policy` (file): the policy file to upload
- `creator_did` (string): DID of the admin creating the agent
- `org_id` (string): organization ID the agent belongs to
- `agent_name` (string): name of the agent
- `agent_id` (string): DID of the agent

Response (`CreateAgentResponse`):

- `status` (bool): true if the agent was created
- `message` (string): human-readable result
- `agent_id` (string): DID of the agent, or empty if it was not created
- `agent_card_id` (string): ID of the agent card, or empty if it was not created

Sample success:

```json
{
  "status": true,
  "message": "Agent 'agent-a' created successfully",
  "agent_id": "<agent-did>",
  "agent_card_id": "<agent-card-id>"
}
```

Sample failure (admin not registered):

```json
{
  "status": false,
  "message": "Admin 'bafybeic...' is not registered locally. Try requesting registration of admin again.",
  "agent_id": "",
  "agent_card_id": ""
}
```

> Note: creating the agent card is the commit point. If it succeeds but the Postgres write fails, the response is still `status: true` with a message noting that persistence was deferred — the record is journaled to `.log/` and reconciled on the next startup.
>
> If `IS_CBAC_ENABLED` is `true`, the policy is then uploaded to CBAC. It must be in CBAC's policy format, with a `Policy Instructions` and a `Tool Schema` section. If the upload fails, the response is `status: false` with CBAC's reason, even though the agent was created and recorded; `agent_id` and `agent_card_id` are still filled in. If CBAC accepts the policy but can't enforce parts of it, the success message says how many.

### POST `/agents`

Lists all registered agents. Returns a lightweight view **without** the policy body (use `/agents/{did}` for the full record including policy).

Request body: none.

Response: `AgentResponse` with `data` set to a list of agents.

```json
{
  "status": true,
  "message": "Retrieved 1 agent(s)",
  "data": [
    { "did": "<agent-did>", "agent_name": "agent-a", "org_id": "org-1", "deployer_did": "<admin-did>", "is_active": true }
  ]
}
```

### GET `/agents/{did}`

Fetches a single agent by its DID, including the full policy text.

Path parameter:

- `did` (string): the agent's DID

Response: `AgentResponse` with `data` set to the agent record (or `null` when not found).

```json
{
  "status": true,
  "message": "Agent retrieved",
  "data": {
    "did": "<agent-did>",
    "agent_name": "agent-a",
    "org_id": "org-1",
    "deployer_did": "<admin-did>",
    "policy": "<full policy text>",
    "is_active": true
  }
}
```

Not found:

```json
{
  "status": false,
  "message": "No agent found with did '<agent-did>'",
  "data": null
}
```

### POST `/update-agent-policies`

Replaces the policy file for an existing agent: stores the new file (UUID-suffixed), pushes the update to AgentDNA, and updates the stored policy in the `agents` table (matched by `org_id` + `agent_name`).

Request type: `multipart/form-data`

Request fields:

- `policy` (file): the new policy file
- `creator_did` (string): DID of the admin updating the agent (must be registered via `/register-admin`)
- `org_id` (string): organization ID the agent belongs to
- `agent_name` (string): name of the agent
- `agent_id` (string): DID of the agent

Response: `AgentResponse` (`data` is `null`).

Sample success:

```json
{
  "status": true,
  "message": "Policy for agent 'agent-a' updated successfully",
  "data": null
}
```

Sample failure (admin not registered):

```json
{
  "status": false,
  "message": "Admin 'bafybeic...' is not registered locally. Try requesting registration of admin again.",
  "data": null
}
```

> Note: as with `/create-agent`, the on-chain update is the commit point. If it succeeds but the Postgres write fails or matches no record, the response is still `status: true` with a message saying so. If `IS_CBAC_ENABLED` is `true`, the new policy is uploaded to CBAC as with `/create-agent`. If the upload fails, the response is `status: false` even though the policy was updated.

### POST `/revoke-agent`

Denylists an agent by setting its `is_active` flag to `false`.

Request type: `application/json`

Request body:

- `agent_id` (string): DID of the agent

Response: `AgentResponse` (`data` is `null`).

```json
{
  "status": true,
  "message": "Agent '<agent-did>' revoked successfully",
  "data": null
}
```

If the agent is unknown:

```json
{
  "status": false,
  "message": "No agent found with did '<agent-did>'",
  "data": null
}
```

### POST `/safelist`

Safelists an agent by setting its `is_active` flag to `true`. New agents start safelisted, so this is only needed to undo `/revoke-agent`.

Request type: `application/json`

Request body:

- `agent_id` (string): DID of the agent

Response: `AgentResponse` (`data` is `null`). An unknown agent gives the same failure as `/revoke-agent`.

```json
{
  "status": true,
  "message": "Agent '<agent-did>' safelisted successfully",
  "data": null
}
```

### GET `/safelist/{did}`

Returns whether an agent is safelisted. It only looks at agents, so use `/safelist/check` for users and admin services. Unknown DIDs return `false`.

Response: `AgentResponse` with `data` set to the safelist status.

```json
{
  "status": true,
  "message": "Agent <agent-did> safelist status retrieved",
  "data": true
}
```

### POST `/safelist/check`

Checks a batch of actor DIDs (agents, users or admin services) in one call. A DID is safelisted if it is an active agent in `agents`, an active user DID in `user_id`, or an active admin service in `admin_services`. Duplicates are dropped and unknown DIDs are denylisted. The order of the returned DIDs is not guaranteed.

Request type: `application/json`

Request body:

- `dids` (string[]): DIDs to check. Must not be empty (422 otherwise).

Response: `AgentResponse` with `data` set to the DIDs split into `safelist` and `denylist`.

```json
{
  "status": true,
  "message": "Safelist status retrieved for 3 actors",
  "data": {
    "safelist": ["<agent-did>", "<user-did>"],
    "denylist": ["<unknown-did>"]
  }
}
```

### POST `/users`

Registers a user ID. The first registration for an email also creates the user. Further calls with the same `email` and `api_key` add more user IDs to that user.

A new user ID takes the user's current status, so it starts safelisted unless the user is denylisted.

Request type: `application/json`

Request body:

- `user_id` (string): ID to register. Must not be empty.
- `email` (string): user's email address
- `api_key` (string): user's API key

Response: `BaseResponse` (`data` is `null`).

```json
{
  "status": true,
  "message": "user registered successfully",
  "data": null
}
```

It fails if the email is registered with a different API key, the API key belongs to another email, or the user ID is already registered:

```json
{
  "status": false,
  "message": "failed to register user (id: <user-did>): The email is already registered with a different API key",
  "data": null
}
```

### GET `/users`

Lists every user ID with its status.

Response: `BaseResponse` with `data` set to a list of user IDs. With no users, `data` is `[]` and `message` is `no users found`.

```json
{
  "status": true,
  "message": "users fetched successfully",
  "data": [{ "user_id": "<user-did>", "is_active": true }]
}
```

### GET `/users/{user_id}/status`

Returns whether a user ID is safelisted. Unknown user IDs return `false`.

Response: `BaseResponse` with `data` set to the safelist status.

```json
{
  "status": true,
  "message": "user status fetched successfully",
  "data": true
}
```

### PATCH `/users/{user_id}/status`

Safelists or denylists a single user ID. The user's other IDs are not affected. To change all of them, use `/users/{email_id}/status_by_email`.

Request type: `application/json`

Request body:

- `is_active` (bool): `true` to safelist the user ID, `false` to denylist it.

Response: `BaseResponse`, `data` is `true` when the status was updated.

```json
{
  "status": true,
  "message": "user is denylisted successfully",
  "data": true
}
```

> Note: an unknown user ID also returns `status: true` with the same message, but `data` is `false`. Check `data` to confirm the update.

### PATCH `/users/{email_id}/status_by_email`

Safelists or denylists a user by email. Sets `is_active` on the user's row in `users` and on every one of their DIDs in `user_id`, in one transaction.

DIDs the user registers later (`POST /users`) take the user's current status, so a denylisted user's new DIDs start denylisted.

Safelisting a user this way also re-enables any of their DIDs that were denylisted individually via `PATCH /users/{user_id}/status`.

Request type: `application/json`

Request body:

- `is_active` (bool): `true` to safelist the user, `false` to denylist them.

Response: `BaseResponse`, `data` is `true` when the status was updated.

```json
{
  "status": true,
  "message": "user is denylisted successfully",
  "data": true
}
```

If the email is unknown:

```json
{
  "status": false,
  "message": "no user found with email 'user@example.com'",
  "data": false
}
```

### POST `/admin-services/register`

Registers an admin service by storing `(did, name, type)` in the `admin_services` table. New admin services start safelisted (`is_active` true).

The call is safe to repeat: a new name or type replaces the old one, and `is_active` is left as it is, so a denylisted admin service stays denylisted.

Request type: `application/json`

Request body:

- `did` (string): DID of the admin service. Must not be empty.
- `name` (string): name of the admin service. Must not be empty.
- `type` (string): AgentDNA actor type of the admin service, e.g. `admin:gateway`. Must not be empty.

Response: `BaseResponse` (same shape as `AgentResponse`), `data` is `null`.

```json
{
  "status": true,
  "message": "admin service 'adna-gateway' registered successfully",
  "data": null
}
```

### PATCH `/admin-services/{did}/status`

Safelists or denylists an admin service by setting its `is_active` flag.

Request type: `application/json`

Request body:

- `is_active` (bool): `true` to safelist the admin service, `false` to denylist it.

Response: `BaseResponse`, `data` is `null`.

```json
{
  "status": true,
  "message": "admin service is denylisted successfully",
  "data": null
}
```

If the DID is unknown:

```json
{
  "status": false,
  "message": "no admin service found with ID '<admin-service-did>'",
  "data": null
}
```

### GET `/admin-services/{did}/status`

Returns whether an admin service is safelisted. Unknown DIDs return `false`.

Response: `BaseResponse` with `data` set to the safelist status.

```json
{
  "status": true,
  "message": "admin service status fetched successfully",
  "data": true
}
```

## Testing

```bash
uv run pytest
```

Docker must be running: DB tests start a throwaway Postgres container via [testcontainers](https://testcontainers.com/?language=python). The same suite runs in GitHub Actions on every pull request (`.github/workflows/tests.yml`). See [`tests/README.md`](tests/README.md) for the layout and what each test covers.

## Project structure

- `main.py`: FastAPI app, lifespan (DB init + recovery replay), and route handlers
- `schemas.py`: Pydantic request and response models
- `services.py`: business logic for admins, agents, policies, login, users, admin services, and the safelist
- `db.py`: Postgres connection pool, schema, and queries
- `security.py`: service key check, bcrypt password hashing and JWT creation
- `recovery.py`: write-ahead reconciliation journal for chain → Postgres writes
- `config.py`: loads settings from the `.env` file
- `Dockerfile`: image for the server
- `docker-compose.yml`: local Postgres
- `.env.sample`: template for environment variables
- `pyproject.toml` / `uv.lock`: Python dependencies and pytest config
- `postman/`: Postman collection and environment for trying the endpoints
- `tests/`: pytest suite, split into `controllers/` (API endpoints, DB mocked) and `database/` (`db.py` queries against a testcontainers Postgres)

## Postman

Import these files into Postman:

- `postman/admin-server.postman_collection.json`: the request collection
- `postman/admin-server.postman_environment.json`: a local environment with `base_url`, `creator_did`, `org_id`, `agent_name`, etc.

Notes:

- Set `service_api_key` in the environment to your `SERVICE_API_KEY`; the collection sends it on every request.
- For multipart requests (`create-agent`, `update-agent-policies`), set the `policy` form field to a file from your disk before sending.
- Set `agent_id`, `user_id` and `did` before running requests that use them. In the admin service requests, replace `<admin-service-did>` with an admin service's ID.
- The **Login** request saves the returned JWT into the `jwt_token` collection variable via a test script. No admin server endpoint reads it; it's there for calling other services that accept the token.
