"""All database tables (SQLAlchemy 2.x). Every client-related table carries client_id."""
from sqlalchemy import (Column, Integer, String, Text, Boolean, DateTime, Date, Float, ForeignKey, LargeBinary)
from sqlalchemy.orm import declarative_base, relationship
from utils.helpers import utcnow

Base = declarative_base()
CASCADE = "all, delete-orphan"


def _cid():
    return Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)


class Role(Base):
    __tablename__ = "roles"
    id = Column(Integer, primary_key=True)
    name = Column(String(50), unique=True, nullable=False)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default="Agency Admin")
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="SET NULL"), nullable=True)  # for Client Users
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utcnow)
    # --- SaaS columns (nullable so old databases can be upgraded in place) ---
    business_name = Column(String(200))
    phone = Column(String(50))
    email_verified = Column(Boolean, default=False)
    status = Column(String(20), default="active")        # active / suspended / rejected (set by the owner)
    tenant_id = Column(Integer, index=True)              # the agency account this user belongs to
    failed_logins = Column(Integer, default=0)
    locked_until = Column(DateTime)
    last_login = Column(DateTime)


class Client(Base):
    __tablename__ = "clients"
    id = Column(Integer, primary_key=True)
    business_name = Column(String(200), nullable=False, index=True)
    contact_person = Column(String(120))
    email = Column(String(255))
    phone = Column(String(50))
    category = Column(String(80))
    website = Column(String(255))
    description = Column(Text)
    brand_primary = Column(String(9), default="#6d4aff")
    brand_secondary = Column(String(9), default="#1e1b4b")
    target_audience = Column(Text)
    objectives = Column(Text)
    notes = Column(Text)
    is_active = Column(Boolean, default=True, nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utcnow)
    tenant_id = Column(Integer, index=True)              # which agency owns this client (data isolation)

    accounts = relationship("SocialAccount", cascade=CASCADE, passive_deletes=True)
    posts = relationship("Post", cascade=CASCADE, passive_deletes=True)
    campaigns = relationship("Campaign", cascade=CASCADE, passive_deletes=True)
    email_campaigns = relationship("EmailCampaign", cascade=CASCADE, passive_deletes=True)
    contacts = relationship("EmailContact", cascade=CASCADE, passive_deletes=True)
    customers = relationship("Customer", cascade=CASCADE, passive_deletes=True)
    media = relationship("MediaFile", cascade=CASCADE, passive_deletes=True)
    analytics = relationship("Analytics", cascade=CASCADE, passive_deletes=True)
    settings = relationship("ClientSetting", cascade=CASCADE, passive_deletes=True)


class SocialAccount(Base):
    __tablename__ = "social_accounts"
    id = Column(Integer, primary_key=True)
    client_id = _cid()
    platform = Column(String(30), nullable=False)
    account_name = Column(String(200), nullable=False)
    external_id = Column(String(120))
    status = Column(String(30), default="disconnected")  # connected / expired / disconnected / demo
    is_demo = Column(Boolean, default=False, nullable=False)
    connected_at = Column(DateTime)
    last_error = Column(Text)
    token = relationship("SocialToken", cascade=CASCADE, passive_deletes=True, uselist=False)


class SocialToken(Base):
    """Only OAuth tokens are ever stored (never passwords). Encrypted in the Phase 3 integration."""
    __tablename__ = "social_tokens"
    id = Column(Integer, primary_key=True)
    account_id = Column(Integer, ForeignKey("social_accounts.id", ondelete="CASCADE"), nullable=False)
    token_encrypted = Column(Text)
    refresh_token_encrypted = Column(Text)
    expires_at = Column(DateTime)


class Campaign(Base):
    __tablename__ = "campaigns"
    id = Column(Integer, primary_key=True)
    client_id = _cid()
    name = Column(String(200), nullable=False)
    type = Column(String(60))
    objective = Column(Text)
    start_date = Column(Date)
    end_date = Column(Date)
    platforms = Column(String(120))
    budget = Column(Float, default=0)
    description = Column(Text)
    status = Column(String(30), default="active")
    created_at = Column(DateTime, default=utcnow)


