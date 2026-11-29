from contextlib import contextmanager
from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker
from config import Config

connect_args = {"check_same_thread": False} if Config.DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    Config.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)

if Config.DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, expire_on_commit=False, bind=engine)
Base = declarative_base()



def _ensure_payment_columns(conn) -> None:
    existing_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(users)").fetchall()}
    if not existing_cols:
        return
    needed = {
        "is_payment_approved": "BOOLEAN NOT NULL DEFAULT 0",
        "payment_currency": "VARCHAR(10) DEFAULT 'PKR'",
        "payment_amount": "FLOAT DEFAULT 0.0",
        "payment_reference": "VARCHAR(160) DEFAULT ''",
        "payment_notes": "TEXT DEFAULT ''",
    }
    for col_name, col_ddl in needed.items():
        if col_name not in existing_cols:
            conn.exec_driver_sql(f"ALTER TABLE users ADD COLUMN {col_name} {col_ddl}")


def init_db() -> None:
    """Create all tables registered on Base.metadata."""
    import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        _ensure_payment_columns(conn)


@contextmanager
def get_db():
    """Provide a transactional SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()