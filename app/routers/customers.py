from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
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


@router.post("/{customer_id}/merge-into/{target_id}", response_model=CustomerOut)
def merge_customer(
    customer_id: int, target_id: int, db: Session = Depends(get_db)
) -> Customer:
    """Move every order of a duplicate customer to `target_id`, then delete the duplicate."""
    if customer_id == target_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "cannot merge a customer into itself")
    source = db.get(Customer, customer_id)
    target = db.get(Customer, target_id)
    if source is None or target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "customer not found")
    db.execute(
        update(Order).where(Order.customer_id == source.id).values(customer_id=target.id)
    )
    db.commit()
    db.delete(source)
    db.commit()
    return target
