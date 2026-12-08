from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Customer, Order, OrderItem
from app.schemas import CustomerCreate, CustomerOut, CustomerStatsOut, OrderOut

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


@router.get("/{customer_id}/stats", response_model=CustomerStatsOut)
def customer_stats(customer_id: int, db: Session = Depends(get_db)) -> CustomerStatsOut:
    if db.get(Customer, customer_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "customer not found")
    stmt = (
        select(func.count(Order.id), func.coalesce(func.sum(OrderItem.quantity), 0))
        .join(OrderItem, OrderItem.order_id == Order.id)
        .where(Order.customer_id == customer_id)
    )
    order_count, items_bought = db.execute(stmt).one()
    return CustomerStatsOut(order_count=order_count, items_bought=items_bought)
