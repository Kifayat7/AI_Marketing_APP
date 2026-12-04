from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from config import Config
from models import (
    ActivityLog,
    AnalyticsRecord,
    Campaign,
    Client,
    ClientSetting,
    Customer,
    EmailCampaign,
    EmailContact,
    Post,
    Role,
    ScheduledPost,
    SocialAccount,
    User,
)
from utils.security import hash_password


def log_activity(
    db: Session,
    action: str,
    details: str = "",
    user_id: int | None = None,
    client_id: int | None = None,
) -> None:
    """Append an audit/activity record to SQLite."""
    entry = ActivityLog(
        user_id=user_id,
        client_id=client_id,
        action=action,
        details=details,
        created_at=datetime.utcnow(),
    )
    db.add(entry)


def can_access_section(role_name: str | None, section_name: str) -> bool:
    """Return True if the given role is allowed to view the navigation section."""
    if not role_name:
        return False
    if role_name == "Super Admin":
        return True

    allowed_by_role = {
        "Agency Admin": {
            "Dashboard",
            "Client Management",
            "Social Media Accounts",
            "AI Content Generator",
            "Content Studio",
            "Media Library",
            "Content Calendar",
            "Social Media Publishing",
            "Campaign Management",
            "Email Marketing",
            "Customer Management",
            "Analytics & Reports",
            "Settings",
        },
        "Marketing Manager": {
            "Dashboard",
            "AI Content Generator",
            "Content Studio",
            "Media Library",
            "Content Calendar",
            "Social Media Publishing",
            "Campaign Management",
            "Email Marketing",
            "Customer Management",
            "Analytics & Reports",
        },
        "Content Creator": {
            "Dashboard",
            "AI Content Generator",
            "Content Studio",
            "Media Library",
            "Content Calendar",
        },
        "Client User": {
            "Dashboard",
            "Analytics & Reports",
        },
    }
    return section_name in allowed_by_role.get(role_name, {"Dashboard"})


