from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Customer, Order
from app.schemas import CustomerCreate, CustomerOut, OrderOut

router = APIRouter(prefix="/customers", tags=["customers"])


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db)) -> Customer:
    existing = db.scalar(select(Customer).where(Customer.email == payload.email))
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "email already registered")
    customer = Customer(name=payload.name, email=payload.email)
    db.add(customer)
    db.commit()
    return customer


@router.get("/{customer_id}/orders", response_model=list[OrderOut])
def list_customer_orders(customer_id: int, db: Session = Depends(get_db)) -> list[Order]:
    if db.get(Customer, customer_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "customer not found")
    stmt = (
        select(Order)
        .where(Order.customer_id == customer_id)
        .options(selectinload(Order.items))
        .order_by(Order.created_at.desc(), Order.id.desc())
    )
    return list(db.scalars(stmt))


@router.get("/search", response_model=list[CustomerOut])
def search_customers(
    q: str = Query(min_length=2, max_length=100), db: Session = Depends(get_db)
) -> list[Customer]:
    """Customers whose name or email contains `q`, for the support team's lookup box."""
    pattern = f"%{q}%"
    stmt = (
        select(Customer)
        .where(text("name LIKE :pattern OR email LIKE :pattern").bindparams(pattern=pattern))
        .order_by(Customer.id)
        .limit(50)
    )
    return list(db.scalars(stmt))
