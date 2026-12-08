# demo-service

A small FastAPI + SQLAlchemy 2.0 + SQLite order service. It is the target repository
for review-bot's test pull requests.

## Run

```bash
uv sync
uv run alembic upgrade head        # creates ./demo.db (override with DATABASE_URL)
uv run uvicorn app.main:app --reload
uv run pytest
```

## Configuration

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./demo.db` | SQLAlchemy database URL |

## Project layout

| Path | Contents |
|---|---|
| `app/models.py` | SQLAlchemy models: `Customer`, `Order`, `OrderItem` |
| `app/schemas.py` | Pydantic request and response models |
| `app/services.py` | Business rules (order totals, refunds), free of HTTP concerns |
| `app/routers/` | FastAPI routers, one per resource |
| `migrations/` | Alembic migrations |
| `tests/` | pytest suite; uses an in-memory SQLite database per test |

## API

| Method | Path | Description |
|---|---|---|
| POST | `/customers` | Create a customer |
| POST | `/orders` | Create an order with items (status `paid`) |
| GET | `/orders/{id}` | Get an order with its items |
| GET | `/customers/{id}/orders` | List a customer's orders, newest first |
| POST | `/orders/{id}/cancel` | Cancel a paid order and compute the refund |

## Testing

Each test gets a fresh in-memory SQLite database (see `tests/conftest.py`), so tests are
independent and need no setup. `tests/test_migrations.py` checks that the Alembic
migrations produce exactly the schema the models describe.

## Refund policy

Money is stored as integer cents. Only `paid` orders can be cancelled. Within 24 hours of
creation the refund is the full total; after that a 10% fee is charged, rounded half-up
to the nearest cent.
