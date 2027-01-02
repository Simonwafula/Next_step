import os

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

if os.getenv("DATABASE_URL", "").startswith("sqlite"):
    from sqlalchemy import JSON as JSONB

    UUID = String(36)
else:
    try:
        from sqlalchemy.dialects.postgresql import JSONB, UUID
    except Exception:
        from sqlalchemy import JSON as JSONB

        UUID = String(36)
import uuid
from datetime import datetime
from typing import List


class Base(DeclarativeBase):
    pass


class Organization(Base):
    __tablename__ = "organization"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    sector: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ats: Mapped[str | None] = mapped_column(String(100), nullable=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)


class Location(Base):
    __tablename__ = "location"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    country: Mapped[str | None] = mapped_column(String(100))
    region: Mapped[str | None] = mapped_column(String(100))
    city: Mapped[str | None] = mapped_column(String(100))
    raw: Mapped[str | None] = mapped_column(String(255))


class TitleNorm(Base):
    __tablename__ = "title_norm"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    family: Mapped[str] = mapped_column(String(120), index=True)
    canonical_title: Mapped[str] = mapped_column(String(120), index=True)
    aliases: Mapped[dict] = mapped_column(JSONB, default=dict)


class Skill(Base):
    __tablename__ = "skill"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    taxonomy_ref: Mapped[str | None] = mapped_column(String(120))
    aliases: Mapped[dict] = mapped_column(JSONB, default=dict)


class EducationNormalization(Base):
    __tablename__ = "education_normalization"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    raw_value: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    normalized_value: Mapped[str] = mapped_column(String(120), index=True)
    notes: Mapped[str | None] = mapped_column(String(255))


class JobPost(Base):
    __tablename__ = "job_post"
    # Note: This serves as jobs_normalized in the production plan
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(120))
    url: Mapped[str] = mapped_column(Text, unique=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    application_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    url_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    first_seen: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_seen: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # Discovery time of a publisher closure, never a substitute for the closing date.
    expiry_observed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    directory_observed_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    expiry_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    repost_count: Mapped[int] = mapped_column(Integer, default=0)
    org_id: Mapped[int | None] = mapped_column(ForeignKey("organization.id"))
    title_raw: Mapped[str] = mapped_column(String(255))
    title_norm_id: Mapped[int | None] = mapped_column(ForeignKey("title_norm.id"))
    location_id: Mapped[int | None] = mapped_column(ForeignKey("location.id"))
    tenure: Mapped[str | None] = mapped_column(String(50))
    salary_min: Mapped[float | None] = mapped_column(Float)
    salary_max: Mapped[float | None] = mapped_column(Float)
    currency: Mapped[str | None] = mapped_column(String(10))
    seniority: Mapped[str | None] = mapped_column(String(50))
    description_raw: Mapped[str | None] = mapped_column(Text)
    description_clean: Mapped[str | None] = mapped_column(Text)
    requirements_raw: Mapped[str | None] = mapped_column(Text)
    education: Mapped[str | None] = mapped_column(String(120))
    attachment_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    quality_score: Mapped[float | None] = mapped_column(Float)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    @classmethod
    def has_distinct_destination(cls):
        def separate(field):
            return field.is_not(None) & (field != "") & (field != cls.url)

        return separate(cls.application_url) | separate(cls.source_url)

    @classmethod
    def available_to_seekers(cls):
        # A directory observation applies only to the original fallback link.
        return (
            cls.is_active.is_(True)
            & cls.expiry_observed_at.is_(None)
            & (cls.directory_observed_at.is_(None) | cls.has_distinct_destination())
        )

    organization: Mapped["Organization"] = relationship(
        "Organization", foreign_keys=[org_id], lazy="select"
    )
    location: Mapped["Location"] = relationship(
        "Location", foreign_keys=[location_id], lazy="select"
    )
    title_norm: Mapped["TitleNorm"] = relationship(
        "TitleNorm", foreign_keys=[title_norm_id], lazy="select"
    )
    skills: Mapped[List["JobSkill"]] = relationship(
        "JobSkill", back_populates="job_post", lazy="select"
    )


class JobDedupeMap(Base):
    __tablename__ = "job_dedupe_map"
    job_id: Mapped[int] = mapped_column(ForeignKey("job_post.id"), primary_key=True)
    canonical_job_id: Mapped[int] = mapped_column(ForeignKey("job_post.id"), index=True)
    similarity_score: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(
        String(20), default="pending", server_default="pending", index=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    # PIPE-02: persisted 128-permutation MinHash values so incremental dedupe
    # does not rebuild signatures from raw descriptions on every run.
    minhash_signature: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)


class JobEntities(Base):
    __tablename__ = "job_entities"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("job_post.id"), unique=True)
    entities: Mapped[dict] = mapped_column(JSONB, default=dict)
    skills: Mapped[list] = mapped_column(JSONB, default=list)
    tools: Mapped[list] = mapped_column(JSONB, default=list)
    education: Mapped[dict] = mapped_column(JSONB, default=dict)
    experience: Mapped[dict] = mapped_column(JSONB, default=dict)


