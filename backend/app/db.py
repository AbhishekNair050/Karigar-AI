import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from sqlalchemy import (
    JSON,
    Column,
    ForeignKey,
    Integer,
    String,
    create_engine,
    event,
    select,
    text,
)
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
IST = ZoneInfo("Asia/Kolkata")
Base = declarative_base()


def now():
    return datetime.now(IST).isoformat(timespec="seconds")


def day(offset=0):
    return (datetime.now(IST).date() + timedelta(days=offset)).isoformat()


class Settings(Base):
    __tablename__ = "settings"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, default="Apex Motor Works")


class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)


class Job(Base):
    __tablename__ = "jobs"
    id = Column(Integer, primary_key=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    customer = relationship(Customer)
    vehicle = Column(String, nullable=False)
    registration = Column(String)
    repair = Column(String, nullable=False)
    parts = Column(Integer, nullable=False)
    labour = Column(Integer, nullable=False)
    delivery = Column(String, nullable=False)
    status = Column(String, default="Pending", nullable=False)
    created = Column(String, default=now)
    modified = Column(String, default=now)
    demo = Column(Integer, default=0)
    payments = relationship("Payment", cascade="all, delete-orphan")


class Payment(Base):
    __tablename__ = "payments"
    id = Column(Integer, primary_key=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False)
    amount = Column(Integer, nullable=False)
    method = Column(String, nullable=False)
    at = Column(String, default=now)


class Item(Base):
    __tablename__ = "inventory"
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, nullable=False)
    quantity = Column(Integer, nullable=False)
    minimum = Column(Integer, nullable=False)


class Movement(Base):
    __tablename__ = "movements"
    id = Column(Integer, primary_key=True)
    item_id = Column(Integer, ForeignKey("inventory.id"))
    delta = Column(Integer, nullable=False)
    at = Column(String, default=now)


class Activity(Base):
    __tablename__ = "activity"
    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    detail = Column(String, nullable=False)
    kind = Column(String, nullable=False)
    at = Column(String, default=now)
    reverse = Column(JSON)
    undone = Column(Integer, default=0)


class Conversation(Base):
    __tablename__ = "conversations"
    id = Column(String, primary_key=True)
    pending = Column(JSON)
    reference = Column(Integer)
    history = Column(JSON, default=list)
    intent = Column(String)
    last_request = Column(String)
    last_response = Column(JSON)


def connect(url=None):
    url = url or os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")
    if os.getenv("VERCEL") and not (url or "").startswith(
        ("postgres://", "postgresql://", "postgresql+psycopg://")
    ):
        raise RuntimeError(
            "Connect a Postgres database and set DATABASE_URL in Vercel."
        )
    if not url:
        (ROOT / "data").mkdir(exist_ok=True)
        url = "sqlite:///" + (ROOT / "data/workshop.db").as_posix()
    parsed = make_url(url)
    if parsed.get_backend_name() in ("postgres", "postgresql"):
        engine = create_engine(
            parsed.set(drivername="postgresql+psycopg"),
            poolclass=NullPool,
            connect_args={"prepare_threshold": None, "connect_timeout": 10},
        )
    else:
        engine = create_engine(
            parsed, connect_args={"check_same_thread": False, "timeout": 20}
        )

        @event.listens_for(engine, "connect")
        def pragmas(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")

    return sessionmaker(engine, expire_on_commit=False)


def lock_workshop(db):
    if db.get_bind().dialect.name == "postgresql":
        # This single-workshop ledger serializes confirmations across function instances.
        db.execute(text("SELECT pg_advisory_xact_lock(1418167873)"))
    else:
        db.execute(text("BEGIN IMMEDIATE"))


def log(db, title, detail, kind, reverse=None, at=None):
    db.add(
        Activity(title=title, detail=detail, kind=kind, reverse=reverse, at=at or now())
    )


def seed(db):
    if db.get(Settings, 1):
        return
    db.add(Settings(id=1, name="My Workshop"))
    for name, minimum in [
        ("Brake pad", 5),
        ("Engine oil", 4),
        ("Air filter", 3),
        ("Spark plug", 5),
        ("Clutch plate", 2),
        ("Chain kit", 2),
        ("Brake cable", 4),
        ("Oil filter", 3),
        ("Headlamp bulb", 2),
    ]:
        db.add(Item(name=name, quantity=0, minimum=minimum))


def job_data(j):
    paid = sum(p.amount for p in j.payments)
    return {
        "id": j.id,
        "code": f"JOB-{j.id:04}",
        "customer": j.customer.name,
        "vehicle": j.vehicle,
        "registration": j.registration,
        "repair": j.repair,
        "parts": j.parts,
        "labour": j.labour,
        "total": j.parts + j.labour,
        "paid": paid,
        "balance": j.parts + j.labour - paid,
        "delivery": j.delivery,
        "status": j.status,
        "created": j.created,
        "modified": j.modified,
        "demo": bool(j.demo),
    }


def snapshot(db):
    jobs = [job_data(j) for j in db.scalars(select(Job).order_by(Job.id.desc()))]
    by_id = {j["id"]: j for j in jobs}
    payments = [
        {
            "id": p.id,
            "job_id": p.job_id,
            "customer": by_id[p.job_id]["customer"],
            "vehicle": by_id[p.job_id]["vehicle"],
            "amount": p.amount,
            "method": p.method,
            "at": p.at,
            "demo": by_id[p.job_id]["demo"],
        }
        for p in db.scalars(
            select(Payment).order_by(Payment.at.desc(), Payment.id.desc())
        )
    ]
    items = [
        {"id": i.id, "name": i.name, "quantity": i.quantity, "minimum": i.minimum}
        for i in db.scalars(select(Item))
    ]
    names = {i["id"]: i["name"] for i in items}
    activity = [
        {
            "id": a.id,
            "title": a.title,
            "detail": a.detail,
            "kind": a.kind,
            "at": a.at,
            "undone": bool(a.undone),
        }
        for a in db.scalars(
            select(Activity).order_by(Activity.at.desc(), Activity.id.desc())
        )
    ]
    movements = [
        {"id": m.id, "item": names[m.item_id], "delta": m.delta, "at": m.at}
        for m in db.scalars(select(Movement).order_by(Movement.id.desc()))
    ]
    return {
        "workshop": db.get(Settings, 1).name,
        "today": day(),
        "jobs": jobs,
        "payments": payments,
        "items": items,
        "activity": activity,
        "movements": movements,
        "metrics": {
            "todayJobs": sum(j["created"][:10] == day() for j in jobs),
            "awaiting": sum(j["status"] == "Ready" for j in jobs),
            "collections": sum(p["amount"] for p in payments if p["at"][:10] == day()),
            "outstanding": sum(
                j["balance"] for j in jobs if j["status"] != "Cancelled"
            ),
            "lowStock": sum(i["quantity"] <= i["minimum"] for i in items),
        },
    }
