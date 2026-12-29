import csv
import io
import logging
import sqlite3
import time
from datetime import datetime, timezone
from typing import List

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from inventory_core.auth import (
    authenticate_user,
    create_access_token,
    get_current_user,
    get_password_hash,
    get_user_by_username,
)
from inventory_core.database import get_db
from inventory_core.models.category import Category
from inventory_core.models.product import Product
from inventory_core.models.stock_movement import StockMovement
from inventory_core.models.user import User
from inventory_core.schemas import (
    MovementType,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
    StockMovementCreate,
)

# تنظیمات لاگ‌گیری
logging.basicConfig(
    filename="inventory.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    encoding="utf-8",
)
logger = logging.getLogger("inventory_api")

app = FastAPI(
    title="Inventory Engine API",
    version="1.0.0",
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    logger.info(
        f"Path: {request.url.path} | Method: {request.method} | Status: {response.status_code} | Duration: {process_time:.4f}s"
    )
    return response


@app.get("/")
def read_root():
    return {"message": "سیستم انبارداری آنلاین فعال است."}


# --- توابع کمکی برای تطبیق خروجی با ProductResponse Pydantic ---
def _attach_product_response_fields(product: Product, db: Session) -> dict:
    """تبدیل ایمن شیء Product به دیکشنری سازگار با ProductResponse و هندل کردن مقادیر None محصولات قدیمی دیتابیس"""
    cat_name = "General"
    cat_id = getattr(product, "category_id", None)
    if cat_id:
        cat = db.query(Category).filter(Category.id == cat_id).first()
        if cat and cat.name:
            cat_name = cat.name

    created_at = getattr(product, "created_at", None)
    if not created_at:
        created_at = datetime.now(timezone.utc)

    # ایمن‌سازی فیلدهایی که ممکن است در دیتابیس None باشند:
    price_val = getattr(product, "price", 0.0) or 0.0
    selling_price_val = getattr(product, "selling_price", None)
    if selling_price_val is None:
        selling_price_val = price_val

    min_stock_val = getattr(product, "min_stock", None)
    if min_stock_val is None:
        min_stock_val = 0

    unit_val = getattr(product, "unit", None)
    if not unit_val:
        unit_val = "عدد"

    return {
        "id": product.id,
        "name": product.name,
        "sku": product.sku,
        "category_id": cat_id,
        "category": cat_name,
        "price": float(price_val),
        "selling_price": float(selling_price_val),
        "quantity": getattr(product, "quantity", 0) or 0,
        "unit": unit_val,
        "min_stock": int(min_stock_val),
        "created_at": created_at,
    }


# --- احراز هویت و کاربران ---


@app.post("/register")
def register_user(username: str, password: str, db: Session = Depends(get_db)):
    existing = get_user_by_username(db, username)
    if existing:
        raise HTTPException(
            status_code=400, detail="این نام کاربری قبلاً ثبت شده است"
        )

    hashed_password = get_password_hash(password)
    new_user = User(username=username, hashed_password=hashed_password)
    db.add(new_user)
    db.commit()
    return {"message": "کاربر با موفقیت ثبت‌نام شد"}


@app.post("/token")
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)
):
    user = authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="نام کاربری یا رمز عبور اشتباه است",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(data={"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer"}


@app.get("/users/me")
def read_users_me(current_user: User = Depends(get_current_user)):
    return {
        "username": current_user.username,
        "user_id": current_user.id,
    }


# --- محصولات ---


@app.get("/products", response_model=List[ProductResponse])
def get_products(db: Session = Depends(get_db)):
    products = db.query(Product).all()
    return [_attach_product_response_fields(p, db) for p in products]


@app.post(
    "/products",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_product(product_data: ProductCreate, db: Session = Depends(get_db)):
    existing_product = (
        db.query(Product).filter(Product.name == product_data.name).first()
    )
    if existing_product is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="محصولی با این نام قبلاً ثبت شده است.",
        )

    product_dict = product_data.model_dump()
    new_product = Product(**product_dict)

    if hasattr(new_product, "created_at") and not getattr(new_product, "created_at", None):
        new_product.created_at = datetime.now(timezone.utc)

    try:
        db.add(new_product)
        db.commit()
        db.refresh(new_product)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="اطلاعات محصول تکراری یا نامعتبر است.",
        )

    return _attach_product_response_fields(new_product, db)


@app.get("/products/{product_id}", response_model=ProductResponse)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="محصول یافت نشد."
        )
    return _attach_product_response_fields(product, db)