class JobEmbedding(Base):
    __tablename__ = "job_embeddings"
    __table_args__ = (
        Index(
            "uq_job_embeddings_job_model",
            "job_id",
            "model_name",
            unique=True,
        ),
        Index("ix_job_embeddings_model_name", "model_name"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("job_post.id"))
    model_name: Mapped[str] = mapped_column(String(100))
    # Note: vector type will be added via pgvector extension in Postgres
    vector_json: Mapped[dict] = mapped_column(JSONB, nullable=True)


class EmbeddingModel(Base):
    """EMB-01: explicit metadata for embedding model versions."""

    __tablename__ = "embedding_models"
    __table_args__ = (
        Index("uq_embedding_models_name", "name", unique=True),
        Index(
            "uq_embedding_models_single_active",
            "is_active",
            unique=True,
            sqlite_where=text("is_active = 1"),
            postgresql_where=text("is_active"),
        ),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    version: Mapped[str] = mapped_column(String(20), nullable=False, default="v1")
    hf_model_id: Mapped[str] = mapped_column(String(255), nullable=False)
    dimension: Mapped[int] = mapped_column(Integer, nullable=False, default=384)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )
    activated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class SkillTrendsMonthly(Base):
    __tablename__ = "skill_trends_monthly"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    skill: Mapped[str] = mapped_column(String(120), index=True)
    title_norm: Mapped[str] = mapped_column(String(120), index=True)
    month: Mapped[datetime] = mapped_column(DateTime, index=True)
    count: Mapped[int] = mapped_column(Integer, default=0)
    share: Mapped[float] = mapped_column(Float, default=0.0)


class RoleEvolution(Base):
    __tablename__ = "role_evolution"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title_norm: Mapped[str] = mapped_column(String(120), index=True)
    month: Mapped[datetime] = mapped_column(DateTime, index=True)
    top_skills: Mapped[dict] = mapped_column(JSONB, default=dict)


class RoleSkillBaseline(Base):
    __tablename__ = "role_skill_baseline"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    role_family: Mapped[str] = mapped_column(String(120), index=True)
    skill_name: Mapped[str] = mapped_column(String(120), index=True)
    skill_share: Mapped[float] = mapped_column(Float, default=0.0)
    low_confidence: Mapped[bool] = mapped_column(Boolean, default=False)
    sample_job_ids: Mapped[list] = mapped_column(JSONB, default=list)
    count_total_jobs_used: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        index=True,
    )


class RoleEducationBaseline(Base):
    __tablename__ = "role_education_baseline"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    role_family: Mapped[str] = mapped_column(String(120), index=True)
    education_level: Mapped[str] = mapped_column(String(120), index=True)
    education_share: Mapped[float] = mapped_column(Float, default=0.0)
    low_confidence: Mapped[bool] = mapped_column(Boolean, default=False)
    sample_job_ids: Mapped[list] = mapped_column(JSONB, default=list)
    count_total_jobs_used: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        index=True,
    )


class RoleExperienceBaseline(Base):
    __tablename__ = "role_experience_baseline"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    role_family: Mapped[str] = mapped_column(String(120), index=True)
    experience_band: Mapped[str] = mapped_column(String(120), index=True)
    experience_share: Mapped[float] = mapped_column(Float, default=0.0)
    low_confidence: Mapped[bool] = mapped_column(Boolean, default=False)
    sample_job_ids: Mapped[list] = mapped_column(JSONB, default=list)
    count_total_jobs_used: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        index=True,
    )


class RoleDemandSnapshot(Base):
    __tablename__ = "role_demand_snapshot"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    role_family: Mapped[str] = mapped_column(String(120), index=True)
    demand_count: Mapped[int] = mapped_column(Integer, default=0)
    low_confidence: Mapped[bool] = mapped_column(Boolean, default=False)
    sample_job_ids: Mapped[list] = mapped_column(JSONB, default=list)
    count_total_jobs_used: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        index=True,
    )


class TitleAdjacency(Base):
    __tablename__ = "title_adjacency"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title_a: Mapped[str] = mapped_column(String(120), index=True)
    title_b: Mapped[str] = mapped_column(String(120), index=True)
    similarity: Mapped[float] = mapped_column(Float)


