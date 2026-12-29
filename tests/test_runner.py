import uuid
import pytest
from fastapi.testclient import TestClient
from web_server import app

client = TestClient(app)


def test_inventory_api():
    unique_user = f"shahab_{uuid.uuid4().hex[:6]}"
    password = "SecretPassword123!"

    # 1. Register User (ارسال با Query Param بر اساس تعریف تابع در FastAPI)
    reg_res = client.post(
        "/register",
        params={"username": unique_user, "password": password},
    )
    assert reg_res.status_code in [200, 201, 400], f"Register failed: {reg_res.text}"

    # 2. Login for Token (OAuth2 Password Request Form)
    token_res = client.post(
        "/token",
        data={
            "username": unique_user,
            "password": password,
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert token_res.status_code == 200, f"Token failed: {token_res.text}"

    token_data = token_res.json()
    access_token = token_data.get("access_token")
    assert access_token is not None, "Token was not generated"
    headers = {"Authorization": f"Bearer {access_token}"}

    # 3. Get Current User
    me_res = client.get("/users/me", headers=headers)
    assert me_res.status_code == 200, f"Users/me failed: {me_res.text}"

    # 4. ایجاد یا دریافت دسته‌بندی (Category) برای انتساب به محصول
    cat_id = 1
    cat_res = client.post(
        "/categories",
        headers=headers,
        json={"name": f"Books_{uuid.uuid4().hex[:4]}", "description": "Programming Books"},
    )
    if cat_res.status_code in [200, 201]:
        cat_id = cat_res.json().get("id", 1)

    # 5. Create Product با نام و SKU یکتا و تمام فیلدهای اسکیمای Pydantic
    suffix = uuid.uuid4().hex[:6]
    unique_sku = f"BK-PY-{suffix.upper()}"
    unique_name = f"Python Clean Architecture {suffix}"

    prod_payload = {
        "name": unique_name,
        "sku": unique_sku,
        "category_id": cat_id,
        "price": 450000.0,
        "selling_price": 550000.0,
        "unit": "volume",
        "min_stock": 5,
        "quantity": 20,
    }
    prod_res = client.post(
        "/products",
        headers=headers,
        json=prod_payload,
    )
    assert prod_res.status_code in [200, 201], f"Create product failed: {prod_res.text}"
    prod_data = prod_res.json()
    product_id = prod_data.get("id")
    assert product_id is not None, "Product ID missing"

    # 6. Get Products List
    list_res = client.get("/products", headers=headers)
    assert list_res.status_code == 200, f"Get products failed: {list_res.text}"
    assert isinstance(list_res.json(), list)

    # 7. Create Stock Movement (Transaction)
    trans_res = client.post(
        "/transactions",
        headers=headers,
        json={
            "product_id": product_id,
            "movement_type": "IN",
            "change_qty": 5,
            "quantity": 5,
            "notes": "Initial Restock",
        },
    )
    assert trans_res.status_code in [200, 201], f"Transaction failed: {trans_res.text}"

    # 8. Get Inventory Report
    rep_res = client.get("/inventory/report", headers=headers)
    assert rep_res.status_code == 200, f"Inventory report failed: {rep_res.text}"

    # 9. Export CSV Report
    csv_res = client.get("/reports/inventory/csv", headers=headers)
    assert csv_res.status_code == 200, f"Export CSV failed: {csv_res.text}"
    assert len(csv_res.content) > 0, "CSV content is empty"


if __name__ == "__main__":
    test_inventory_api()
    print("All inventory tests passed cleanly!")
