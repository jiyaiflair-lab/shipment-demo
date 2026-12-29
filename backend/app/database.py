from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import settings

is_sqlite = settings.database_url.startswith("sqlite")
connect_args = {"check_same_thread": False} if is_sqlite else {}

engine = create_engine(settings.database_url, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def ensure_pgvector_extension() -> None:
    """Enable pgvector extension when connected to PostgreSQL."""
    if is_sqlite:
        return
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))


def ensure_shipment_inventory_columns() -> None:
    """Non-destructively add Shipment->Inventory link columns on existing DBs."""
    statements = (
        [
            "ALTER TABLE shipments ADD COLUMN IF NOT EXISTS sku VARCHAR(30)",
            "ALTER TABLE shipments ADD COLUMN IF NOT EXISTS quantity INTEGER",
            "ALTER TABLE shipments ADD COLUMN IF NOT EXISTS inventory_applied BOOLEAN NOT NULL DEFAULT FALSE",
            "CREATE INDEX IF NOT EXISTS ix_shipments_sku ON shipments (sku)",
        ]
        if not is_sqlite
        else [
            "ALTER TABLE shipments ADD COLUMN sku VARCHAR(30)",
            "ALTER TABLE shipments ADD COLUMN quantity INTEGER",
            "ALTER TABLE shipments ADD COLUMN inventory_applied BOOLEAN NOT NULL DEFAULT 0",
        ]
    )
    for stmt in statements:
        try:
            with engine.begin() as conn:
                conn.execute(text(stmt))
        except Exception:
            # Column/index already exists on SQLite
            pass


def get_db():
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