class TenderNotice(Base):
    __tablename__ = "tender_notice"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(120), index=True)
    external_id: Mapped[str | None] = mapped_column(String(120), index=True)
    title: Mapped[str] = mapped_column(String(255))
    organization: Mapped[str | None] = mapped_column(String(255))
    category: Mapped[str | None] = mapped_column(String(120))
    location: Mapped[str | None] = mapped_column(String(120))
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    closing_at: Mapped[datetime | None] = mapped_column(DateTime)
    url: Mapped[str | None] = mapped_column(Text)
    description_raw: Mapped[str | None] = mapped_column(Text)
    meta_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SignalEvidence(Base):
    __tablename__ = "signal_evidence"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    evidence_type: Mapped[str] = mapped_column(String(120), index=True)
    source: Mapped[str | None] = mapped_column(String(120))
    source_url: Mapped[str | None] = mapped_column(Text)
    snippet: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    meta_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class TaskRoleMapping(Base):
    __tablename__ = "task_role_mapping"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    task_text: Mapped[str] = mapped_column(Text)
    role_family: Mapped[str] = mapped_column(String(120), index=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("signal_evidence.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class HiringSignal(Base):
    __tablename__ = "hiring_signal"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    signal_type: Mapped[str] = mapped_column(String(120), index=True)
    role_family: Mapped[str | None] = mapped_column(String(120), index=True)
    org_id: Mapped[int | None] = mapped_column(ForeignKey("organization.id"))
    score: Mapped[float] = mapped_column(Float, default=0.0)
    window_start: Mapped[datetime | None] = mapped_column(DateTime)
    window_end: Mapped[datetime | None] = mapped_column(DateTime)
    evidence_ids: Mapped[list] = mapped_column(JSONB, default=list)
    meta_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class IngestionState(Base):
    __tablename__ = "ingestion_state"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_key: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_item_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_cursor: Mapped[str | None] = mapped_column(String(255))
    last_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str | None] = mapped_column(String(120))
    meta_json: Mapped[dict] = mapped_column(JSONB, default=dict)


class JobSkill(Base):
    __tablename__ = "job_skill"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_post_id: Mapped[int] = mapped_column(ForeignKey("job_post.id"))
    skill_id: Mapped[int] = mapped_column(ForeignKey("skill.id"))
    confidence: Mapped[float] = mapped_column(Float, default=0.5)

    job_post: Mapped["JobPost"] = relationship(
        "JobPost", back_populates="skills", lazy="select"
    )


class ProcessingLog(Base):
    __tablename__ = "processing_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    process_type: Mapped[str] = mapped_column(String(120), index=True)
    results: Mapped[dict] = mapped_column(JSONB, default=dict)
    processed_at: Mapped[DateTime] = mapped_column(DateTime, default=datetime.utcnow)


class SalaryLowConfidenceEvent(Base):
    """AUD-37: persisted audit trail of low-confidence salary estimates."""

    __tablename__ = "salary_low_confidence_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    role_family: Mapped[str | None] = mapped_column(String(120), nullable=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    seniority: Mapped[str | None] = mapped_column(String(50), nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float)
    logged_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, index=True
    )


class MetricsDaily(Base):
    __tablename__ = "metrics_daily"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    date: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, index=True
    )
    role_family: Mapped[str | None] = mapped_column(String(120), index=True)
    location_key: Mapped[str | None] = mapped_column(String(120), index=True)
    postings: Mapped[int] = mapped_column(Integer, default=0)
    salary_p50: Mapped[float | None] = mapped_column(Float)
    tenure_mix_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    top_skills_json: Mapped[dict] = mapped_column(JSONB, default=dict)


class ConsumedRefreshToken(Base):
    __tablename__ = "consumed_refresh_tokens"
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uuid: Mapped[str] = mapped_column(
        String(36), unique=True, default=lambda: str(uuid.uuid4()), index=True
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    whatsapp_number: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    subscription_tier: Mapped[str] = mapped_column(String(50), default="basic")
    subscription_expires: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    # Incremented on sign-out and password change so previously issued JWTs
    # (access and refresh) stop working server-side.
    token_version: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_login: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    profile: Mapped["UserProfile"] = relationship(
        "UserProfile", back_populates="user", uselist=False
    )
    saved_jobs: Mapped[List["SavedJob"]] = relationship(
        "SavedJob", back_populates="user"
    )
    job_applications: Mapped[List["JobApplication"]] = relationship(
        "JobApplication", back_populates="user"
    )
    search_history: Mapped[List["SearchHistory"]] = relationship(
        "SearchHistory", back_populates="user"
    )
    notifications: Mapped[List["UserNotification"]] = relationship(
        "UserNotification", back_populates="user"
    )


class AccountDeletionRequest(Base):
    """One pending manual review per account. No profile data is copied."""

    __tablename__ = "account_deletion_requests"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        autoincrement=False,
    )
    requested_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class UserProfile(Base):
    __tablename__ = "user_profiles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)

    current_role: Mapped[str | None] = mapped_column(String(255), nullable=True)
    experience_level: Mapped[str | None] = mapped_column(String(50), nullable=True)
    education: Mapped[str | None] = mapped_column(Text, nullable=True)
    skills: Mapped[dict] = mapped_column(JSONB, default=dict)
    career_goals: Mapped[str | None] = mapped_column(Text, nullable=True)
    preferred_locations: Mapped[list] = mapped_column(JSONB, default=list)
    salary_expectations: Mapped[dict] = mapped_column(JSONB, default=dict)

    job_alert_preferences: Mapped[dict] = mapped_column(JSONB, default=dict)
    notification_preferences: Mapped[dict] = mapped_column(JSONB, default=dict)
    privacy_settings: Mapped[dict] = mapped_column(JSONB, default=dict)

    profile_completeness: Mapped[float] = mapped_column(Float, default=0.0)
    cv_data: Mapped[dict] = mapped_column(JSONB, default=dict)
    linkedin_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    portfolio_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # TODO-F02: certification names the seeker lists directly (strings).
    certifications: Mapped[list | None] = mapped_column(JSONB, nullable=True)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    user: Mapped["User"] = relationship("User", back_populates="profile")


