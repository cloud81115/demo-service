from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db, make_engine
from app.main import app


@pytest.fixture
def db_session() -> Iterator[Session]:
    # One shared in-memory connection so the app and the test see the same data.
    engine = make_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, expire_on_commit=False)
    with TestingSession() as session:
        yield session
    engine.dispose()


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def customer(client: TestClient) -> dict:
    response = client.post("/customers", json={"name": "Alice", "email": "alice@example.com"})
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def order(client: TestClient, customer: dict) -> dict:
    response = client.post(
        "/orders",
        json={
            "customer_id": customer["id"],
            "items": [
                {"product_name": "Keyboard", "unit_price_cents": 4999, "quantity": 2},
                {"product_name": "Mouse", "unit_price_cents": 1999, "quantity": 1},
            ],
        },
    )
    assert response.status_code == 201
    return response.json()
