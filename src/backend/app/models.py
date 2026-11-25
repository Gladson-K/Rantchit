from sqlalchemy import Column, String, DateTime, SmallInteger, Integer, Boolean, func, Uuid
import uuid
from .database import Base

class Room(Base):
    __tablename__ = "rooms"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    secret_hash = Column(String(64), nullable=False)  # SHA-256 hex of room secret
    status = Column(String(16), default="active", nullable=False)     # active, destroyed, expired
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    destroyed_at = Column(DateTime(timezone=True), nullable=True)
    max_participants = Column(SmallInteger, default=2, nullable=False)
    participant_count = Column(SmallInteger, default=0, nullable=False)
    ip_hash = Column(String(64), nullable=False)  # HMAC of creator IP


class Report(Base):
    __tablename__ = "reports"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    room_id = Column(Uuid(as_uuid=True), nullable=True, index=True)
    reporter_hash = Column(String(64), nullable=False)
    reported_peer_id = Column(String(32), nullable=True)
    reason = Column(String(32), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ShortLink(Base):
    __tablename__ = "short_links"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = Column(String(16), unique=True, nullable=False, index=True)
    target_url = Column(String(2048), nullable=False)
    normalized_url = Column(String(2048), nullable=False)
    status = Column(String(16), default="active", nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    owner_hash = Column(String(64), nullable=False)
    ip_hash = Column(String(64), nullable=False)
    fragment_removed = Column(Boolean, default=False, nullable=False)
    ai_enabled = Column(Boolean, default=True, nullable=False)
    ai_label = Column(String(16), default="unknown", nullable=False)
    ai_score = Column(Integer, default=0, nullable=False)
    ai_engine = Column(String(64), nullable=False)
    ai_version = Column(String(32), nullable=False)
    ai_reasons = Column(String(512), default="", nullable=False)
    click_count = Column(Integer, default=0, nullable=False)


class ShortLinkClick(Base):
    __tablename__ = "short_link_clicks"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    link_id = Column(Uuid(as_uuid=True), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    ip_hash = Column(String(64), nullable=False)
    outcome = Column(String(16), nullable=False)
    ai_label = Column(String(16), nullable=False)