class Post(Base):
    """A post and its schedule (status: draft / scheduled / published / failed)."""
    __tablename__ = "posts"
    id = Column(Integer, primary_key=True)
    client_id = _cid()
    campaign_id = Column(Integer, ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True)
    account_id = Column(Integer, ForeignKey("social_accounts.id", ondelete="SET NULL"), nullable=True)
    platform = Column(String(30), nullable=False)
    headline = Column(String(255))
    caption = Column(Text)
    hashtags = Column(Text)
    media_path = Column(String(500))
    status = Column(String(20), default="draft", nullable=False, index=True)
    scheduled_at = Column(DateTime)
    published_at = Column(DateTime)
    external_post_id = Column(String(120))
    error_message = Column(Text)
    media_id = Column(Integer)                 # picture/video from the Media Library
    media_url = Column(String(500))            # public HTTPS link (needed by Instagram)
    retry_count = Column(Integer, default=0)
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utcnow)


class Analytics(Base):
    __tablename__ = "analytics"
    id = Column(Integer, primary_key=True)
    client_id = _cid()
    post_id = Column(Integer, ForeignKey("posts.id", ondelete="SET NULL"), nullable=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True)
    platform = Column(String(30))
    date = Column(Date, nullable=False)
    likes = Column(Integer, default=0)
    comments = Column(Integer, default=0)
    shares = Column(Integer, default=0)
    reach = Column(Integer, default=0)
    impressions = Column(Integer, default=0)
    clicks = Column(Integer, default=0)
    followers = Column(Integer, default=0)
    source = Column(String(20), default="manual")  # api / manual / demo


class EmailCampaign(Base):
    __tablename__ = "email_campaigns"
    id = Column(Integer, primary_key=True)
    client_id = _cid()
    name = Column(String(200), nullable=False)
    subject = Column(String(255))
    body = Column(Text)
    status = Column(String(20), default="draft")
    sent_count = Column(Integer, default=0)
    open_count = Column(Integer, default=0)
    click_count = Column(Integer, default=0)
    sent_at = Column(DateTime)
    created_at = Column(DateTime, default=utcnow)


class EmailContact(Base):
    __tablename__ = "email_contacts"
    id = Column(Integer, primary_key=True)
    client_id = _cid()
    email = Column(String(255), nullable=False)
    name = Column(String(120))
    group_name = Column(String(80))
    consent = Column(Boolean, default=False)
    consent_at = Column(DateTime)
    unsubscribed = Column(Boolean, default=False)


class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True)
    client_id = _cid()
    name = Column(String(150), nullable=False)
    email = Column(String(255))
    phone = Column(String(50))
    category = Column(String(80))
    status = Column(String(30), default="active")
    notes = Column(Text)
    created_at = Column(DateTime, default=utcnow)


class MediaFile(Base):
    __tablename__ = "media_files"
    id = Column(Integer, primary_key=True)
    client_id = _cid()
    filename = Column(String(255), nullable=False)
    path = Column(String(500), nullable=False)
    folder = Column(String(120), default="General")
    description = Column(Text)
    size_bytes = Column(Integer, default=0)
    mime = Column(String(60))
    data = Column(LargeBinary)                 # stored in the database so it survives redeploys
    created_at = Column(DateTime, default=utcnow)


class ActivityLog(Base):
    __tablename__ = "activity_logs"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=True)
    user_name = Column(String(120))
    tenant_id = Column(Integer, index=True)
    action = Column(String(120), nullable=False)
    detail = Column(Text)
    created_at = Column(DateTime, default=utcnow, index=True)


class ClientSetting(Base):
    __tablename__ = "client_settings"
    id = Column(Integer, primary_key=True)
    client_id = _cid()
    key = Column(String(80), nullable=False)
    value = Column(Text)


