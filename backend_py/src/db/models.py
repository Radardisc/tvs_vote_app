# db/models.py
from sqlalchemy import Column, String, ForeignKey, DateTime, Enum, Integer, MetaData
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
import uuid
import enum
from datetime import datetime
import os
from .database import Base

# Schema configuration - can be overridden for testing
DEFAULT_SCHEMA = os.getenv('DB_SCHEMA', 'public')

class VoteStatus(enum.Enum):
    SCHEDULED = "scheduled"
    OPEN = "open"
    CLOSED = "closed"
    CANCELLED = "cancelled"

class VoteLifecycle(Base):
    __tablename__ = "vote_lifecycles"
    __table_args__ = {'schema': DEFAULT_SCHEMA}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scheduled_start = Column(DateTime, nullable=False)
    scheduled_end = Column(DateTime, nullable=False)
    actual_start = Column(DateTime, nullable=True)
    actual_end = Column(DateTime, nullable=True)
    cancelled_at = Column(DateTime, nullable=True)
    cancellation_source = Column(String, nullable=True)
    status = Column(Enum(VoteStatus), nullable=False, default=VoteStatus.SCHEDULED)
    created_by = Column(String, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    source = Column(String, nullable=False)

    vote = relationship("Vote", back_populates="lifecycle", uselist=False, cascade="all, delete-orphan")

# db/models.py
class Vote(Base):
    __tablename__ = "votes"
    __table_args__ = {'schema': DEFAULT_SCHEMA}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    external_id = Column(UUID(as_uuid=True), nullable=True)
    lifecycle_id = Column(UUID(as_uuid=True), ForeignKey(f'{DEFAULT_SCHEMA}.vote_lifecycles.id', ondelete='CASCADE'), nullable=False)
    department_path = Column(String, nullable=False)
    title = Column(String, nullable=False)  # Added for API spec compliance
    schema_version = Column(String, nullable=False)
    vote_type = Column(String, nullable=False)
    vote_version_id = Column(String, nullable=False)
    vote_options = Column(JSONB, nullable=False)
    vote_results = Column(JSONB, nullable=True)  # Stores both submissions and aggregated results
    vote_metadata = Column(JSONB, nullable=True)  # Added metadata field

    # TVS Integration fields
    tvs_vote_uuid = Column(UUID(as_uuid=True), nullable=True)  # UUID returned by TVS /start_vote
    vote_urls = Column(JSONB, nullable=True)  # URLs returned by TVS for vote casting
    tvs_sync_status = Column(String, nullable=False, default='pending')  # pending, started, urls_received, results_fetched, failed
    sync_retry_count = Column(Integer, nullable=False, default=0)  # Number of retry attempts
    last_sync_attempt = Column(DateTime, nullable=True)  # Timestamp of last sync attempt

    lifecycle = relationship("VoteLifecycle", back_populates="vote")