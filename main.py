import httpx
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from db import init_db, pool
from recovery import replay
from schemas import (
    AgentResponse,
    CreateAgentResponse,
    RegisterAdminRequest,
    LoginRequest,
    UpdatePasswordRequest,
    RevokeAgentRequest,
    SafelistAgentRequest,
    CheckSafelistRequest,
    RegisterUserRequest,
    UpdateUserStatusRequest,
    UpdateUserStatusByEmailRequest,
    RegisterAdminServiceRequest,
    UpdateAdminServiceStatusRequest,
    BaseResponse
)
from security import check_service_key_config, require_service_key
from services import (
    create_agent,
    register_admin,
    update_agent_policies,
    update_password,
    revoke_agent,
    list_agents,
    get_agent,
    login,
    agent_safelist,
    actors_safelist,
    safelist_agent,
    register_user,
    update_user_status,
    update_user_status_by_email,
    get_user_status,
    get_users,
    register_admin_service,
    admin_service_safelist,
    update_admin_service_status,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    check_service_key_config()
    init_db()
    replay()  # reconcile `a`ny DB writes left pending by a prior failed/crashed run
    yield
    pool.close()


app = FastAPI(
    title="Admin Server",
    version="0.1.0",
    lifespan=lifespan,
    dependencies=[Depends(require_service_key)],  # applies to every endpoint
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/agent-admin/v1/create-agent", response_model=CreateAgentResponse)
async def create_agent_endpoint(
    policy: UploadFile = File(...),
    creator_did: str = Form(...),
    org_id: str = Form(...),
    agent_name: str = Form(...),
    agent_id: str = Form(...)
) -> CreateAgentResponse:
    status, message, agent_id, agent_card_id = await create_agent(
        policy, creator_did, org_id, agent_name, agent_id
    )
    response = CreateAgentResponse(
        status=status, message=message, agent_id=agent_id, agent_card_id=agent_card_id
    )
    return response


@app.post("/agent-admin/v1/agents", response_model=AgentResponse)
async def list_agents_endpoint() -> AgentResponse:
    status, message, data = await list_agents()
    return AgentResponse(status=status, message=message, data=data)


@app.get("/agent-admin/v1/agents/{did}", response_model=AgentResponse)
async def get_agent_endpoint(did: str) -> AgentResponse:
    status, message, data = await get_agent(did)
    return AgentResponse(status=status, message=message, data=data)

@app.post("/agent-admin/v1/register-admin", response_model=AgentResponse)
async def register_admin_endpoint(payload: RegisterAdminRequest) -> AgentResponse:
    status, message = await register_admin(payload.username, payload.org, payload.password, payload.email)
    return AgentResponse(status=status, message=message, data=None)


@app.post("/agent-admin/v1/login", response_model=AgentResponse)
async def login_endpoint(payload: LoginRequest) -> AgentResponse:
    status, message, token = await login(payload.username, payload.password)
    return AgentResponse(status=status, message=message, data=token)


@app.post("/agent-admin/v1/update-password", response_model=AgentResponse)
async def update_password_endpoint(payload: UpdatePasswordRequest) -> AgentResponse:
    status, message = await update_password(
        payload.username, payload.new_password
    )
    return AgentResponse(status=status, message=message, data=None)


@app.post("/agent-admin/v1/revoke-agent", response_model=AgentResponse)
async def revoke_agent_endpoint(payload: RevokeAgentRequest) -> AgentResponse:
    status, message = await revoke_agent(payload.agent_id)
    return AgentResponse(status=status, message=message, data=None)


@app.post("/agent-admin/v1/safelist", response_model=AgentResponse)
async def safelist_agent_endpoint(payload: SafelistAgentRequest) -> AgentResponse:
    status, message = await safelist_agent(payload.agent_id)
    return AgentResponse(status=status, message=message, data=None)


@app.post("/agent-admin/v1/update-agent-policies", response_model=AgentResponse)
async def update_agent_policies_endpoint(
    policy: UploadFile = File(...),
    creator_did: str = Form(...),
    org_id: str = Form(...),
    agent_name: str = Form(...),
    agent_id: str = Form(...),
) -> AgentResponse:
    status, message = await update_agent_policies(
        policy, creator_did, org_id, agent_name, agent_id
    )
    return AgentResponse(status=status, message=message, data=None)


@app.get("/agent-admin/v1/safelist/{did}", response_model=AgentResponse)
async def check_agent_safelist(did: str) -> AgentResponse:
    status, message, is_safelisted = await agent_safelist(did)
    return AgentResponse(status=status, message=message, data=is_safelisted)


@app.post("/agent-admin/v1/safelist/check", response_model=AgentResponse)
async def check_actors_safelist(payload: CheckSafelistRequest) -> AgentResponse:
    status, message, result = await actors_safelist(payload.dids)
    return AgentResponse(status=status, message=message, data=result)


@app.post("/agent-admin/v1/users", response_model=BaseResponse)
async def register_user_endpoint(payload: RegisterUserRequest) -> BaseResponse:
    status, message =  await register_user(
        payload.user_id,
        payload.email,
        payload.api_key
    )

    return BaseResponse(status=status, message=message, data=None)


@app.patch("/agent-admin/v1/users/{user_id}/status", response_model=BaseResponse)
async def update_user_status_endpoint(user_id: str, payload: UpdateUserStatusRequest) -> BaseResponse:
    status, message, user_status = await update_user_status(user_id, payload.is_active)
    return BaseResponse(status=status, message=message, data=user_status)


@app.patch("/agent-admin/v1/users/{email_id}/status_by_email", response_model=BaseResponse)
async def update_user_status_by_email_endpoint(email_id: str, payload: UpdateUserStatusByEmailRequest) -> BaseResponse:
    status, message, user_status = await update_user_status_by_email(email_id, payload.is_active)
    return BaseResponse(status=status, message=message, data=user_status)


@app.get("/agent-admin/v1/users/{user_id}/status", response_model=BaseResponse)
async def get_user_status_endpoint(user_id: str):
    status, message, user_status = await get_user_status(user_id)
    return BaseResponse(status=status, message=message, data=user_status)


@app.get("/agent-admin/v1/users", response_model=BaseResponse)
async def get_users_endpoint():
    status, users, message = await get_users()
    return BaseResponse(status=status, message=message, data=users)


@app.post("/agent-admin/v1/admin-services/register", response_model=BaseResponse)
async def register_admin_service_endpoint(payload: RegisterAdminServiceRequest) -> BaseResponse:
    status, message = await register_admin_service(payload.did, payload.name, payload.type)
    return BaseResponse(status=status, message=message, data=None)


@app.patch("/agent-admin/v1/admin-services/{did}/status", response_model=BaseResponse)
async def update_admin_service_status_endpoint(did: str, payload: UpdateAdminServiceStatusRequest) -> BaseResponse:
    status, message = await update_admin_service_status(did, payload.is_active)
    return BaseResponse(status=status, message=message, data=None)


@app.get("/agent-admin/v1/admin-services/{did}/status", response_model=BaseResponse)
async def get_admin_service_status_endpoint(did: str) -> BaseResponse:
    status, message, is_safelisted = await admin_service_safelist(did)
    return BaseResponse(status=status, message=message, data=is_safelisted)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="localhost", port=settings.admin_server_port, reload=True)
