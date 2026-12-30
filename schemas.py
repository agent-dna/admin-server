from typing import Any

from pydantic import BaseModel, EmailStr, Field

class AgentResponse(BaseModel):
    status: bool = Field(..., description="Whether the operation succeeded")
    message: str = Field(..., description="Human-readable result message")
    data: Any = Field(None, description="Optional payload of any type; None when not applicable")

class BaseResponse(BaseModel):
    status: bool = Field(..., description="Whether the operation succeeded")
    message: str = Field(..., description="Human-readable result message")
    data: Any = Field(None, description="Optional payload of any type; None when not applicable")

class RegisterAdminRequest(BaseModel):
    username: str = Field(..., description="Username of the admin to register")
    org: str = Field(..., description="Organization the admin belongs to")
    password: str = Field(..., description="Admin password (stored salted and hashed)")
    email: str = Field(..., description="Admin email")

class LoginRequest(BaseModel):
    username: str = Field(..., description="Admin username")
    password: str = Field(..., description="Admin password")


class UpdatePasswordRequest(BaseModel):
    username: str = Field(..., description="Admin username")
    new_password: str = Field(..., description="New password to set (stored salted and hashed)")


class RevokeAgentRequest(BaseModel):
    agent_id: str = Field(..., description="On-chain DID of the agent to revoke")


class SafelistAgentRequest(BaseModel):
    agent_id: str = Field(..., description="On-chain DID of the agent to safelist")


class CheckSafelistRequest(BaseModel):
    dids: list[str] = Field(..., min_length=1, description="DIDs of the actors (agents, users or admin services) to check")


class CreateAgentResponse(BaseModel):
    status: bool = Field(..., description="Whether the operation succeeded")
    message: str = Field(..., description="Human-readable result message")
    agent_id: str = Field(..., description="Agent ID")
    agent_card_id: str = Field(..., description="Agent Card ID")


class RegisterUserRequest(BaseModel):
    email: str = Field(..., description="User's email address")
    user_id: str = Field(..., min_length=1, description="User ID supplied by the client")
    api_key: str = Field(..., description="User API Key")


class RegisterAdminServiceRequest(BaseModel):
    did: str = Field(..., min_length=1, description="DID of the admin service")
    name: str = Field(..., min_length=1, description="Name of the admin service")
    type: str = Field(..., min_length=1, description="Actor type of the admin service, e.g. admin:gateway")


class UpdateAdminServiceStatusRequest(BaseModel):
    is_active: bool = Field(..., description="True to safelist the admin service, false to denylist it")


class UpdateUserStatusRequest(BaseModel):
    is_active: bool = Field(
        ...,
        description="True to activate the user ID, false to deactivate it",
    )


class UpdateUserStatusByEmailRequest(BaseModel):
    is_active: bool = Field(
        ...,
        description="True to safelist the user and all their user IDs, false to denylist them",
    )