class SavedJob(Base):
    __tablename__ = "saved_jobs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    job_post_id: Mapped[int] = mapped_column(ForeignKey("job_post.id"))
    saved_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    folder: Mapped[str | None] = mapped_column(String(100), nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="saved_jobs")
    job_post: Mapped["JobPost"] = relationship("JobPost")

    __table_args__ = (
        Index("idx_user_job_saved", "user_id", "job_post_id", unique=True),
    )


class JobApplication(Base):
    __tablename__ = "job_applications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    job_post_id: Mapped[int] = mapped_column(ForeignKey("job_post.id"))
    status: Mapped[str] = mapped_column(String(50), default="applied")
    applied_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_updated: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    cover_letter: Mapped[str | None] = mapped_column(Text, nullable=True)
    cv_version: Mapped[str | None] = mapped_column(String(100), nullable=True)
    application_source: Mapped[str | None] = mapped_column(String(100), nullable=True)
    referrer_info: Mapped[dict] = mapped_column(JSONB, default=dict)

    interview_dates: Mapped[list] = mapped_column(JSONB, default=list)
    feedback_received: Mapped[str | None] = mapped_column(Text, nullable=True)
    salary_offered: Mapped[dict] = mapped_column(JSONB, default=dict)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="job_applications")
    job_post: Mapped["JobPost"] = relationship("JobPost")

    __table_args__ = (
        Index("idx_user_job_application", "user_id", "job_post_id", unique=True),
    )


class SearchHistory(Base):
    __tablename__ = "search_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    query: Mapped[str] = mapped_column(String(500))
    filters: Mapped[dict] = mapped_column(JSONB, default=dict)
    results_count: Mapped[int] = mapped_column(Integer, default=0)
    clicked_jobs: Mapped[list] = mapped_column(JSONB, default=list)
    searched_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, index=True
    )

    user: Mapped["User"] = relationship("User", back_populates="search_history")


class UserNotification(Base):
    __tablename__ = "user_notifications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    type: Mapped[str] = mapped_column(String(50))
    title: Mapped[str] = mapped_column(String(255))
    message: Mapped[str] = mapped_column(Text)
    data: Mapped[dict] = mapped_column(JSONB, default=dict)

    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    delivered_via: Mapped[list] = mapped_column(JSONB, default=list)
    delivery_status: Mapped[dict] = mapped_column(JSONB, default=dict)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, index=True
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="notifications")


class PaymentOrder(Base):
    """A checkout for a paid plan (AUD-08).

    Paid access is granted only by fulfilling a pending order whose stored
    user, plan, amount, and currency match the provider's settlement. The
    pending -> fulfilled transition and the entitlement change share one
    transaction, so a duplicate or concurrent notification grants once.
    """

    __tablename__ = "payment_orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_ref: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, default=lambda: uuid.uuid4().hex
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    plan_code: Mapped[str] = mapped_column(String(50))
    provider: Mapped[str] = mapped_column(String(20))
    # Whole currency units, as in the plan catalog (e.g. 300 KES).
    amount: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3))
    # pending | fulfilled | failed | rejected
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    provider_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    fulfilled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    __table_args__ = (
        Index(
            "uq_payment_orders_provider_ref",
            "provider",
            "provider_ref",
            unique=True,
        ),
    )


class UserJobRecommendation(Base):
    __tablename__ = "user_job_recommendations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    job_post_id: Mapped[int] = mapped_column(ForeignKey("job_post.id"))

    match_score: Mapped[float] = mapped_column(Float)
    skill_match_score: Mapped[float] = mapped_column(Float)
    location_match_score: Mapped[float] = mapped_column(Float)
    salary_match_score: Mapped[float] = mapped_column(Float)
    experience_match_score: Mapped[float] = mapped_column(Float)

    match_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    missing_skills: Mapped[list] = mapped_column(JSONB, default=list)
    matching_skills: Mapped[list] = mapped_column(JSONB, default=list)

    recommended_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, index=True
    )
    algorithm_version: Mapped[str] = mapped_column(String(50), default="v1.0")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    viewed: Mapped[bool] = mapped_column(Boolean, default=False)
    clicked: Mapped[bool] = mapped_column(Boolean, default=False)
    dismissed: Mapped[bool] = mapped_column(Boolean, default=False)

    __table_args__ = (
        Index("idx_user_job_recommendation", "user_id", "job_post_id", unique=True),
    )