# ===================== SaaS: plans, payments, subscriptions =====================
class SubscriptionPlan(Base):
    __tablename__ = "subscription_plans"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    price = Column(Float, nullable=False, default=0)
    duration_days = Column(Integer, nullable=False, default=30)
    features = Column(Text)
    max_clients = Column(Integer, default=5)
    max_social_accounts = Column(Integer, default=10)
    max_team_users = Column(Integer, default=3)
    is_active = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, default=utcnow)


class Payment(Base):
    __tablename__ = "payments"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id = Column(Integer, ForeignKey("subscription_plans.id", ondelete="SET NULL"))
    plan_name = Column(String(100))
    amount = Column(Float, nullable=False)
    method = Column(String(40))
    reference = Column(String(120), nullable=False, index=True)
    status = Column(String(20), default="pending", nullable=False, index=True)   # pending / approved / rejected
    owner_note = Column(Text)
    rejection_reason = Column(Text)
    reviewed_by = Column(Integer)
    reviewed_at = Column(DateTime)
    created_at = Column(DateTime, default=utcnow)


class PaymentAttachment(Base):
    """Payment proof is stored INSIDE the database (not in a public folder) so it is private and survives redeploys."""
    __tablename__ = "payment_attachments"
    id = Column(Integer, primary_key=True)
    payment_id = Column(Integer, ForeignKey("payments.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = Column(String(255))
    mime = Column(String(60))
    size_bytes = Column(Integer)
    data = Column(LargeBinary)


class Subscription(Base):
    __tablename__ = "subscriptions"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id = Column(Integer, ForeignKey("subscription_plans.id", ondelete="SET NULL"))
    plan_name = Column(String(100))
    status = Column(String(20), default="active")        # active / expired
    start_date = Column(DateTime, nullable=False)
    end_date = Column(DateTime, nullable=False)
    payment_id = Column(Integer)
    reminded_at = Column(DateTime)
    created_at = Column(DateTime, default=utcnow)


class EmailVerificationToken(Base):
    """Only a SHA-256 hash of the token is stored; the real token exists only in the email link."""
    __tablename__ = "email_verification_tokens"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = Column(String(64), unique=True, nullable=False)
    purpose = Column(String(20), default="verify")       # verify / reset
    code_hash = Column(String(64))                       # 6-digit email code (hashed), verify only
    code_expires_at = Column(DateTime)
    attempts = Column(Integer, default=0)
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime)
    created_at = Column(DateTime, default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind = Column(String(40))
    title = Column(String(255))
    body = Column(Text)
    is_read = Column(Boolean, default=False)
    email_sent = Column(Boolean, default=False)
    email_error = Column(Text)
    created_at = Column(DateTime, default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    actor_id = Column(Integer)
    actor_email = Column(String(255))
    action = Column(String(120), nullable=False)
    target_type = Column(String(40))
    target_id = Column(Integer)
    detail = Column(Text)
    created_at = Column(DateTime, default=utcnow, index=True)


class SupportTicket(Base):
    __tablename__ = "support_tickets"
    id = Column(Integer, primary_key=True)
    code = Column(String(30), unique=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String(60))
    subject = Column(String(200), nullable=False)
    status = Column(String(20), default="Open", nullable=False, index=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow)


class TicketMessage(Base):
    __tablename__ = "ticket_messages"
    id = Column(Integer, primary_key=True)
    ticket_id = Column(Integer, ForeignKey("support_tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id = Column(Integer)
    is_staff = Column(Boolean, default=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow)


class OAuthState(Base):
    """Remembers who started a social login (the browser session is lost during the redirect)."""
    __tablename__ = "oauth_states"
    id = Column(Integer, primary_key=True)
    state_hash = Column(String(64), unique=True, nullable=False)
    user_id = Column(Integer, nullable=False)
    tenant_id = Column(Integer)
    client_id = Column(Integer, nullable=False)
    platform = Column(String(20), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime)