def seed_demo_data(db: Session) -> None:
    """Idempotently seed roles, demo users, clients, campaigns, posts, emails, and analytics."""
    for role_name, desc in [
        ("Super Admin", "Full system and security access across all workspaces"),
        ("Agency Admin", "Manage clients, accounts, campaigns, team, and reporting"),
        ("Marketing Manager", "Manage campaigns, calendars, publishing, CRM, and analytics"),
        ("Content Creator", "Generate AI copy, create drafts, and manage media assets"),
        ("Client User", "Scoped read/review view for an assigned client workspace"),
    ]:
        if not db.query(Role).filter(Role.name == role_name).first():
            db.add(Role(name=role_name, description=desc))
    db.flush()

    roles = {r.name: r for r in db.query(Role).all()}

    if db.query(Client).count() == 0:
        c1 = Client(
            business_name="Northwind Roasters",
            contact_person="Claire Bennett",
            email="claire@northwindroasters.example",
            phone="+1-555-0142",
            category="Food & Beverage",
            website="https://northwindroasters.example",
            description="Specialty micro-lot coffee roastery and subscription cafe.",
            brand_colors="#7C2D12, #F59E0B",
            target_audience="Remote workers and specialty coffee enthusiasts aged 24-45",
            marketing_objectives="Grow recurring bean subscriptions and weekend tasting traffic",
            notes="Seasonal holiday single-origin launches in Nov-Dec.",
            is_active=True,
        )
        c2 = Client(
            business_name="PulseGrid Fitness",
            contact_person="Marcus Vance",
            email="marcus@pulsegridfit.example",
            phone="+1-555-0198",
            category="Health & Fitness",
            website="https://pulsegridfit.example",
            description="Boutique strength studios and on-demand mobility coaching.",
            brand_colors="#0284C7, #10B981",
            target_audience="Busy professionals seeking 35-minute strength & recovery sessions",
            marketing_objectives="Increase trial pass conversions and local Instagram reach",
            notes="Highlight new 6:30 AM express classes.",
            is_active=True,
        )
        db.add_all([c1, c2])
        db.flush()

        db.add_all([
            ClientSetting(client_id=c1.id, timezone=Config.DEFAULT_TIMEZONE, default_tone="Warm & Artisanal", demo_mode=True),
            ClientSetting(client_id=c2.id, timezone=Config.DEFAULT_TIMEZONE, default_tone="Energetic & Actionable", demo_mode=True),
        ])

        if db.query(User).count() == 0:
            demo_users = [
                User(
                    full_name="Alex Morgan",
                    email="kifayathussain0909@gmail.com",
                    password_hash=hash_password("Admin@123"),
                    role_id=roles["Super Admin"].id,
                    client_id=None,
                    is_active=True,
                    is_email_verified=True,
                    is_payment_approved=True,
                ),
                User(
                    full_name="Jordan Taylor",
                    email="creator@aimarketinghub.local",
                    password_hash=hash_password("Creator@123"),
                    role_id=roles["Agency Admin"].id,
                    client_id=c1.id,
                    is_active=True,
                    is_email_verified=True,
                    is_payment_approved=True,
                ),
                User(
                    full_name="Claire Bennett",
                    email="claire@northwindroasters.example",
                    password_hash=hash_password("Client@123"),
                    role_id=roles["Agency Admin"].id,
                    client_id=c1.id,
                    is_active=True,
                    is_email_verified=True,
                    is_payment_approved=True,
                ),
            ]
            db.add_all(demo_users)

        db.add_all([
            SocialAccount(client_id=c1.id, platform="Facebook", account_name="Northwind Roasters", external_id="demo_fb_101", is_demo=True, status="Connected"),
            SocialAccount(client_id=c1.id, platform="Instagram", account_name="@northwindroasters", external_id="demo_ig_102", is_demo=True, status="Connected"),
            SocialAccount(client_id=c1.id, platform="LinkedIn", account_name="Northwind Roasters B2B", external_id="demo_li_103", is_demo=True, status="Connected"),
            SocialAccount(client_id=c2.id, platform="Instagram", account_name="@pulsegridfit", external_id="demo_ig_201", is_demo=True, status="Connected"),
        ])

        camp1 = Campaign(
            client_id=c1.id,
            name="Winter Reserve Drop",
            campaign_type="Product Promotion",
            objective="Drive 150 new monthly coffee box subscribers",
            description="Limited single-origin espresso release with brewing guides.",
            platforms="Facebook, Instagram",
            budget=1800.0,
            status="Active",
            start_date=datetime.utcnow() - timedelta(days=10),
            end_date=datetime.utcnow() + timedelta(days=25),
        )
        camp2 = Campaign(
            client_id=c2.id,
            name="30-Day Morning Momentum",
            campaign_type="Lead Generation",
            objective="Book 200 introductory studio passes",
            description="Short-form reels and local lead offers for morning commuters.",
            platforms="Instagram, LinkedIn",
            budget=2400.0,
            status="Active",
            start_date=datetime.utcnow() - timedelta(days=7),
            end_date=datetime.utcnow() + timedelta(days=23),
        )
        db.add_all([camp1, camp2])
        db.flush()

        p1 = Post(
            client_id=c1.id,
            campaign_id=camp1.id,
            title="Pour-Over Morning Ritual",
            caption="Dial in your V60 bloom with notes of roasted hazelnut and dark cherry.",
            headline="Fresh Winter Reserve Has Landed",
            hashtags="#SpecialtyCoffee #HomeBarista #NorthwindRoasters",
            cta="Order your bag before Friday's roast batch.",
            platforms="Instagram, Facebook",
            status="Published",
            published_at=datetime.utcnow() - timedelta(days=2),
        )
        p2 = Post(
            client_id=c1.id,
            campaign_id=camp1.id,
            title="Office Espresso Subscription",
            caption="Keep your team energized with scheduled whole-bean deliveries.",
            headline="Upgrade Your Office Coffee Bar",
            hashtags="#WorkplacePerks #CoffeeSubscription",
            cta="Request a free tasting box.",
            platforms="LinkedIn",
            status="Scheduled",
        )
        p3 = Post(
            client_id=c2.id,
            campaign_id=camp2.id,
            title="5-Minute Desk Mobility Reset",
            caption="Undo hours of sitting with three simple thoracic and hip openers.",
            headline="Feel Better Before Noon",
            hashtags="#Mobility #StrengthTraining #PulseGrid",
            cta="Claim a 7-day studio pass.",
            platforms="Instagram",
            status="Draft",
        )
        db.add_all([p1, p2, p3])
        db.flush()

        db.add(
            ScheduledPost(
                post_id=p2.id,
                scheduled_for=datetime.utcnow() + timedelta(days=1, hours=3),
                timezone=Config.DEFAULT_TIMEZONE,
                status="Pending",
            )
        )

        db.add_all([
            EmailCampaign(
                client_id=c1.id,
                name="November Roaster Dispatch",
                subject="First pour of our Winter Reserve lot",
                body="Hi {{name}}, our new seasonal roast is live with tasting notes and recipe cards.",
                segment_name="Active Subscribers",
                status="Sent",
                sent_count=420,
                open_rate=38.5,
                click_rate=7.4,
                is_demo=True,
                sent_at=datetime.utcnow() - timedelta(days=4),
            ),
            EmailCampaign(
                client_id=c2.id,
                name="Founders Trial Invite",
                subject="Try PulseGrid this week for free",
                body="Hi {{name}}, reserve your introductory strength & mobility pass.",
                segment_name="Local Leads",
                status="Draft",
                sent_count=0,
                open_rate=0.0,
                click_rate=0.0,
                is_demo=True,
            ),
        ])

        db.add_all([
            EmailContact(client_id=c1.id, email="subscriber1@example.com", full_name="Hannah Reed", group_name="Active Subscribers", consent_given=True),
            EmailContact(client_id=c2.id, email="lead1@example.com", full_name="Devon Brooks", group_name="Local Leads", consent_given=True),
        ])

        db.add_all([
            Customer(client_id=c1.id, full_name="Hannah Reed", email="subscriber1@example.com", phone="+1-555-0111", category="VIP Subscriber", status="Active", notes="Prefers medium-light roast"),
            Customer(client_id=c2.id, full_name="Devon Brooks", email="lead1@example.com", phone="+1-555-0188", category="Lead", status="Qualified", notes="Interested in 6:30 AM classes"),
        ])

        months = [
            ("2026-07", "Facebook", c1.id, camp1.id, 180, 24, 15, 3400, 5200, 210, 45),
            ("2026-08", "Instagram", c1.id, camp1.id, 310, 41, 28, 5600, 8900, 390, 92),
            ("2026-09", "LinkedIn", c1.id, camp1.id, 145, 19, 22, 2900, 4300, 265, 38),
            ("2026-10", "Instagram", c2.id, camp2.id, 420, 56, 39, 7800, 11400, 510, 134),
            ("2026-11", "Facebook", c1.id, camp1.id, 265, 33, 21, 4800, 7100, 320, 64),
            ("2026-11", "Instagram", c2.id, camp2.id, 390, 48, 35, 7200, 10800, 460, 118),
        ]
        for m_lbl, plat, cid, camp_id, lk, cm, sh, rch, imp, clk, fg in months:
            db.add(
                AnalyticsRecord(
                    client_id=cid,
                    campaign_id=camp_id,
                    platform=plat,
                    month_label=m_lbl,
                    recorded_date=datetime.utcnow() - timedelta(days=15),
                    likes=lk,
                    comments=cm,
                    shares=sh,
                    reach=rch,
                    impressions=imp,
                    clicks=clk,
                    follower_growth=fg,
                    source_type="Demo Data",
                )
            )

        log_activity(db, "System initialized with demo workspace data", "Seeded Northwind Roasters and PulseGrid Fitness", client_id=c1.id)
