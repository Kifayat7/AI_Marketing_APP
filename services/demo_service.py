"""Demo data. Everything hangs off clients flagged is_demo=True, so one delete removes it all."""
import random
from datetime import timedelta
from sqlalchemy import select
from database import session_scope
from models import (Client, SocialAccount, Campaign, Post, Analytics, EmailCampaign, EmailContact, Customer)
from utils.permissions import require
from utils.helpers import utcnow
from services import activity_service
from services.subscription_service import require_active

DEMO_CLIENTS = [
    ("Karachi Bites (DEMO)", "Restaurant / Food", "Ayesha Khan", "#e11d48", "Food lovers aged 18-40 in Karachi"),
    ("Glow Beauty Studio (DEMO)", "Health & Beauty", "Sara Ahmed", "#a855f7", "Women 20-45 interested in skincare"),
    ("TechNest Solutions (DEMO)", "Technology", "Usman Ali", "#2563eb", "Small business owners needing IT services"),
]
CAMPAIGN_NAMES = ["Ramadan Special", "Summer Launch", "Brand Refresh", "Lead Magnet"]


def _mine(user):
    tid = user.get("tenant_id")
    return Client.tenant_id.is_(None) if tid is None else Client.tenant_id == tid


def has_demo(user):
    with session_scope() as s:
        return s.scalar(select(Client.id).where(Client.is_demo.is_(True), _mine(user)).limit(1)) is not None


def seed_demo(user):
    require(user, "demo.manage")
    require_active(user)
    if has_demo(user):
        return False, "Demo data already loaded."
    rnd = random.Random(42)
    now = utcnow()
    with session_scope() as s:
        for name, cat, contact, color, aud in DEMO_CLIENTS:
            c = Client(business_name=name, contact_person=contact, email=f"{contact.split()[0].lower()}@example.com",
                       phone="+92 300 1234567", category=cat, website="https://example.com",
                       description=f"Demo business: {name}", brand_primary=color, target_audience=aud,
                       objectives="Grow followers and generate leads", is_demo=True,
                       tenant_id=user.get("tenant_id"))
            s.add(c); s.flush()
            accounts = []
            for plat in ("Facebook", "Instagram", "LinkedIn"):
                a = SocialAccount(client_id=c.id, platform=plat, account_name=f"{name.split(' (')[0]} {plat}",
                                  status="demo", is_demo=True, connected_at=now)
                s.add(a); accounts.append(a)
            camps = []
            for i, cn in enumerate(rnd.sample(CAMPAIGN_NAMES, 2)):
                cp = Campaign(client_id=c.id, name=cn, type="Product promotion", objective="Increase sales",
                              start_date=(now - timedelta(days=30)).date(), end_date=(now + timedelta(days=30)).date(),
                              platforms="Facebook, Instagram", budget=rnd.choice([20000, 50000]),
                              status="active" if i == 0 else "completed")
                s.add(cp); camps.append(cp)
            s.flush()
            for n in range(14):
                plat = rnd.choice(["Facebook", "Instagram", "LinkedIn"])
                status = rnd.choices(["published", "scheduled", "draft", "failed"], [8, 3, 2, 1])[0]
                when = now - timedelta(days=rnd.randint(1, 150)) if status in ("published", "failed") \
                    else now + timedelta(days=rnd.randint(1, 20), hours=rnd.randint(0, 12))
                cp = rnd.choice(camps)
                p = Post(client_id=c.id, campaign_id=cp.id, platform=plat, headline=f"Demo post {n + 1}",
                         caption=f"Demo caption for {name.split(' (')[0]} #{n + 1}", hashtags="#demo #marketing",
                         status=status, scheduled_at=when, is_demo=True,
                         published_at=when if status == "published" else None,
                         error_message="Demo: token expired" if status == "failed" else None)
                s.add(p); s.flush()
                if status == "published":
                    s.add(Analytics(client_id=c.id, post_id=p.id, campaign_id=cp.id, platform=plat, date=when.date(),
                                    likes=rnd.randint(20, 400), comments=rnd.randint(2, 60), shares=rnd.randint(1, 40),
                                    reach=rnd.randint(800, 9000), impressions=rnd.randint(1000, 12000),
                                    clicks=rnd.randint(10, 300), followers=rnd.randint(1000, 8000), source="demo"))
            for k in range(2):
                sent = rnd.randint(150, 500)
                s.add(EmailCampaign(client_id=c.id, name=f"Newsletter {k + 1}", subject="Demo newsletter",
                                    body="Demo body", status="sent", sent_count=sent,
                                    open_count=int(sent * rnd.uniform(.2, .5)), click_count=int(sent * rnd.uniform(.03, .15)),
                                    sent_at=now - timedelta(days=rnd.randint(3, 60))))
            for k in range(3):
                s.add(EmailContact(client_id=c.id, email=f"demo{k}@example.com", name=f"Demo Contact {k}",
                                   group_name="Newsletter", consent=True, consent_at=now))
                s.add(Customer(client_id=c.id, name=f"Demo Customer {k}", email=f"cust{k}@example.com",
                               category="Regular", status="active"))
    activity_service.log(user, "Loaded demo data")
    return True, "Demo data loaded (3 demo clients with posts, analytics, campaigns and emails)."


def clear_demo(user):
    require(user, "demo.manage")
    with session_scope() as s:
        for c in s.scalars(select(Client).where(Client.is_demo.is_(True), _mine(user))).all():
            s.delete(c)
    activity_service.log(user, "Cleared demo data")
    return True, "Demo data removed."