class CompanyReview(Base):
    __tablename__ = "company_reviews"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organization.id"))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    overall_rating: Mapped[float] = mapped_column(Float)
    work_life_balance: Mapped[float | None] = mapped_column(Float, nullable=True)
    compensation: Mapped[float | None] = mapped_column(Float, nullable=True)
    career_growth: Mapped[float | None] = mapped_column(Float, nullable=True)
    management: Mapped[float | None] = mapped_column(Float, nullable=True)
    culture: Mapped[float | None] = mapped_column(Float, nullable=True)

    title: Mapped[str] = mapped_column(String(255))
    review_text: Mapped[str] = mapped_column(Text)
    pros: Mapped[str | None] = mapped_column(Text, nullable=True)
    cons: Mapped[str | None] = mapped_column(Text, nullable=True)
    advice_to_management: Mapped[str | None] = mapped_column(Text, nullable=True)

    job_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    employment_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    employment_duration: Mapped[str | None] = mapped_column(String(100), nullable=True)

    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    is_approved: Mapped[bool] = mapped_column(Boolean, default=False)
    moderation_status: Mapped[str] = mapped_column(
        String(20), default="pending", server_default="pending", index=True
    )
    moderation_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    moderated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    moderated_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )


class SkillAssessment(Base):
    __tablename__ = "skill_assessments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    skill_id: Mapped[int] = mapped_column(ForeignKey("skill.id"))

    score: Mapped[float] = mapped_column(Float)
    level: Mapped[str] = mapped_column(String(50))
    percentile: Mapped[float | None] = mapped_column(Float, nullable=True)

    assessment_type: Mapped[str] = mapped_column(String(50))
    questions_total: Mapped[int] = mapped_column(Integer)
    questions_correct: Mapped[int] = mapped_column(Integer)
    time_taken_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    is_certified: Mapped[bool] = mapped_column(Boolean, default=False)
    certificate_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    taken_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (Index("idx_user_skill_assessment", "user_id", "skill_id"),)


class JobAlert(Base):
    __tablename__ = "job_alerts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))

    name: Mapped[str] = mapped_column(String(255))
    query: Mapped[str] = mapped_column(String(500))
    filters: Mapped[dict] = mapped_column(JSONB, default=dict)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    frequency: Mapped[str] = mapped_column(String(50), default="daily")
    delivery_methods: Mapped[list] = mapped_column(JSONB, default=list)

    # Legacy delivery_methods included email by default and do not prove consent.
    delivery_opted_in_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    jobs_found_total: Mapped[int] = mapped_column(Integer, default=0)
    last_triggered: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_jobs_count: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class JobAlertDelivery(Base):
    """One recorded alert delivery per alert and matched job (TODO-F03).

    The unique (alert_id, job_post_id) index makes timer reruns idempotent: a
    job already included in a notification or email for an alert is never
    delivered again for that alert.
    """

    __tablename__ = "job_alert_delivery"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    alert_id: Mapped[int] = mapped_column(
        ForeignKey("job_alerts.id", ondelete="CASCADE"), index=True
    )
    job_post_id: Mapped[int] = mapped_column(
        ForeignKey("job_post.id", ondelete="CASCADE"), index=True
    )
    notification_id: Mapped[int | None] = mapped_column(
        ForeignKey("user_notifications.id", ondelete="SET NULL"), nullable=True
    )
    frequency: Mapped[str] = mapped_column(String(50))
    notified_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index(
            "uq_job_alert_delivery_alert_job",
            "alert_id",
            "job_post_id",
            unique=True,
        ),
    )


class InterviewPreparation(Base):
    __tablename__ = "interview_preparations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    job_application_id: Mapped[int | None] = mapped_column(
        ForeignKey("job_applications.id"), nullable=True
    )

    company_name: Mapped[str] = mapped_column(String(255))
    role_title: Mapped[str] = mapped_column(String(255))
    interview_type: Mapped[str] = mapped_column(String(50))
    scheduled_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    questions_practiced: Mapped[list] = mapped_column(JSONB, default=list)
    research_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    preparation_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    suggested_questions: Mapped[list] = mapped_column(JSONB, default=list)
    company_insights: Mapped[dict] = mapped_column(JSONB, default=dict)
    role_specific_tips: Mapped[list] = mapped_column(JSONB, default=list)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class UserAnalytics(Base):
    __tablename__ = "user_analytics"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    session_id: Mapped[str] = mapped_column(String(100))
    event_type: Mapped[str] = mapped_column(String(50))
    event_data: Mapped[dict] = mapped_column(JSONB, default=dict)

    page_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    referrer: Mapped[str | None] = mapped_column(String(500), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(500), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)

    timestamp: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, index=True
    )


