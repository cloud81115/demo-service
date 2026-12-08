from fastapi.testclient import TestClient


def test_create_customer(client: TestClient) -> None:
    response = client.post("/customers", json={"name": "Bob", "email": "bob@example.com"})

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Bob"
    assert body["email"] == "bob@example.com"
    assert isinstance(body["id"], int)


def test_create_customer_rejects_duplicate_email(client: TestClient, customer: dict) -> None:
    response = client.post("/customers", json={"name": "Other", "email": customer["email"]})

    assert response.status_code == 409


def test_create_customer_rejects_invalid_email(client: TestClient) -> None:
    response = client.post("/customers", json={"name": "Bob", "email": "not-an-email"})

    assert response.status_code == 422


def test_list_customer_orders_newest_first(
    client: TestClient, customer: dict, order: dict
) -> None:
    second = client.post(
        "/orders",
        json={
            "customer_id": customer["id"],
            "items": [{"product_name": "Cable", "unit_price_cents": 500, "quantity": 3}],
        },
    ).json()

    response = client.get(f"/customers/{customer['id']}/orders")

    assert response.status_code == 200
    body = response.json()
    assert [o["id"] for o in body] == [second["id"], order["id"]]
    assert body[1]["items"][0]["product_name"] == "Keyboard"


def test_list_customer_orders_only_returns_that_customers_orders(
    client: TestClient, customer: dict, order: dict
) -> None:
    other = client.post("/customers", json={"name": "Carol", "email": "carol@example.com"})

    response = client.get(f"/customers/{other.json()['id']}/orders")

    assert response.status_code == 200
    assert response.json() == []


def test_list_customer_orders_unknown_customer(client: TestClient) -> None:
    response = client.get("/customers/999/orders")

    assert response.status_code == 404


def test_merge_customer_moves_orders(client: TestClient, customer: dict, order: dict) -> None:
    target = client.post("/customers", json={"name": "Alice B", "email": "ab@example.com"})

    response = client.post(f"/customers/{customer['id']}/merge-into/{target.json()['id']}")

    assert response.status_code == 200
    orders = client.get(f"/customers/{target.json()['id']}/orders").json()
    assert [o["id"] for o in orders] == [order["id"]]
    assert client.get(f"/customers/{customer['id']}/orders").status_code == 404


def test_merge_customer_into_itself(client: TestClient, customer: dict) -> None:
    response = client.post(f"/customers/{customer['id']}/merge-into/{customer['id']}")

    assert response.status_code == 400
