# 📦 Inventory Engine API

یک موتور مدیریت انبار سبک، سریع و ماژولار مبتنی بر **FastAPI** و **SQLAlchemy** به همراه احراز هویت امن **JWT (OAuth2)**، گزارش‌گیری تحلیلی موجودی و خروجی زنده CSV.

---

## 📸 Interactive API Documentation (Swagger UI)

![Inventory Engine Swagger Documentation](docs/swagger_preview.png)

---

## ✨ قابلیت‌های کلیدی (Features)

- **احراز هویت کامل (Auth):** ثبت‌نام امن کاربر، هشینگ پسورد و تولید توکن معتبر JWT با استاندارد OAuth2 Password Bearer.
- **مدیریت کالا و دسته‌بندی (Catalog Management):** ایجاد، ویرایش، حذف و کنترل کالاها با شناسه یکتای SKU و دسته‌بندی‌های منحصربه‌فرد.
- **گردش و ره‌گیری انبار (Stock Movements):** ثبت تراکنش‌های ورود و خروج موجودی و جلوگیری از منفی شدن موجودی کالا در سطح لاجیک.
- **اعتبارسنجی دقیق داده‌ها (Data Validation):** اعتبارسنجی صفر تا صد ورودی‌ها و خروجی‌ها با مدل‌های Pydantic v2.
- **گزارش‌گیری و خروجی (Reporting & Export):** 
  - گزارش کالاها با وضعیت موجودی بحرانی (Reorder Alert)
  - گزارش تحلیلی کل انبار
  - تولید و استریم زنده فایل **CSV / Excel** محصولات
- **تست‌های خودکار جامع (Automated Testing):** پوشش کامل ۱۷ سناریوی تست شامل یونیت‌تست‌های دیتابیس و تست یکپارچه سراسری (End-to-End) با **Pytest**.

---

## 🛠 تکنولوژی‌ها و ابزارها (Tech Stack)

- **زبان:** Python 3.13+
- **فریم‌ورک وب:** FastAPI
- **دیتابیس و ORM:** SQLite / SQLAlchemy
- **اعتبارسنجی:** Pydantic
- **امنیت:** Passlib (Bcrypt), Python-JOSE (JWT)
- **تست‌ها:** Pytest, AnyIO, FastAPI TestClient
- **سرور:** Uvicorn

---

## 🚀 راهنمای نصب و راه‌اندازی (Quick Start)

### ۱. فعال‌سازی محیط مجازی و نصب وابستگی‌ها
```bash
python -m venv venv
# Windows:
.\venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

pip install -r requirements.txt
۲. اجرای تست‌های خودکار (Pytest)
برای اطمینان از صحت کارکرد تمامی ماژول‌ها و تست‌های یکپارچه:

bash
pytest -v
۳. اجرای سرور توسعه (Uvicorn)
bash
uvicorn web_server:app --reload --port 8000
سپس وارد مرورگر شده و مستندات تعاملی را مشاهده کنید:

Swagger UI: http://127.0.0.1:8000/docs
ReDoc: http://127.0.0.1:8000/redoc
text

---

### گام سوم: ثبت در گیت (Git Commit & Push)

حالا در ترمینال دستورات زیر را بزن تا هم تصویر و هم فایل توضیحات در گیت ثبت شوند:

```bash
git add .
git commit -m "docs: add swagger screenshot and complete professional README"
git push