class BetaSignup(Base):
    """Beta program participant (VIP Beta Program for proof generation)."""

    __tablename__ = "beta_signups"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    phone: Mapped[str] = mapped_column(String(20))
    university: Mapped[str] = mapped_column(String(255), index=True)
    year_of_study: Mapped[str] = mapped_column(String(50))
    field_of_study: Mapped[str] = mapped_column(String(255))
    skills: Mapped[str] = mapped_column(Text)
    career_goals: Mapped[str] = mapped_column(Text)

    status: Mapped[str] = mapped_column(String(50), default="pending")
    signed_up_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    rewarded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    profile_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    jobs_viewed: Mapped[int] = mapped_column(Integer, default=0)
    jobs_saved: Mapped[int] = mapped_column(Integer, default=0)
    jobs_applied: Mapped[int] = mapped_column(Integer, default=0)
    searches_performed: Mapped[int] = mapped_column(Integer, default=0)
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class BetaActivity(Base):
    """Track beta user activity for analytics and ROI proof."""

    __tablename__ = "beta_activities"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    beta_id: Mapped[int] = mapped_column(ForeignKey("beta_signups.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(50), index=True)
    event_data: Mapped[dict] = mapped_column(JSONB, default=dict)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, index=True
    )


# ---------------------------------------------------------------------------
# T-DS-911: Serve-time search feature log
# ---------------------------------------------------------------------------


class SearchServingLog(Base):
    """One row per search request — captures query, candidate set, and scores.

    Used by the ranking trainer (T-DS-916) to replace synthetic similarity
    placeholders with actual serve-time signals.
    """

    __tablename__ = "search_serving_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    session_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    query: Mapped[str] = mapped_column(String(500), default="")
    # Filters sent with the request (role_family, seniority, location, …)
    filters: Mapped[dict] = mapped_column(JSONB, default=dict)
    # Ordered list of job_ids returned (position == rank)
    result_job_ids: Mapped[list] = mapped_column(JSONB, default=list)
    # Per-job similarity / heuristic scores at serve time (parallel list)
    result_scores: Mapped[list] = mapped_column(JSONB, default=list)
    # Pre-ranking feature vectors keyed by job_id (for offline eval)
    result_features: Mapped[dict] = mapped_column(JSONB, default=dict)
    # Search mode (standard / guided)
    mode: Mapped[str] = mapped_column(String(50), default="standard")
    served_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, index=True
    )


# ---------------------------------------------------------------------------
# T-DS-912/913: Application funnel events + structured rejection reasons
# ---------------------------------------------------------------------------

# Valid funnel stages in order
APPLICATION_STAGES = [
    "viewed",
    "applied",
    "shortlisted",
    "interviewed",
    "rejected",
    "offered",
    "hired",
]

# Structured rejection reason taxonomy
REJECTION_REASONS = [
    "skills_mismatch",
    "experience_insufficient",
    "education_mismatch",
    "location_mismatch",
    "salary_mismatch",
    "role_filled",
    "over_qualified",
    "culture_fit",
    "no_response",
    "other",
]


class ApplicationFunnelEvent(Base):
    """Immutable stage-transition record for a job application.

    Each row records a *transition* into a funnel stage, with optional
    actor (who triggered it) and structured reason.  This drives both
    feedback loops (T-DS-961/962) and ranking outcome learning (T-DS-963).
    """

    __tablename__ = "application_funnel_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("job_applications.id"), index=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    job_post_id: Mapped[int] = mapped_column(ForeignKey("job_post.id"), index=True)

    # One of APPLICATION_STAGES
    stage: Mapped[str] = mapped_column(String(50), index=True)
    # Who triggered this transition: "user", "employer", "system"
    actor: Mapped[str] = mapped_column(String(50), default="system")
    # Structured reason (from REJECTION_REASONS or free-form for other stages)
    reason: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Employer-facing details / candidate-facing feedback message
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Extra data (assessment scores, interview round, …)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)

    event_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, index=True
    )

    __table_args__ = (Index("idx_funnel_event_app_stage", "application_id", "stage"),)


# ---------------------------------------------------------------------------
# T-DS-931: Candidate evidence schema
# ---------------------------------------------------------------------------


class CandidateEvidence(Base):
    """Structured evidence items attached to a candidate's profile.

    Covers portfolio items, projects, work samples, gig/informal work,
    and certifications. Populated via CV ingestion (T-DS-932) or manual entry.
    """

    __tablename__ = "candidate_evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)

    # evidence_type: portfolio_item | project | work_sample | gig | informal_work | certification
    evidence_type: Mapped[str] = mapped_column(String(60), index=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Skills this evidence demonstrates, stored as list of skill name strings
    skills_demonstrated: Mapped[list] = mapped_column(JSONB, default=list)

    # Optional date range for the evidence (e.g. employment period, project dates)
    start_date: Mapped[str | None] = mapped_column(String(20), nullable=True)  # YYYY-MM
    end_date: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )  # YYYY-MM or "present"

    # source tracks how this item entered the system
    source: Mapped[str] = mapped_column(
        String(60), default="self_reported", server_default="self_reported"
    )

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    provenance: Mapped[List["VerificationProvenance"]] = relationship(
        "VerificationProvenance",
        back_populates="evidence",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("idx_candidate_evidence_user_type", "user_id", "evidence_type"),
    )


# ---------------------------------------------------------------------------
# T-DS-933: Verification provenance schema
# ---------------------------------------------------------------------------


