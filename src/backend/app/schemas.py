from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID
from typing import List, Optional
import re

_HEX64 = re.compile(r"^[0-9a-f]{64}$")

class RoomCreate(BaseModel):
    room_secret_hash: str = Field(
        ...,
        min_length=64,
        max_length=64,
        pattern=r"^[0-9a-f]{64}$",
        description="SHA-256 hex of the room secret"
    )
    expires_in_minutes: int = Field(default=60, ge=1, le=1440, description="Expiration time in minutes (1 to 1440)")
    max_participants: int = Field(
        default=2,
        ge=2,
        le=64,
        description="Host-defined participant cap (server clamps to its configured limit)"
    )

class RoomResponse(BaseModel):
    room_id: UUID
    expires_at: datetime
    max_participants: int = 2
    status: str = "active"

class RoomInfoResponse(BaseModel):
    room_id: UUID
    status: str
    created_at: datetime
    expires_at: datetime
    max_participants: int = 2
    participant_count: int = 0
    is_expired: bool = False

class JoinTokenRequest(BaseModel):
    room_secret: str = Field(..., min_length=32, max_length=128, description="Actual room secret sent over TLS")

class JoinTokenResponse(BaseModel):
    token: str
    expires_in_seconds: int

class RoomDestroyRequest(BaseModel):
    room_secret: str = Field(..., min_length=32, max_length=128, description="Room secret required to authorize destruction")

class LinkCreate(BaseModel):
    url: str = Field(..., min_length=8, max_length=4096, description="Absolute HTTPS URL to shorten")
    expires_in_minutes: int = Field(default=1440, ge=1, le=10080)


class RiskAssessmentResponse(BaseModel):
    label: str
    score: int
    engine: str
    version: str
    reasons: List[str]
    disclosure: str


class LinkResponse(BaseModel):
    code: str
    short_url: str
    target_url: str
    expires_at: datetime
    status: str
    fragment_removed: bool
    manage_token: str
    ai: RiskAssessmentResponse


class LinkInfoResponse(BaseModel):
    code: str
    target_url: str
    status: str
    created_at: datetime
    expires_at: datetime
    revoked_at: Optional[datetime] = None
    click_count: int
    fragment_removed: bool
    ai: RiskAssessmentResponse


class LinkConfirmRequest(BaseModel):
    confirm_token: str = Field(..., min_length=32, max_length=128)


class LinkRevokeRequest(BaseModel):
    manage_token: str = Field(..., min_length=32, max_length=128)
    hard_delete: bool = False


class HealthResponse(BaseModel):
    status: str
    postgres: str
    redis: str
    timestamp: datetime