@app.put("/products/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int, product_data: ProductUpdate, db: Session = Depends(get_db)
):
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="محصول یافت نشد."
        )

    update_data = product_data.model_dump(exclude_unset=True)
    if "name" in update_data:
        duplicate_product = (
            db.query(Product)
            .filter(
                Product.name == update_data["name"],
                Product.id != product_id,
            )
            .first()
        )
        if duplicate_product is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="محصولی با این نام قبلاً ثبت شده است.",
            )

    for field, value in update_data.items():
        setattr(product, field, value)

    try:
        db.commit()
        db.refresh(product)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="اطلاعات محصول نامعتبر است.",
        )
    return _attach_product_response_fields(product, db)


@app.delete("/products/{product_id}")
def delete_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="محصول یافت نشد."
        )

    try:
        db.delete(product)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="این محصول دارای تراکنش است و قابل حذف نیست.",
        )
    return {"message": "محصول با موفقیت حذف شد."}


# --- تراکنش‌ها و انبارداری ---
@app.post("/transactions", status_code=status.HTTP_201_CREATED)
def create_stock_movement(
    movement: StockMovementCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    product = db.query(Product).filter(Product.id == movement.product_id).first()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="محصول یافت نشد."
        )

    # دریافت ایمن تعداد
    qty = getattr(movement, "change_qty", None)
    if qty is None:
        qty = getattr(movement, "quantity", 0)

    if qty <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="تعداد باید بیشتر از صفر باشد.",
        )

    # بررسی نوع تراکنش
    m_type = movement.movement_type
    type_str = m_type.value if hasattr(m_type, "value") else str(m_type)

    if type_str.upper() in ["OUT", "خروج"]:
        if product.quantity < qty:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="موجودی انبار کافی نیست.",
            )
        product.quantity -= qty
    elif type_str.upper() in ["IN", "ورود"]:
        product.quantity += qty
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="نوع تراکنش نامعتبر است.",
        )

    # ساخت داینامیک آرگومان‌ها فقط بر اساس فیلدهای موجود در مدل StockMovement
    movement_kwargs = {}
    
    if hasattr(StockMovement, "product_id"):
        movement_kwargs["product_id"] = movement.product_id
    if hasattr(StockMovement, "movement_type"):
        movement_kwargs["movement_type"] = movement.movement_type
    if hasattr(StockMovement, "user_id"):
        movement_kwargs["user_id"] = current_user.id
        
    # ستون‌های مقدار / تعداد
    if hasattr(StockMovement, "change_qty"):
        movement_kwargs["change_qty"] = qty
    if hasattr(StockMovement, "quantity"):
        movement_kwargs["quantity"] = qty

    # ستون یادداشت یا توضیحات (فقط در صورتی که ستونش در مدل باشد ست می‌شود)
    note_val = getattr(movement, "notes", None) or getattr(movement, "description", None)
    if hasattr(StockMovement, "notes"):
        movement_kwargs["notes"] = note_val
    elif hasattr(StockMovement, "description"):
        movement_kwargs["description"] = note_val

    new_transaction = StockMovement(**movement_kwargs)

    try:
        db.add(new_transaction)
        db.commit()
        db.refresh(new_transaction)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="ثبت تراکنش امکان‌پذیر نیست.",
        )

    return {
        "message": "تراکنش با موفقیت ثبت شد.",
        "product_id": product.id,
        "new_stock": product.quantity,
        "transaction_id": getattr(new_transaction, "id", None),
    }

@app.get("/inventory/report")
def get_inventory_report(db: Session = Depends(get_db)):
    products = db.query(Product).all()
    formatted_products = [_attach_product_response_fields(p, db) for p in products]

    total_items = sum(p.quantity for p in products)
    total_value = sum(
        p.quantity * getattr(p, "selling_price", 0) for p in products
    )
    return {
        "total_products": len(products),
        "total_quantity": total_items,
        "total_inventory_value": total_value,
        "products": formatted_products,
    }


@app.get("/reorders")
def get_reorder_items(db: Session = Depends(get_db)):
    return (
        db.query(Product)
        .filter(Product.quantity <= Product.min_stock)
        .all()
    )


@app.get("/reports/inventory/csv")
def export_inventory_csv(db: Session = Depends(get_db)):
    output = io.StringIO()
    output.write("\ufeff")
    writer = csv.writer(output)
    writer.writerow(["ID", "Product Name", "Quantity", "Price"])

    products = db.query(Product).all()
    for p in products:
        writer.writerow(
            [p.id, p.name, p.quantity, getattr(p, "selling_price", 0)]
        )

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": "attachment; filename=inventory_report.csv"
        },
    )


@app.get("/export/csv", summary="دانلود خروجی CSV محصولات")
def export_products_csv():
    conn = sqlite3.connect("inventory.db")
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products")
    rows = cursor.fetchall()
    headers = [d[0] for d in cursor.description]
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    writer.writerows(rows)
    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=products_export.csv"},
    )