class VerificationProvenance(Base):
    """Tracks how an evidence item was verified and its confidence metadata.

    Linked to CandidateEvidence. Supports multiple provenance records per
    evidence item (e.g. self-reported then later assessment-verified).
    """

    __tablename__ = "verification_provenance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    evidence_id: Mapped[int] = mapped_column(
        ForeignKey("candidate_evidence.id"), index=True
    )

    # source: self_reported | cv_extracted | assessment_verified | employer_confirmed
    evidence_source: Mapped[str] = mapped_column(String(60), index=True)

    # Version of the assessment or extraction pipeline that produced this record
    assessment_version: Mapped[str | None] = mapped_column(String(60), nullable=True)

    confidence: Mapped[float] = mapped_column(Float, default=0.5)

    # ISO date string (YYYY-MM-DD) after which this provenance record expires
    expiry_date: Mapped[str | None] = mapped_column(String(20), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    evidence: Mapped["CandidateEvidence"] = relationship(
        "CandidateEvidence", back_populates="provenance"
    )


# ---------------------------------------------------------------------------
# T-DS-941: Assessment question bank
# ---------------------------------------------------------------------------


class AssessmentQuestion(Base):
    """MCQ question derived from real job market requirements for a role family.

    Seeded by the question bank seeder from RoleSkillBaseline data.
    """

    __tablename__ = "assessment_question"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    skill_name: Mapped[str] = mapped_column(String(120), index=True)
    role_family: Mapped[str] = mapped_column(String(120), index=True)

    question_text: Mapped[str] = mapped_column(Text)
    # JSON list of 4 answer strings
    options: Mapped[list] = mapped_column(JSONB, default=list)
    # 0-based index into options that is correct
    correct_index: Mapped[int] = mapped_column(Integer)

    # difficulty: 1=awareness, 2=application, 3=expert
    difficulty: Mapped[int] = mapped_column(Integer, default=1)

    # Version of the question bank this row belongs to
    question_bank_version: Mapped[str] = mapped_column(
        String(30), default="v1", server_default="v1", index=True
    )

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_aq_role_skill", "role_family", "skill_name"),
        Index("idx_aq_role_version", "role_family", "question_bank_version"),
    )


# ---------------------------------------------------------------------------
# T-DS-942: Assessment session + answers
# ---------------------------------------------------------------------------


class AssessmentSession(Base):
    """Tracks one assessment attempt by a user for a role family."""

    __tablename__ = "assessment_session"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    role_family: Mapped[str] = mapped_column(String(120), index=True)

    # status: in_progress | completed | abandoned
    status: Mapped[str] = mapped_column(
        String(20), default="in_progress", server_default="in_progress", index=True
    )

    # Ordered list of question IDs assigned to this session
    question_ids: Mapped[list] = mapped_column(JSONB, default=list)

    # T-DS-943: version of question bank used for this session
    question_bank_version: Mapped[str] = mapped_column(
        String(30), default="v1", server_default="v1"
    )

    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    questions_total: Mapped[int] = mapped_column(Integer, default=0)
    questions_correct: Mapped[int] = mapped_column(Integer, default=0)

    # T-DS-943: percentile among all completed sessions for same role_family
    percentile: Mapped[float | None] = mapped_column(Float, nullable=True)
    level: Mapped[str | None] = mapped_column(String(30), nullable=True)

    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    answers: Mapped[List["AssessmentSessionAnswer"]] = relationship(
        "AssessmentSessionAnswer",
        back_populates="session",
        cascade="all, delete-orphan",
    )

    __table_args__ = (Index("idx_as_user_role", "user_id", "role_family"),)


class AssessmentSessionAnswer(Base):
    """One question-answer pair within an assessment session."""

    __tablename__ = "assessment_session_answer"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_session.id"), index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_question.id"), index=True
    )
    selected_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    answered_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    session: Mapped["AssessmentSession"] = relationship(
        "AssessmentSession", back_populates="answers"
    )


# ---------------------------------------------------------------------------
# T-DS-961: Employer quick-rating taxonomy
# ---------------------------------------------------------------------------

# Quick sentiment ratings an employer can attach to a candidate review
EMPLOYER_RATING_SENTIMENTS = ["strong_yes", "yes", "maybe", "no", "strong_no"]

# Reasons an employer provides alongside a rating (overlaps rejection taxonomy)
EMPLOYER_RATING_REASONS = [
    "skills_mismatch",
    "experience_insufficient",
    "education_mismatch",
    "location_mismatch",
    "salary_mismatch",
    "role_filled",
    "over_qualified",
    "culture_fit",
    "strong_technical_fit",
    "good_communication",
    "relevant_experience",
    "great_portfolio",
    "other",
]


