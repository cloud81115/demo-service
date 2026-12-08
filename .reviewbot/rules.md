# Backend review rules

Team rules for review-bot. Each rule is a level-2 heading with its id, followed by what
it means, a bad example and a good example. A finding that matches a rule sets
`rule_id` to the heading.

## N_PLUS_ONE

Do not run a query per row inside a loop. Load related rows up front (eager loading)
or compute the result in a single query. The number of queries must not grow with the
number of rows.

Bad:

```python
orders = db.scalars(select(Order).where(Order.customer_id == customer_id)).all()
for order in orders:
    items = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all()
```

Good:

```python
orders = db.scalars(
    select(Order)
    .where(Order.customer_id == customer_id)
    .options(selectinload(Order.items))
).all()
```

## MIGRATION_SAFETY

A migration that adds a NOT NULL column to an existing table must give it a server
default or backfill existing rows before applying the constraint. Otherwise the
migration fails on any table that already has rows. Destructive changes (dropping or
renaming columns still read by running code) need a multi-step rollout.

Bad:

```python
op.add_column("orders", sa.Column("currency", sa.String(3), nullable=False))
```

Good:

```python
op.add_column(
    "orders",
    sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
)
```

## JOIN_FANOUT

Do not aggregate (SUM, COUNT, AVG) a parent's columns after joining a one-to-many
child table. Each parent row is repeated once per child, so the parent's values are
counted multiple times. Aggregate each table separately, or aggregate the child in a
subquery first.

Bad:

```python
# total_cents is summed once per order item, not once per order
select(func.sum(Order.total_cents), func.sum(OrderItem.quantity)).join(OrderItem)
```

Good:

```python
item_totals = (
    select(OrderItem.order_id, func.sum(OrderItem.quantity).label("qty"))
    .group_by(OrderItem.order_id)
    .subquery()
)
select(func.sum(Order.total_cents), func.sum(item_totals.c.qty)).join(
    item_totals, item_totals.c.order_id == Order.id
)
```

## TX_BOUNDARY

Writes that must succeed or fail together belong in one transaction. Do not commit in
the middle of a multi-step write: a failure after the first commit leaves the data
half-updated.

Bad:

```python
order.status = OrderStatus.CANCELLED
db.commit()
db.add(Refund(order_id=order.id, amount_cents=refund))
db.commit()  # if this fails, the order is cancelled with no refund record
```

Good:

```python
order.status = OrderStatus.CANCELLED
db.add(Refund(order_id=order.id, amount_cents=refund))
db.commit()
```

## UNBOUNDED_QUERY

List endpoints must be paginated or limited. A query that returns every matching row
grows without bound and can exhaust memory or time out as data grows.

Bad:

```python
@router.get("/orders")
def list_orders(db: Session = Depends(get_db)) -> list[Order]:
    return list(db.scalars(select(Order)))
```

Good:

```python
@router.get("/orders")
def list_orders(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[Order]:
    return list(db.scalars(select(Order).order_by(Order.id).limit(limit).offset(offset)))
```

## MISSING_CALLER_UPDATE

When a function's signature or behaviour changes (new required parameter, renamed
parameter, different return type or units), every caller must be updated in the same
PR. Search for all call sites, not just the ones in the diff.

Bad:

```python
# services.py: signature changed to take a fee percentage
def compute_refund_cents(order: Order, now: datetime, fee_percent: int) -> int: ...

# routers/orders.py: caller not updated -> TypeError at runtime
refund = compute_refund_cents(order, now)
```

Good:

```python
def compute_refund_cents(order: Order, now: datetime, fee_percent: int) -> int: ...

refund = compute_refund_cents(order, now, fee_percent=CANCELLATION_FEE_PERCENT)
```
