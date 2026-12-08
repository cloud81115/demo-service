from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Order, OrderStatus, utc_now


def test_create_order_computes_total(client: TestClient, customer: dict) -> None:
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
    body = response.json()
    assert body["status"] == "paid"
    assert body["total_cents"] == 4999 * 2 + 1999
    assert body["refund_cents"] is None
    assert len(body["items"]) == 2


def test_create_order_unknown_customer(client: TestClient) -> None:
    response = client.post(
        "/orders",
        json={
            "customer_id": 999,
            "items": [{"product_name": "Mouse", "unit_price_cents": 1999, "quantity": 1}],
        },
    )

    assert response.status_code == 404


def test_create_order_requires_items(client: TestClient, customer: dict) -> None:
    response = client.post("/orders", json={"customer_id": customer["id"], "items": []})

    assert response.status_code == 422


def test_create_order_rejects_zero_quantity(client: TestClient, customer: dict) -> None:
    response = client.post(
        "/orders",
        json={
            "customer_id": customer["id"],
            "items": [{"product_name": "Mouse", "unit_price_cents": 1999, "quantity": 0}],
        },
    )

    assert response.status_code == 422


def test_get_order(client: TestClient, order: dict) -> None:
    response = client.get(f"/orders/{order['id']}")

    assert response.status_code == 200
    assert response.json() == order


def test_get_order_not_found(client: TestClient) -> None:
    response = client.get("/orders/999")

    assert response.status_code == 404


def test_cancel_within_window_gives_full_refund(client: TestClient, order: dict) -> None:
    response = client.post(f"/orders/{order['id']}/cancel")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "cancelled"
    assert body["refund_cents"] == order["total_cents"]
    assert body["cancelled_at"] is not None


def test_cancel_after_window_charges_fee(
    client: TestClient, db_session: Session, order: dict
) -> None:
    db_order = db_session.get(Order, order["id"])
    db_order.created_at = utc_now() - timedelta(hours=25)
    db_session.commit()

    response = client.post(f"/orders/{order['id']}/cancel")

    assert response.status_code == 200
    # total 11997 cents; 10% fee = 1199.7 -> rounds to 1200; refund = 10797
    assert response.json()["refund_cents"] == 10797


def test_cancel_twice_is_rejected(client: TestClient, order: dict) -> None:
    client.post(f"/orders/{order['id']}/cancel")

    response = client.post(f"/orders/{order['id']}/cancel")

    assert response.status_code == 409


def test_cancel_shipped_order_is_rejected(
    client: TestClient, db_session: Session, order: dict
) -> None:
    db_order = db_session.get(Order, order["id"])
    db_order.status = OrderStatus.SHIPPED
    db_session.commit()

    response = client.post(f"/orders/{order['id']}/cancel")

    assert response.status_code == 409
    assert db_session.get(Order, order["id"]).refund_cents is None


def test_cancel_order_not_found(client: TestClient) -> None:
    response = client.post("/orders/999/cancel")

    assert response.status_code == 404


def test_discount_order(client: TestClient, customer: dict) -> None:
    order = client.post(
        "/orders",
        json={
            "customer_id": customer["id"],
            "items": [{"product_name": "Monitor", "unit_price_cents": 10000, "quantity": 1}],
        },
    ).json()

    response = client.post(f"/orders/{order['id']}/discount", json={"percent": 10})

    assert response.status_code == 200
    assert response.json()["total_cents"] == 9000


def test_discount_cancelled_order_is_rejected(client: TestClient, order: dict) -> None:
    client.post(f"/orders/{order['id']}/cancel")

    response = client.post(f"/orders/{order['id']}/discount", json={"percent": 10})

    assert response.status_code == 409


def test_discount_percent_out_of_range(client: TestClient, order: dict) -> None:
    response = client.post(f"/orders/{order['id']}/discount", json={"percent": 150})

    assert response.status_code == 422
