from pydantic_settings import BaseSettings
from typing import List, Union
from pydantic import field_validator

class Settings(BaseSettings):
    APP_VERSION: str = "1.0.0"
    GIT_SHA: str = ""
    DATABASE_URL: str = "postgresql+asyncpg://rantchit:change_me@postgres:5432/rantchit"
    REDIS_URL: str = "redis://redis:6379/0"
    SECRET_KEY: str = "change_me_to_a_random_64_byte_string_for_security_production"
    ALLOWED_ORIGINS: Union[List[str], str] = [
        "http://localhost:5173",
        "http://localhost:8080",
        "http://localhost:80",
        "http://localhost:3000",
        "http://localhost",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:8080",
        "http://127.0.0.1",
        "https://app.rantchit.example",
        "https://app.veilchat.example",
        # Capacitor native shells (iOS custom scheme, Android localhost)
        "capacitor://localhost",
        "https://localhost",
        "http://localhost"
    ]
    ROOM_DEFAULT_TTL_MINUTES: int = 60
    ROOM_MAX_TTL_MINUTES: int = 1440
    # Host-selectable participant cap. The host asks for a size at room
    # creation; the server clamps it to ROOM_MAX_PARTICIPANTS_LIMIT.
    ROOM_DEFAULT_MAX_PARTICIPANTS: int = 2
    ROOM_MAX_PARTICIPANTS_LIMIT: int = 8
    # Relay ceilings for the opaque WebRTC-signalling / arcade-move channels.
    SIGNAL_MAX_BYTES: int = 32768
    GAME_MAX_BYTES: int = 8192
    MESSAGE_MAX_BYTES: int = 16384
    RATE_LIMIT_CREATE_PER_HOUR: int = 100
    RATE_LIMIT_MESSAGES_PER_MINUTE: int = 120
    RATE_LIMIT_SIGNALS_PER_MINUTE: int = 240
    RATE_LIMIT_GAMES_PER_MINUTE: int = 600
    RATE_LIMIT_JOIN_PER_MINUTE: int = 30
    RATE_LIMIT_DESTROY_PER_HOUR: int = 30
    WS_HEARTBEAT_SECONDS: int = 30
    WS_ALLOW_MISSING_ORIGIN: bool = True
    WS_ALLOW_LOCALHOST_ORIGIN: bool = True
    TRUST_PROXY_HEADERS: bool = False
    ENABLE_DOCS: bool = True
    QUICK_MATCH_ENABLED: bool = True
    MATCH_QUEUE_TIMEOUT_SECONDS: int = 120
    MATCH_ROOM_TTL_MINUTES: int = 60
    RATE_LIMIT_REPORTS_PER_HOUR: int = 20
    RATE_LIMIT_TURN_PER_HOUR: int = 120
    LINKS_ENABLED: bool = True
    LINK_SHORT_CODE_LENGTH: int = 8
    LINK_DEFAULT_TTL_MINUTES: int = 1440
    LINK_MAX_TTL_MINUTES: int = 10080
    LINK_MAX_URL_BYTES: int = 2048
    LINKS_ALLOW_HTTP: bool = False
    LINKS_ALLOW_PRIVATE_HOSTS: bool = False
    LINK_AI_ENABLED: bool = True
    LINK_AI_REQUIRE_CONFIRMATION: bool = True
    RATE_LIMIT_LINKS_CREATE_PER_HOUR: int = 60
    RATE_LIMIT_LINKS_OPEN_PER_MINUTE: int = 300
    # Cloudflare Realtime TURN. Leave empty to advertise public STUN only.
    TURN_KEY_ID: str = ""
    TURN_API_TOKEN: str = ""
    TURN_CREDENTIAL_TTL_SECONDS: int = 3600
    TURN_API_URL: str = "https://rtc.live.cloudflare.com/v1/turn/keys"
    # Voice chat requires microphone access. `microphone=(self)` grants it to
    # same-origin documents (the SPA) while camera/geolocation stay disabled.
    PERMISSIONS_POLICY: str = "camera=(), microphone=(self), geolocation=()"
    CONTENT_SECURITY_POLICY: str = (
        "default-src 'self'; "
        "script-src 'self' 'wasm-unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "font-src 'self'; "
        "img-src 'self' data: blob:; "
        "connect-src 'self' blob: ws: wss:; "
        "media-src 'self' blob: mediastream:; "
        "worker-src 'self' blob:; "
        "frame-src 'self' https:; "
        "frame-ancestors 'none'; "
        "base-uri 'none'; "
        "form-action 'self'; "
        "object-src 'none'"
    )
    LOG_LEVEL: str = "INFO"

    @field_validator("SECRET_KEY")
    @classmethod
    def reject_placeholder_secret(cls, v: str) -> str:
        lowered = v.strip().lower()
        if not v.strip() or any(marker in lowered for marker in ("change_me", "replace_with", "placeholder")):
            raise ValueError("SECRET_KEY must be set to a real random value")
        return v

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            if v.strip().startswith("[") and v.strip().endswith("]"):
                import json
                try:
                    return json.loads(v)
                except Exception:
                    pass
            return [i.strip() for i in v.split(",") if i.strip()]
        return v

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
