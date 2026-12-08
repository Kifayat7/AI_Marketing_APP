from contextlib import contextmanager
from sqlalchemy import create_engine, event, select, inspect, text
from sqlalchemy.orm import sessionmaker
import config
from models import Base, Role, SubscriptionPlan

_sqlite = not config.DATABASE_URL
if _sqlite:
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{config.DB_PATH}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_conn, _record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()
else:
    engine = create_engine(config.DATABASE_URL, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


@contextmanager
def session_scope():
    """Open a session; commit on success, roll back on error, always close."""
    s = SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def _add_missing_columns():
    """Tiny built-in migration: adds new columns to tables that already exist (keeps old data)."""
    insp = inspect(engine)
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            have = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name not in have:
                    ctype = col.type.compile(engine.dialect)
                    conn.execute(text(f'ALTER TABLE {table.name} ADD COLUMN {col.name} {ctype}'))


def _fixups():
    """Make rows created by older versions valid. Safe to run on every start."""
    with engine.begin() as c:
        c.execute(text("UPDATE users SET status='active' WHERE status IS NULL"))
        c.execute(text("UPDATE users SET email_verified=:t WHERE email_verified IS NULL"), {"t": True})
        c.execute(text("UPDATE users SET failed_logins=0 WHERE failed_logins IS NULL"))
        c.execute(text("UPDATE users SET tenant_id=id WHERE tenant_id IS NULL AND role='Agency Admin'"))
        # Only the configured owner email may be Super Admin
        c.execute(text("UPDATE users SET role='Agency Admin', tenant_id=id WHERE role='Super Admin' "
                       "AND lower(email)<>:o"), {"o": config.OWNER_EMAIL})
        c.execute(text("UPDATE users SET role='Super Admin', tenant_id=NULL, status='active' "
                       "WHERE lower(email)=:o AND email_verified=:t"), {"o": config.OWNER_EMAIL, "t": True})


DEFAULT_PLANS = [
    ("Monthly Plan", 2000, 30, "Client management\nAI content generation\nScheduling & analytics", 5, 10, 3, 1),
    ("Quarterly Plan", 5000, 90, "Everything in Monthly\nSave 17%", 10, 20, 5, 2),
    ("Yearly Plan", 18000, 365, "Everything in Quarterly\nBest value", 25, 50, 10, 3),
]


def init_db():
    """Create tables, upgrade old databases, seed roles and example plans (the owner can edit the plans)."""
    Base.metadata.create_all(engine)
    _add_missing_columns()
    _fixups()
    with session_scope() as s:
        have = {r.name for r in s.scalars(select(Role))}
        for name in config.ROLES:
            if name not in have:
                s.add(Role(name=name))
        if s.scalar(select(SubscriptionPlan.id).limit(1)) is None:
            for n, price, days, feats, mc, ms, mt, so in DEFAULT_PLANS:
                s.add(SubscriptionPlan(name=n, price=price, duration_days=days, features=feats, max_clients=mc,
                                       max_social_accounts=ms, max_team_users=mt, sort_order=so))
