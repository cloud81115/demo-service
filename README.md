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

## API

| Method | Path | Description |
|---|---|---|
| POST | `/customers` | Create a customer |
| GET | `/customers/{id}` | Get a customer |
| POST | `/orders` | Create an order with items (status `paid`) |
| GET | `/orders/{id}` | Get an order with its items |
| GET | `/customers/{id}/orders` | List a customer's orders, newest first |
| POST | `/orders/{id}/cancel` | Cancel a paid order and compute the refund |

## Refund policy

Money is stored as integer cents. Only `paid` orders can be cancelled. Within 24 hours of
creation the refund is the full total; after that a 10% fee is charged, rounded half-up
to the nearest cent.
