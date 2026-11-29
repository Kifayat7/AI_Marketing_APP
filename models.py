from datetime import datetime
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from database import Base

def _reuse_if_mapped(cls_name: str):
    return Base.registry._class_registry.get(cls_name)



class Role(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(64), unique=True, nullable=False)
    description = Column(String(255), default="")

    users = relationship("User", back_populates="role")


class User(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(160), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="SET NULL"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_email_verified = Column(Boolean, default=False, nullable=False)
    verification_code = Column(String(12), nullable=True)
    verification_expires_at = Column(DateTime, nullable=True)
    is_payment_approved = Column(Boolean, default=False, nullable=False)
    payment_currency = Column(String(10), default="PKR")
    payment_amount = Column(Float, default=0.0)
    payment_reference = Column(String(160), default="")
    payment_notes = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_login = Column(DateTime, nullable=True)

    role = relationship("Role", back_populates="users")
    client = relationship("Client", foreign_keys=[client_id], back_populates="users")
    owned_clients = relationship("Client", foreign_keys="Client.owner_user_id", back_populates="owner")
    activity_logs = relationship("ActivityLog", back_populates="user")
    payment_requests = relationship("PaymentRequest", back_populates="user", cascade="all, delete-orphan")


class PaymentRequest(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "payment_requests"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    currency = Column(String(10), default="PKR", nullable=False)
    amount = Column(Float, default=0.0, nullable=False)
    method = Column(String(80), default="Bank / Wallet")
    reference_code = Column(String(160), nullable=False)
    notes = Column(Text, default="")
    status = Column(String(32), default="Pending", nullable=False)
    submitted_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    reviewed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="payment_requests")


class Client(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "clients"

    id = Column(Integer, primary_key=True, index=True)
    owner_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    business_name = Column(String(160), unique=True, index=True, nullable=False)
    contact_person = Column(String(120), default="")
    email = Column(String(160), default="")
    phone = Column(String(50), default="")
    category = Column(String(100), default="General")
    website = Column(String(255), default="")
    description = Column(Text, default="")
    brand_colors = Column(String(120), default="#2563EB, #0F172A")
    target_audience = Column(Text, default="")
    marketing_objectives = Column(Text, default="")
    notes = Column(Text, default="")
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    owner = relationship("User", foreign_keys=[owner_user_id], back_populates="owned_clients")
    users = relationship("User", foreign_keys=[User.client_id], back_populates="client")
    social_accounts = relationship("SocialAccount", back_populates="client", cascade="all, delete-orphan")
    posts = relationship("Post", back_populates="client", cascade="all, delete-orphan")
    campaigns = relationship("Campaign", back_populates="client", cascade="all, delete-orphan")
    email_campaigns = relationship("EmailCampaign", back_populates="client", cascade="all, delete-orphan")
    email_contacts = relationship("EmailContact", back_populates="client", cascade="all, delete-orphan")
    customers = relationship("Customer", back_populates="client", cascade="all, delete-orphan")
    media_files = relationship("MediaFile", back_populates="client", cascade="all, delete-orphan")
    analytics_records = relationship("AnalyticsRecord", back_populates="client", cascade="all, delete-orphan")
    activity_logs = relationship("ActivityLog", back_populates="client")
    settings = relationship("ClientSetting", back_populates="client", uselist=False, cascade="all, delete-orphan")


class ClientSetting(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "client_settings"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), unique=True, nullable=False)
    timezone = Column(String(64), default="UTC")
    default_tone = Column(String(64), default="Professional")
    default_language = Column(String(64), default="English")
    auto_hashtags = Column(Boolean, default=True)
    demo_mode = Column(Boolean, default=True)

    client = relationship("Client", back_populates="settings")


class SocialAccount(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "social_accounts"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    platform = Column(String(40), nullable=False)
    account_name = Column(String(160), nullable=False)
    external_id = Column(String(160), default="")
    is_demo = Column(Boolean, default=True)
    status = Column(String(40), default="Connected")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    client = relationship("Client", back_populates="social_accounts")
    token = relationship("SocialToken", back_populates="social_account", uselist=False, cascade="all, delete-orphan")


class SocialToken(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "social_tokens"

    id = Column(Integer, primary_key=True, index=True)
    social_account_id = Column(Integer, ForeignKey("social_accounts.id", ondelete="CASCADE"), unique=True, nullable=False)
    encrypted_access_token = Column(Text, nullable=False)
    encrypted_refresh_token = Column(Text, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    social_account = relationship("SocialAccount", back_populates="token")


class Campaign(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "campaigns"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(160), nullable=False)
    campaign_type = Column(String(80), default="Brand Awareness")
    objective = Column(Text, default="")
    description = Column(Text, default="")
    platforms = Column(String(160), default="Facebook, Instagram, LinkedIn")
    budget = Column(Float, default=0.0)
    status = Column(String(40), default="Active")
    start_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    client = relationship("Client", back_populates="campaigns")
    posts = relationship("Post", back_populates="campaign")
    analytics_records = relationship("AnalyticsRecord", back_populates="campaign")


class MediaFile(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "media_files"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_type = Column(String(40), default="image")
    folder = Column(String(100), default="General")
    description = Column(Text, default="")
    file_size_kb = Column(Float, default=0.0)
    uploaded_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    client = relationship("Client", back_populates="media_files")
    posts = relationship("Post", back_populates="media_file")


class Post(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "posts"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    campaign_id = Column(Integer, ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True)
    media_file_id = Column(Integer, ForeignKey("media_files.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(200), default="")
    caption = Column(Text, nullable=False)
    headline = Column(String(255), default="")
    hashtags = Column(Text, default="")
    cta = Column(String(160), default="")
    platforms = Column(String(160), default="Facebook")
    status = Column(String(40), default="Draft")
    published_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    client = relationship("Client", back_populates="posts")
    campaign = relationship("Campaign", back_populates="posts")
    media_file = relationship("MediaFile", back_populates="posts")
    schedule = relationship("ScheduledPost", back_populates="post", uselist=False, cascade="all, delete-orphan")


class ScheduledPost(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "scheduled_posts"

    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(Integer, ForeignKey("posts.id", ondelete="CASCADE"), unique=True, nullable=False)
    scheduled_for = Column(DateTime, nullable=False)
    timezone = Column(String(64), default="UTC")
    status = Column(String(40), default="Pending")
    error_message = Column(Text, default="")
    updated_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    post = relationship("Post", back_populates="schedule")


class EmailCampaign(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "email_campaigns"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(160), nullable=False)
    subject = Column(String(255), nullable=False)
    body = Column(Text, default="")
    segment_name = Column(String(100), default="All Subscribers")
    status = Column(String(40), default="Draft")
    sent_count = Column(Integer, default=0)
    open_rate = Column(Float, default=0.0)
    click_rate = Column(Float, default=0.0)
    is_demo = Column(Boolean, default=True)
    sent_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    client = relationship("Client", back_populates="email_campaigns")


class EmailContact(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "email_contacts"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    email = Column(String(160), nullable=False)
    full_name = Column(String(120), default="")
    group_name = Column(String(100), default="General")
    consent_given = Column(Boolean, default=True)
    unsubscribed = Column(Boolean, default=False)
    bounced = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    client = relationship("Client", back_populates="email_contacts")


class Customer(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    full_name = Column(String(140), nullable=False)
    email = Column(String(160), default="")
    phone = Column(String(50), default="")
    category = Column(String(80), default="Lead")
    status = Column(String(50), default="Active")
    notes = Column(Text, default="")
    last_contacted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    client = relationship("Client", back_populates="customers")


class AnalyticsRecord(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "analytics_records"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    campaign_id = Column(Integer, ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True)
    platform = Column(String(50), default="Facebook")
    month_label = Column(String(20), default="2026-11")
    recorded_date = Column(DateTime, default=datetime.utcnow, nullable=False)
    likes = Column(Integer, default=0)
    comments = Column(Integer, default=0)
    shares = Column(Integer, default=0)
    reach = Column(Integer, default=0)
    impressions = Column(Integer, default=0)
    clicks = Column(Integer, default=0)
    follower_growth = Column(Integer, default=0)
    source_type = Column(String(40), default="Demo Data")

    client = relationship("Client", back_populates="analytics_records")
    campaign = relationship("Campaign", back_populates="analytics_records")


class ActivityLog(Base):
    __table_args__ = {"extend_existing": True}
    __tablename__ = "activity_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="SET NULL"), nullable=True)
    action = Column(String(160), nullable=False)
    details = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="activity_logs")
    client = relationship("Client", back_populates="activity_logs")