class EmployerCandidateRating(Base):
    """Structured quick-rating an employer attaches to a candidate for a job.

    Distinct from ApplicationFunnelEvent: ratings capture the employer's
    subjective assessment after reviewing a shortlist entry. They feed back
    into ranking (T-DS-963) and intelligence (T-DS-964).
    """

    __tablename__ = "employer_candidate_rating"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employer_account_id: Mapped[int] = mapped_column(
        ForeignKey("employer_account.id"), index=True
    )
    rated_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    candidate_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    job_post_id: Mapped[int] = mapped_column(ForeignKey("job_post.id"), index=True)

    # One of EMPLOYER_RATING_SENTIMENTS
    sentiment: Mapped[str] = mapped_column(String(30), index=True)
    # One of EMPLOYER_RATING_REASONS (nullable — sentiment-only ratings allowed)
    reason: Mapped[str | None] = mapped_column(String(60), nullable=True)
    # Free-text comment
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Funnel stage at the time of rating (e.g. "shortlisted", "interviewed")
    stage_at_rating: Mapped[str | None] = mapped_column(String(30), nullable=True)

    rated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, index=True
    )

    __table_args__ = (
        Index(
            "idx_ecr_employer_candidate_job",
            "employer_account_id",
            "candidate_user_id",
            "job_post_id",
        ),
    )


# ---------------------------------------------------------------------------
# T-DS-951: Employer / recruiter account and permissions model
# ---------------------------------------------------------------------------


class EmployerAccount(Base):
    """An employer or recruiting organisation registered on the platform.

    Linked to an existing Organization record.  Holds the employer-side
    subscription plan and verification status.
    """

    __tablename__ = "employer_account"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organization.id"), unique=True, index=True
    )

    # plan: free | starter | growth | enterprise
    plan: Mapped[str] = mapped_column(
        String(30), default="free", server_default="free", index=True
    )
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    users: Mapped[List["EmployerUser"]] = relationship(
        "EmployerUser", back_populates="employer_account", cascade="all, delete-orphan"
    )
    shortlists: Mapped[List["CandidateShortlist"]] = relationship(
        "CandidateShortlist",
        back_populates="employer_account",
        cascade="all, delete-orphan",
    )


class EmployerUser(Base):
    """Junction between a User and an EmployerAccount with a scoped role.

    role: admin | recruiter | viewer
    """

    __tablename__ = "employer_user"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employer_account_id: Mapped[int] = mapped_column(
        ForeignKey("employer_account.id"), index=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)

    # role: admin | recruiter | viewer
    role: Mapped[str] = mapped_column(
        String(30), default="recruiter", server_default="recruiter"
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    employer_account: Mapped["EmployerAccount"] = relationship(
        "EmployerAccount", back_populates="users"
    )

    __table_args__ = (
        Index(
            "idx_employer_user_account_user",
            "employer_account_id",
            "user_id",
            unique=True,
        ),
    )


# ---------------------------------------------------------------------------
# T-DS-953: Candidate shortlist (saved pre-screening results)
# ---------------------------------------------------------------------------


class CandidateShortlist(Base):
    """A named shortlist of pre-screened candidates for a specific job.

    Created by an employer user; stores the job context and metadata.
    Entries are stored in CandidateShortlistEntry.
    """

    __tablename__ = "candidate_shortlist"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employer_account_id: Mapped[int] = mapped_column(
        ForeignKey("employer_account.id"), index=True
    )
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    job_post_id: Mapped[int] = mapped_column(ForeignKey("job_post.id"), index=True)

    name: Mapped[str] = mapped_column(String(255), default="Shortlist")
    # status: draft | active | archived
    status: Mapped[str] = mapped_column(
        String(30), default="active", server_default="active", index=True
    )

    # Intelligence sidecar attached at creation time (T-DS-954)
    intelligence_sidecar: Mapped[dict] = mapped_column(JSONB, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    employer_account: Mapped["EmployerAccount"] = relationship(
        "EmployerAccount", back_populates="shortlists"
    )
    entries: Mapped[List["CandidateShortlistEntry"]] = relationship(
        "CandidateShortlistEntry",
        back_populates="shortlist",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("idx_shortlist_employer_job", "employer_account_id", "job_post_id"),
    )


class CandidateShortlistEntry(Base):
    """One scored candidate within a CandidateShortlist.

    Stores the full score breakdown and explanation bundle produced by the
    prescreening service (T-DS-952).
    """

    __tablename__ = "candidate_shortlist_entry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    shortlist_id: Mapped[int] = mapped_column(
        ForeignKey("candidate_shortlist.id"), index=True
    )
    candidate_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)

    # Overall fit score [0, 1]
    overall_score: Mapped[float] = mapped_column(Float, default=0.0)

    # Component scores stored as JSON {skill_score, evidence_score, profile_score}
    score_breakdown: Mapped[dict] = mapped_column(JSONB, default=dict)

    # Human-readable explanation bundle
    explanation: Mapped[dict] = mapped_column(JSONB, default=dict)

    # rank within this shortlist (1 = best)
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    shortlist: Mapped["CandidateShortlist"] = relationship(
        "CandidateShortlist", back_populates="entries"
    )

    __table_args__ = (
        Index(
            "idx_shortlist_entry_shortlist_candidate",
            "shortlist_id",
            "candidate_user_id",
            unique=True,
        ),
    )
