import logging
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Column, Integer, String, create_engine, func, text
from sqlalchemy.orm import Session, declarative_base, sessionmaker
from sqlalchemy.pool import StaticPool

import auth
from config import build_database_url

logger = logging.getLogger("classicapp")
DATABASE_URL = build_database_url()

app = FastAPI(
    title="Classic Models API",
    description="Classic Models customer data from MySQL",
    version="1.0.0",
)

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
else:
    engine = create_engine(DATABASE_URL, pool_recycle=3600, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Customer(Base):
    __tablename__ = "customers"
    id = Column("customerNumber", Integer, primary_key=True, index=True)
    customername = Column("customerName", String(50), nullable=False)
    contactFirstName = Column("contactFirstName", String(50), nullable=False)
    contactLastName = Column("contactLastName", String(50), nullable=False)
    city = Column("city", String(50), nullable=False)
    state = Column("state", String(50), nullable=True)
    country = Column("country", String(50), nullable=False)


class CustomerOut(BaseModel):
    id: int
    customername: str
    contactFirstName: str
    contactLastName: str
    city: str
    state: Optional[str] = None
    country: str

    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    username: str
    password: str


class CustomerUpdate(BaseModel):
    customername: Optional[str] = Field(default=None, max_length=50)
    contactFirstName: Optional[str] = Field(default=None, max_length=50)
    contactLastName: Optional[str] = Field(default=None, max_length=50)
    city: Optional[str] = Field(default=None, max_length=50)
    state: Optional[str] = Field(default=None, max_length=50)
    country: Optional[str] = Field(default=None, max_length=50)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


api = APIRouter(prefix="/api")
protected = APIRouter(dependencies=[Depends(auth.require_auth)])


@api.post("/login")
def login(creds: LoginRequest):
    if not auth.check_credentials(creds.username, creds.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    return {"token": auth.create_token(creds.username)}


@api.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Health check: database unreachable")
        raise HTTPException(status_code=500, detail="Database connection error")
    try:
        count = db.query(func.count(Customer.id)).scalar()
    except Exception:
        count = 0  # connected, but the data has not been loaded yet
    return {"status": "ok", "database": "connected", "customer_count": count}


@protected.get("/customers", response_model=List[CustomerOut])
def list_customers(db: Session = Depends(get_db)):
    return db.query(Customer).order_by(Customer.id).all()


@protected.get("/customers/{customer_id}", response_model=CustomerOut)
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


@protected.put("/customers/{customer_id}", response_model=CustomerOut)
def update_customer(customer_id: int, payload: CustomerUpdate, db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(customer, field, value)
    db.commit()
    db.refresh(customer)
    return customer


api.include_router(protected)
app.include_router(api)

# Static UI last, so /api routes always win.
app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
