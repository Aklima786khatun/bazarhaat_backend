import os, json, random, time, uuid, shutil, math
from urllib.parse import quote_plus, quote
from typing import Optional, List
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, Text, func, text, create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
import uvicorn
import firebase_admin
from firebase_admin import auth as firebase_auth, credentials, storage
IST = timezone(timedelta(hours=5, minutes=30))
def now_ist():
    return datetime.now(timezone.utc).replace(tzinfo=None)

def now_utc():
    return now_ist()

def _ist_iso(dt):
    if not dt: return ""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc).astimezone(IST).isoformat()
    return dt.astimezone(IST).isoformat()
def distance_km(lat1, lng1, lat2, lng2):
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng/2)**2
    return R * (2 * math.asin(math.sqrt(a)))

if not firebase_admin._apps:
    try:
        cred_json = os.getenv("FIREBASE_CREDENTIALS")
        bucket_name = os.getenv("FIREBASE_BUCKET", "bazarhaat-rider.firebasestorage.app")
        if cred_json:
            cred = credentials.Certificate(json.loads(cred_json))
            firebase_admin.initialize_app(cred, {'storageBucket': bucket_name})
        else:
            firebase_admin.initialize_app()
        print("✅ Firebase Admin + Storage OK")
    except Exception as e:
        print(f"⚠️ Firebase Admin: {e}")

def upload_to_firebase(file_obj, filename, folder="bazarhaat_products"):
    bucket = storage.bucket()
    blob = bucket.blob(f"{folder}/{filename}")
    file_obj.seek(0)
    blob.upload_from_file(file_obj, content_type="image/jpeg")
    encoded_path = quote(f"{folder}/{filename}", safe='')
    return f"https://firebasestorage.googleapis.com/v0/b/{bucket.name}/o/{encoded_path}?alt=media"

DB_PASSWORD = os.getenv("DB_PASSWORD", "Bazarhaat@123")
DATABASE_URL_ENV = os.getenv("DATABASE_URL")
if DATABASE_URL_ENV:
    DATABASE_URL = DATABASE_URL_ENV
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
else:
    if os.getenv("RENDER") or os.getenv("RENDER_EXTERNAL_HOSTNAME"):
        raise Exception("❌ DATABASE_URL not set on Render!")
    else:
        DATABASE_URL = f"postgresql://postgres:{quote_plus(DB_PASSWORD)}@localhost:5433/bazarhaat"

if "sqlite" in DATABASE_URL:
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=10, max_overflow=20)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base = declarative_base()
app = FastAPI(title="BazarHaat Backend v8 Final - DATABASE V2 - DOOR TO DOOR", version="8.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

UPLOAD_BASE = "/tmp/uploads" if os.path.exists("/tmp") and os.access("/tmp", os.W_OK) else "uploads"
os.makedirs(os.path.join(UPLOAD_BASE, "riders"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_BASE, "products"), exist_ok=True)
UPLOAD_RIDERS = os.path.join(UPLOAD_BASE, "riders")
UPLOAD_PRODUCTS = os.path.join(UPLOAD_BASE, "products")

MAIN_VENDOR = "ANAMU7028"
OLD_VENDOR = "VENDOR-1793297620"

FIXED_STORES = {
  "BH-ST-001": {"id": "BH-ST-001", "name": "Hatidhura", "address": "Hatidhura, Dhubri - 783332", "lat": 26.3227, "lng": 89.8546, "customerRadiusKm": 7.0, "radius_km": 7.0, "pincode": "783332", "vendorId": "ANAMU7028", "vendor_id": "ANAMU7028"},
  "BH-ST-002": {"id": "BH-ST-002", "name": "Shimultapu", "address": "Shimultapu, Kokrajhar - 783361", "lat": 26.45211, "lng": 89.87697, "customerRadiusKm": 7.0, "radius_km": 7.0, "pincode": "783361", "vendorId": "ANAMU7028", "vendor_id": "ANAMU7028"},
  "BH-ST-003": {"id": "BH-ST-003", "name": "Gossaigaon", "address": "Gossaigaon, Kokrajhar - 783360", "lat": 26.448259, "lng": 89.970574, "customerRadiusKm": 7.0, "radius_km": 7.0, "pincode": "783360", "vendorId": "RAJ2360", "vendor_id": "RAJ2360"},
  "BH-ST-004": {"id": "BH-ST-004", "name": "Chapar", "address": "Chapar, Dhubri - 783348", "lat": 26.2700, "lng": 90.4600, "customerRadiusKm": 7.0, "radius_km": 7.0, "pincode": "783348", "vendorId": "ANAMU7028", "vendor_id": "ANAMU7028"},
  "BH-ST-005": {"id": "BH-ST-005", "name": "Gauripur", "address": "Gauripur, Dhubri - 783331", "lat": 26.0900, "lng": 89.9850, "customerRadiusKm": 7.0, "radius_km": 7.0, "pincode": "783331", "vendorId": "ANAMU7028", "vendor_id": "ANAMU7028"},
  "BH-ST-006": {"id": "BH-ST-006", "name": "Golokganj", "address": "Golokganj, Dhubri - 783334", "lat": 26.1000, "lng": 89.8200, "customerRadiusKm": 7.0, "radius_km": 7.0, "pincode": "783334", "vendorId": "ANAMU7028", "vendor_id": "ANAMU7028"},
  "BH-ST-007": {"id": "BH-ST-007", "name": "Agomani", "address": "Agomani, Dhubri - 783335", "lat": 26.1900, "lng": 89.7800, "customerRadiusKm": 7.0, "radius_km": 7.0, "pincode": "783335", "vendorId": "ANAMU7028", "vendor_id": "ANAMU7028"},
  "BH-ST-008": {"id": "BH-ST-008", "name": "Dhubri - 1", "address": "Dhubri Town - Left - 783301", "lat": 26.0180, "lng": 89.9850, "customerRadiusKm": 3.5, "radius_km": 3.5, "pincode": "783301", "vendorId": "ANAMU7028", "vendor_id": "ANAMU7028"},
  "BH-ST-009": {"id": "BH-ST-009", "name": "Dhubri - 2", "address": "Dhubri Town - Right - 783301", "lat": 26.0220, "lng": 90.0050, "customerRadiusKm": 3.5, "radius_km": 3.5, "pincode": "783301", "vendorId": "ANAMU7028", "vendor_id": "ANAMU7028"},
  "BH-ST-010": {"id": "BH-ST-010", "name": "Kokrajhar - 1", "address": "Kokrajhar Town - Left - 783370", "lat": 26.4000, "lng": 90.2700, "customerRadiusKm": 3.5, "radius_km": 3.5, "pincode": "783370", "vendorId": "ANAMU7028", "vendor_id": "ANAMU7028"},
  "BH-ST-011": {"id": "BH-ST-011", "name": "Kokrajhar - 2", "address": "Kokrajhar Town - Right - 783370", "lat": 26.4100, "lng": 90.2900, "customerRadiusKm": 3.5, "radius_km": 3.5, "pincode": "783370", "vendorId": "ANAMU7028", "vendor_id": "ANAMU7028"},
}

def clean_phone(p: str) -> str:
    if not p: return ""
    p = str(p).replace("+91","").replace(" ","").replace("-","").strip()
    return p[-10:] if len(p) >= 10 else p

def fix_old_firebase_url(img: str) -> str:
    if not img: return ""
    img = img.strip()
    if "1542838132" in img: return ""
    if "photo-1542838132" in img: return ""
    if "via.placeholder" in img or "placeholder.com" in img: return ""
    if "%252F" in img: img = img.replace("%252F", "%2F")
    if "?alt=media?alt=media" in img: img = img.replace("?alt=media?alt=media", "?alt=media")
    if "?alt=media&alt=media" in img: img = img.replace("?alt=media&alt=media", "?alt=media")
    return img

class Vendor(Base):
    __tablename__ = "vendors"
    id = Column(String, primary_key=True)
    name = Column(String); owner = Column(String); phone = Column(String)
    address = Column(String); city = Column(String)
    orders = Column(Integer, default=0)
    isOnline = Column(Boolean, default=True); isActive = Column(Boolean, default=True)
    status = Column(String, default="pending")
    categories = Column(String, default="General")
    password = Column(String, default="")
    store_id = Column(String, default="")
    store_ids = Column(Text, default="[]")
    lat = Column(Float, default=0); lng = Column(Float, default=0)
    created_at = Column(DateTime, default=now_ist)

class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True, autoincrement=True); name = Column(String); price = Column(Float)
    original_price = Column(Float, nullable=True); discount = Column(Float, default=0); offer_text = Column(String, default="")
    stock = Column(Integer, default=100); image = Column(Text); category = Column(String, default="General"); vendor_id = Column(String)
    description = Column(Text, default=""); store_id = Column(String, default="")

class Rider(Base):
    __tablename__ = "riders"
    id = Column(String, primary_key=True); name = Column(String, default=""); phone = Column(String, unique=True, index=True)
    is_verified = Column(Boolean, default=False); user_type = Column(String, default="RIDER"); vehicle = Column(String, default="")
    bike_number = Column(String, default=""); bank_account = Column(String, default=""); ifsc = Column(String, default="")
    upi = Column(String, default=""); rating = Column(Float, default=4.8); total_deliveries = Column(Integer, default=0)
    earning = Column(Float, default=0.0); photo_url = Column(String, default=""); rc_url = Column(String, default="")
    license_url = Column(String, default=""); aadhaar_url = Column(String, default="")
    current_lat = Column(Float, default=0); current_lng = Column(Float, default=0)
    last_location_at = Column(DateTime, nullable=True)

class Order(Base):
    __tablename__ = "orders"
    id = Column(String, primary_key=True)
    otp = Column(String); delivery_otp = Column(String); pickup_otp = Column(String); store_qr = Column(String)
    amount = Column(Float); customer = Column(String); customer_phone = Column(String, index=True); phone = Column(String)
    address = Column(Text)
    house_no = Column(String, default=""); street = Column(String, default=""); landmark = Column(String, default=""); house_color = Column(String, default="")
    town = Column(String, default="Hatidhura"); pincode = Column(String, default="783332")
    customer_lat = Column(Float, default=0); customer_lng = Column(Float, default=0)
    store_lat = Column(Float, default=0); store_lng = Column(Float, default=0)
    status = Column(String, default="New", index=True)
    earning = Column(Float, default=0)
    vendor_id = Column(String, index=True); store_id = Column(String, default="", index=True)
    rider_id = Column(String, nullable=True, index=True)
    items = Column(Text, default="[]"); payment_method = Column(String, default="COD"); total_items = Column(Integer, default=1)
    created_at = Column(DateTime, default=now_ist)
    eta = Column(String, default="")
    packed_at = Column(String, default="")
    rejected_by = Column(Text, default="")
class Payout(Base):
    __tablename__ = "payouts"
    id = Column(String, primary_key=True); rider_id = Column(String); amount = Column(Float); method = Column(String)
    upi_id = Column(String, nullable=True); bank_account = Column(String, nullable=True); ifsc = Column(String, nullable=True)
    status = Column(String, default="Processing"); created_at = Column(DateTime, default=now_ist)

class RiderLocation(Base):
    __tablename__ = "rider_locations"
    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String, index=True); rider_id = Column(String, index=True)
    lat = Column(Float); lng = Column(Float); updated_at = Column(DateTime, default=now_ist)

class Customer(Base):
    __tablename__ = "customers"
    id = Column(String, primary_key=True)
    name = Column(String, default="BazarHaat Customer")
    phone = Column(String, unique=True, index=True); email = Column(String, nullable=True)
    house_no = Column(String, default=""); street = Column(String, default=""); landmark = Column(String, default=""); house_color = Column(String, default="")
    address = Column(String, nullable=True); town = Column(String, nullable=True, default="Hatidhura"); pincode = Column(String, nullable=True, default="783332")
    lat = Column(Float, default=0); lng = Column(Float, default=0); profile_photo = Column(String, default="")
    created_at = Column(DateTime, default=now_ist)

class Setting(Base):
    __tablename__ = "settings"
    key = Column(String, primary_key=True); value = Column(String, default="true")

def product_to_dict(p):
    img = fix_old_firebase_url(p.image or "")
    return {"id": p.id, "name": p.name, "price": p.price, "original_price": p.original_price, "discount": p.discount, "offer_text": p.offer_text or "", "stock": p.stock, "image": img, "imageUrl": img, "category": p.category, "vendor_id": p.vendor_id, "vendorId": p.vendor_id, "store_id": getattr(p, "store_id", "") or "", "storeId": getattr(p, "store_id", "") or "", "description": p.description or ""}

def fix_item_image(item: dict, db=None):
    it = dict(item)
    img = it.get("image") or it.get("imageUrl") or it.get("image_url") or it.get("img") or it.get("photo") or ""
    img = fix_old_firebase_url(img)
    it["image"] = img; it["imageUrl"] = img
    if not it.get("name"): it["name"] = it.get("productName") or it.get("title") or "Product"
    if it.get("qty") is None: it["qty"] = it.get("quantity") or 1
    if not it.get("vendor_id") and it.get("vendorId"): it["vendor_id"] = it["vendorId"]
    if not it.get("vendorId") and it.get("vendor_id"): it["vendorId"] = it["vendor_id"]
    return it
def delivery_info(o):
    try:
        items = json.loads(o.items) if o.items else []
    except:
        items = []
    if not isinstance(items, list):
        items = []
    cats = " ".join([
        str(i.get("category", "")).lower()
        for i in items if isinstance(i, dict)
    ])
    fast = any(x in cats for x in ["veget", "fruit", "grocery", "fish", "meat", "sabzi", "dairy"])
    slow = any(x in cats for x in ["cloth", "fashion", "electronic", "baby"])

    window = "2 - 6 Hours" if (slow and not fast) else "20 - 40 min"

    msg = {
        "New": "Order received, vendor is confirming your order",
        "Accepted_by_Vendor": "Vendor is packing your order",
        "ReadyForPickup": "Packing complete, rider is coming",
        "Accepted_by_Rider": "Rider is coming to the store",
        "Picked_by_Rider": "Rider has left, arriving soon",
        "Delivered": "Delivered, thank you!",
        "Rejected_by_Vendor": "Sorry, this item is not available right now",
        "Cancelled": "Order cancelled",
    }.get(o.status, o.status or "")

    if o.created_at and o.status in ["New", "Accepted_by_Vendor", "ReadyForPickup"]:
        age = (now_ist() - o.created_at).total_seconds() / 60
        if age >= 25 and not slow:
            msg = "Packing / traffic is taking some time, 10 more minutes. Sorry for the delay"

    return window, msg

def order_to_dict(o, viewer="rider"):
    try:
        items_list = json.loads(o.items) if o.items else []
        if isinstance(items_list, dict):
            items_list = [items_list]
        if not isinstance(items_list, list):
            items_list = []
    except:
        items_list = []
    items_list = [fix_item_image(it, None) for it in items_list if isinstance(it, dict)]

    window, status_msg = delivery_info(o)

    return {
        "id": o.id, "orderId": o.id,
        "customer": o.customer, "customerName": o.customer,
        "amount": o.amount, "total": o.amount,
        "otp": (o.delivery_otp or o.otp or "") if viewer == "customer" else "",
        "delivery_otp": (o.delivery_otp or o.otp or "") if viewer == "customer" else "",
        "pickup_otp": (o.pickup_otp or "") if viewer == "vendor" else "",
        "store_qr": o.store_qr, "status": o.status,
        "eta": o.eta or "",
        "delivery_window": window,
        "status_message": status_msg,
        "address": o.address,
        "house_no": o.house_no or "", "street": o.street or "",
        "landmark": o.landmark or "", "house_color": o.house_color or "",
        "town": o.town or "", "pincode": o.pincode or "",
        "customer_lat": o.customer_lat or 0, "customer_lng": o.customer_lng or 0,
        "store_lat": o.store_lat or 0, "store_lng": o.store_lng or 0,
        "customer_phone": o.customer_phone, "phone": o.phone,
        "items": items_list,
        "total_items": o.total_items or len(items_list),
        "payment_method": o.payment_method or "COD",
        "created_at": _ist_iso(o.created_at),
        "vendor_id": o.vendor_id,
        "store_id": o.store_id or "", "storeId": o.store_id or "",
        "rider_id": o.rider_id or "",
        "earning": o.earning or 0,
        "rejected_by": getattr(o, "rejected_by", "") or "",
    }

Base.metadata.create_all(bind=engine)

try:
    with engine.connect() as conn:
        stmts = [
            "ALTER TABLE riders ADD COLUMN bike_number VARCHAR DEFAULT ''",
            "ALTER TABLE riders ADD COLUMN user_type VARCHAR DEFAULT 'RIDER'",
            "ALTER TABLE riders ADD COLUMN photo_url VARCHAR DEFAULT ''",
            "ALTER TABLE riders ADD COLUMN rc_url VARCHAR DEFAULT ''",
            "ALTER TABLE riders ADD COLUMN license_url VARCHAR DEFAULT ''",
            "ALTER TABLE riders ADD COLUMN aadhaar_url VARCHAR DEFAULT ''",
            "ALTER TABLE riders ADD COLUMN bank_account VARCHAR DEFAULT ''",
            "ALTER TABLE riders ADD COLUMN ifsc VARCHAR DEFAULT ''",
            "ALTER TABLE riders ADD COLUMN upi VARCHAR DEFAULT ''",
            "ALTER TABLE riders ADD COLUMN current_lat FLOAT DEFAULT 0",
            "ALTER TABLE riders ADD COLUMN current_lng FLOAT DEFAULT 0",
            "ALTER TABLE riders ADD COLUMN last_location_at TIMESTAMP",
            "ALTER TABLE products ADD COLUMN vendor_id VARCHAR",
            "ALTER TABLE products ADD COLUMN category VARCHAR DEFAULT 'General'",
            "ALTER TABLE products ADD COLUMN original_price FLOAT DEFAULT 0",
            "ALTER TABLE products ADD COLUMN discount FLOAT DEFAULT 0",
            "ALTER TABLE products ADD COLUMN offer_text VARCHAR DEFAULT ''",
            "ALTER TABLE products ADD COLUMN description TEXT DEFAULT ''",
            "ALTER TABLE products ADD COLUMN store_id VARCHAR DEFAULT ''",
            "ALTER TABLE customers ADD COLUMN town VARCHAR DEFAULT 'Hatidhura'",
            "ALTER TABLE customers ADD COLUMN pincode VARCHAR DEFAULT '783332'",
            "ALTER TABLE customers ADD COLUMN house_no VARCHAR DEFAULT ''",
            "ALTER TABLE customers ADD COLUMN street VARCHAR DEFAULT ''",
            "ALTER TABLE customers ADD COLUMN landmark VARCHAR DEFAULT ''",
            "ALTER TABLE customers ADD COLUMN house_color VARCHAR DEFAULT ''",
            "ALTER TABLE customers ADD COLUMN lat FLOAT DEFAULT 0",
            "ALTER TABLE customers ADD COLUMN lng FLOAT DEFAULT 0",
            "ALTER TABLE customers ADD COLUMN profile_photo VARCHAR DEFAULT ''",
            "ALTER TABLE vendors ADD COLUMN status VARCHAR DEFAULT 'pending'",
            "ALTER TABLE vendors ADD COLUMN categories VARCHAR DEFAULT 'General'",
            "ALTER TABLE vendors ADD COLUMN created_at TIMESTAMP DEFAULT NOW()",
            "ALTER TABLE vendors ADD COLUMN password VARCHAR DEFAULT ''",
            "ALTER TABLE vendors ADD COLUMN store_id VARCHAR DEFAULT ''",
            "ALTER TABLE vendors ADD COLUMN store_ids TEXT DEFAULT '[]'",
            "ALTER TABLE vendors ADD COLUMN lat FLOAT DEFAULT 0",
            "ALTER TABLE vendors ADD COLUMN lng FLOAT DEFAULT 0",
            "ALTER TABLE orders ADD COLUMN items TEXT DEFAULT '[]'",
            "ALTER TABLE orders ADD COLUMN payment_method VARCHAR DEFAULT 'COD'",
            "ALTER TABLE orders ADD COLUMN total_items INTEGER DEFAULT 1",
            "ALTER TABLE orders ADD COLUMN delivery_otp VARCHAR DEFAULT ''",
            "ALTER TABLE orders ADD COLUMN pickup_otp VARCHAR DEFAULT ''",
            "ALTER TABLE orders ADD COLUMN store_id VARCHAR DEFAULT ''",
            "ALTER TABLE orders ADD COLUMN house_no VARCHAR DEFAULT ''",
            "ALTER TABLE orders ADD COLUMN street VARCHAR DEFAULT ''",
            "ALTER TABLE orders ADD COLUMN landmark VARCHAR DEFAULT ''",
            "ALTER TABLE orders ADD COLUMN house_color VARCHAR DEFAULT ''",
            "ALTER TABLE orders ADD COLUMN town VARCHAR DEFAULT 'Hatidhura'",
            "ALTER TABLE orders ADD COLUMN pincode VARCHAR DEFAULT '783332'",
            "ALTER TABLE orders ADD COLUMN customer_lat FLOAT DEFAULT 0",
            "ALTER TABLE orders ADD COLUMN customer_lng FLOAT DEFAULT 0",
            "ALTER TABLE orders ADD COLUMN store_lat FLOAT DEFAULT 0",
            "ALTER TABLE orders ADD COLUMN store_lng FLOAT DEFAULT 0",
            "ALTER TABLE orders ADD COLUMN eta VARCHAR DEFAULT ''",
            "ALTER TABLE orders ADD COLUMN packed_at VARCHAR DEFAULT ''",
            "ALTER TABLE orders ADD COLUMN rejected_by TEXT DEFAULT ''",
        ]
        for s in stmts:
            pg = s.replace("ADD COLUMN", "ADD COLUMN IF NOT EXISTS") if "sqlite" not in DATABASE_URL else s
            try: conn.execute(text(pg))
            except Exception as ex: print(f"Migration skip: {pg} -> {ex}")
        try:
            if "sqlite" not in DATABASE_URL:
                conn.execute(text("CREATE TABLE IF NOT EXISTS rider_locations (id SERIAL PRIMARY KEY, order_id VARCHAR, rider_id VARCHAR, lat FLOAT, lng FLOAT, updated_at TIMESTAMP DEFAULT NOW())"))
                conn.execute(text("CREATE TABLE IF NOT EXISTS settings (key VARCHAR PRIMARY KEY, value VARCHAR DEFAULT 'true')"))
                conn.execute(text("INSERT INTO settings (key,value) VALUES ('isUserAppLive','true'),('isVendorAppLive','true'),('isRiderAppLive','true'),('isMainWebsiteLive','true'),('isOrderTakingLive','true') ON CONFLICT (key) DO NOTHING"))
            else:
                conn.execute(text("CREATE TABLE IF NOT EXISTS rider_locations (id INTEGER PRIMARY KEY AUTOINCREMENT, order_id VARCHAR, rider_id VARCHAR, lat FLOAT, lng FLOAT, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"))
                conn.execute(text("CREATE TABLE IF NOT EXISTS settings (key VARCHAR PRIMARY KEY, value VARCHAR DEFAULT 'true')"))
            print("✅ rider_locations + settings OK")
        except Exception as ex: print(f"rider_locations create skip: {ex}")
        conn.commit(); print("✅ Migration OK")
except Exception as e: print(f"Migration Note: {e}")

class RiderOtpRequest(BaseModel): phone: str
class RiderOtpVerify(BaseModel): phone: str; otp: str
class FirebaseVerifyRequest(BaseModel): idToken: str; phone: str
class CustomerLoginRequest(BaseModel): phone: str
class CustomerVerifyRequest(BaseModel): phone: str; otp: str; name: Optional[str] = None
class CustomerRegisterRequest(BaseModel):
    phone: str; name: str; town: Optional[str] = "Hatidhura"; address: Optional[str] = ""; pincode: Optional[str] = "783332"
    house_no: Optional[str] = ""; street: Optional[str] = ""; landmark: Optional[str] = ""; house_color: Optional[str] = ""
    lat: Optional[float] = 0; lng: Optional[float] = 0; profile_photo: Optional[str] = ""
class PlaceOrderRequest(BaseModel):
    phone: str; cart: List[dict]; total: float; address: Optional[str] = ""; payment_id: Optional[str] = "COD"
    vendor_id: Optional[str] = None; store_id: Optional[str] = None; storeId: Optional[str] = None
    town: Optional[str] = None; zone: Optional[str] = None
    house_no: Optional[str] = ""; street: Optional[str] = ""; landmark: Optional[str] = ""; house_color: Optional[str] = ""
    lat: Optional[float] = 0; lng: Optional[float] = 0; customer_lat: Optional[float] = 0; customer_lng: Optional[float] = 0
    customerName: Optional[str] = None; customer_name: Optional[str] = None; name: Optional[str] = None; customerPhone: Optional[str] = None; pincode: Optional[str] = None
class ApproveRiderRequest(BaseModel):
    rider_id: Optional[str] = None; id: Optional[str] = None; is_verified: Optional[bool] = True
class VendorRegisterRequest(BaseModel):
    storeId: Optional[str] = ""; store_id: Optional[str] = ""; storeName: Optional[str] = ""; store_name: Optional[str] = ""
    ownerName: Optional[str] = ""; owner: Optional[str] = ""; name: Optional[str] = ""
    mobile: Optional[str] = ""; phone: Optional[str] = ""; password: Optional[str] = ""; userId: Optional[str] = ""; user_id: Optional[str] = ""
    vendorId: Optional[str] = ""; vendor_id: Optional[str] = ""
    city: Optional[str] = "Hatidhura"; address: Optional[str] = ""; categories: Optional[List[str]] = []
    lat: Optional[float] = 0; lng: Optional[float] = 0
class VendorLoginRequest(BaseModel):
    userId: Optional[str] = ""; user_id: Optional[str] = ""; vendorId: Optional[str] = ""; mobile: Optional[str] = ""; phone: Optional[str] = ""; password: Optional[str] = ""; userName: Optional[str] = ""

@app.get("/")
def home(): return {"message": "BazarHaat Backend v8 Final - DATABASE V2 - DOOR TO DOOR", "status": "OK"}

@app.get("/api/stores")
def get_stores():
    out = []
    for sid, s in FIXED_STORES.items():  # ✅ .items() lagana zaroori hai
        out.append({
            "id": sid,  # ✅ sid se lo, s["id"] se nahi
            "store_id": sid,
            "storeId": sid,
            "vendorId": s.get("vendorId", "ANAMU7028"),
            "vendor_id": s.get("vendorId", "ANAMU7028"),
            "name": s["name"],
            "address": s.get("address", s["name"]),
            "city": s.get("address", s["name"]),
            "pincode": s["pincode"],
            "lat": s["lat"],
            "lng": s["lng"],
            "customerRadiusKm": s.get("customerRadiusKm", 7.0),
            "radius_km": s.get("customerRadiusKm", 7.0),
            "status": "LIVE",
            "is_active": True,
            "owner": "",
            "phone": ""
        })
    return out
@app.get("/api/store/{store_id}")
def get_store_by_id(store_id: str):
    s = FIXED_STORES.get(store_id)
    if s:
        return {"id": store_id, "storeId": store_id, "vendorId": s.get("vendorId", "ANAMU7028"), "name": s["name"], "owner": "", "phone": "", "city": s.get("address", s["name"]), "address": s.get("address", s["name"]), "status": "LIVE", "categories": "General", "lat": s["lat"], "lng": s["lng"]}
    db = SessionLocal()
    try:
        v = db.query(Vendor).filter(Vendor.id == store_id).first()
        if not v: v = db.query(Vendor).filter(Vendor.store_id == store_id).first()
        if not v: raise HTTPException(status_code=404, detail="Store not found")
        return {"id": v.id, "storeId": v.store_id or v.id, "vendorId": v.id, "name": v.name, "owner": v.owner, "phone": v.phone, "city": v.city, "address": v.address, "status": v.status, "categories": v.categories, "lat": v.lat or 0, "lng": v.lng or 0}
    finally: db.close()

@app.get("/api/app-status")
def app_status():
    db = SessionLocal()
    try:
        rows = db.query(Setting).all(); d = {r.key: (r.value == "true") for r in rows}
        return {
            "isUserAppLive": d.get("isUserAppLive", True),
            "isVendorAppLive": d.get("isVendorAppLive", True),
            "isRiderAppLive": d.get("isRiderAppLive", True),
            "isMainWebsiteLive": d.get("isMainWebsiteLive", True),
            "isOrderTakingLive": d.get("isOrderTakingLive", True),
            "status": "OK",
            "main_vendor": MAIN_VENDOR
        }
    finally: db.close()
@app.post("/api/orders/{order_id}/packaging-complete")
def packaging_complete(order_id: str):
    db = SessionLocal()
    try:
        o = db.query(Order).filter(Order.id == order_id).first()
        if not o: raise HTTPException(status_code=404, detail="Order not found")
        if o.status not in ["Accepted_by_Vendor","Accepted","Preparing"]:
            return {"success": False, "message": f"Order is now {o.status} - Vendor must accept first"}
        o.status = "ReadyForPickup"
        if not o.pickup_otp:
            o.pickup_otp = str(random.randint(1000,9999))
        o.packed_at = datetime.now(IST).strftime("%I:%M %p")
        db.commit()
        return {"success": True, "status": "ReadyForPickup"}
    finally: db.close()

@app.get("/api/status")
def status_api(): return {"status": "OK", "message": "BazarHaat Backend Live"}

@app.post("/api/customer/auth/firebase-verify")
def firebase_verify_customer(req: FirebaseVerifyRequest):
    db = SessionLocal()
    try:
        phone = clean_phone(req.phone)
        try:
            decoded = firebase_auth.verify_id_token(req.idToken)
            phone = clean_phone(decoded.get("phone_number",""))
        except: raise HTTPException(status_code=401, detail="Invalid Firebase Token")
        if len(phone)!=10: raise HTTPException(status_code=400, detail=f"Invalid phone: {phone}")
        c = db.query(Customer).filter(Customer.phone == phone).first()
        if not c:
            c = Customer(id=f"CUST-{uuid.uuid4().hex[:6].upper()}", phone=phone, name="BazarHaat Customer")
            db.add(c); db.commit(); db.refresh(c)
            return {"success": True, "isNewUser": True, "customer": {"id": c.id, "phone": c.phone, "name": c.name}}
        return {"success": True, "isNewUser": False, "customer": {"id": c.id, "phone": c.phone, "name": c.name, "town": c.town, "address": c.address or "", "house_no": c.house_no or "", "street": c.street or "", "landmark": c.landmark or "", "house_color": c.house_color or "", "lat": c.lat or 0, "lng": c.lng or 0, "pincode": c.pincode or "783332", "profile_photo": c.profile_photo or ""}}
    finally: db.close()
@app.post("/api/rider/auth/firebase-verify")
def firebase_verify_rider(req: FirebaseVerifyRequest):
    db = SessionLocal()
    try:
        phone = clean_phone(req.phone)
        try:
            decoded = firebase_auth.verify_id_token(req.idToken)
            phone = clean_phone(decoded.get("phone_number",""))
        except: raise HTTPException(status_code=401, detail="Invalid Firebase Token")
        if len(phone)!=10: raise HTTPException(status_code=400, detail=f"Invalid phone: {phone}")
        rider = db.query(Rider).filter(Rider.phone == phone).first()
        if not rider:
            new_id = f"RIDER-{phone[-4:]}-{uuid.uuid4().hex[:3].upper()}"
            rider = Rider(id=new_id, phone=phone, is_verified=False, earning=0, name="")
            db.add(rider); db.commit(); db.refresh(rider)
            return {"success": True, "rider_id": rider.id, "isNewUser": True, "profileExists": False}
        return {"success": True, "rider_id": rider.id, "isNewUser": False, "profileExists": bool(rider.name and rider.bike_number), "is_verified": rider.is_verified}
    finally: db.close()
@app.get("/api/rider/profile/{rider_id}")
def get_rider_profile(rider_id: str):
    db = SessionLocal()
    try:
        clean = clean_phone(rider_id)
        rider = db.query(Rider).filter(Rider.id == rider_id).first()
        if not rider: rider = db.query(Rider).filter(Rider.phone == clean).first()
        if not rider: rider = db.query(Rider).filter(Rider.phone == rider_id).first()
        if not rider: return {"not_found": True, "is_verified": False}
        return {"rider_id": rider.id, "id": rider.id, "phone": rider.phone, "name": rider.name, "bike_number": rider.bike_number, "is_verified": rider.is_verified, "earning": float(rider.earning or 0), "total_deliveries": int(rider.total_deliveries or 0), "rating": float(rider.rating or 4.8), "vehicle": rider.vehicle or "", "upi": rider.upi or "", "bank_account": rider.bank_account or "", "ifsc": rider.ifsc or "", "photo_url": rider.photo_url or "", "rc_url": rider.rc_url or "", "license_url": rider.license_url or "", "aadhaar_url": rider.aadhaar_url or "", "current_lat": rider.current_lat or 0, "current_lng": rider.current_lng or 0}
    finally: db.close()
@app.post("/api/customer/register")
def register_customer(req: CustomerRegisterRequest):
    phone = clean_phone(req.phone)
    if len(phone)!=10: raise HTTPException(status_code=400, detail="Invalid phone - 10 digit required")
    db = SessionLocal()
    try:
        existing = db.query(Customer).filter(Customer.phone == phone).first()
        if existing:
            existing.name=req.name; existing.town=req.town; existing.address=req.address; existing.pincode=req.pincode or "783332"
            existing.house_no=req.house_no or ""; existing.street=req.street or ""; existing.landmark=req.landmark or ""; existing.house_color=req.house_color or ""
            existing.lat=req.lat or 0; existing.lng=req.lng or 0; existing.profile_photo=req.profile_photo or ""
            db.commit(); db.refresh(existing)
            return {"success": True, "message": "Already registered", "customer": {"id": existing.id, "phone": existing.phone, "name": existing.name, "town": existing.town, "pincode": existing.pincode}}
        new_customer = Customer(id=f"CUST-{uuid.uuid4().hex[:6].upper()}", phone=phone, name=req.name, town=req.town or "Hatidhura", address=req.address or "", pincode=req.pincode or "783332", house_no=req.house_no or "", street=req.street or "", landmark=req.landmark or "", house_color=req.house_color or "", lat=req.lat or 0, lng=req.lng or 0, profile_photo=req.profile_photo or "")
        db.add(new_customer); db.commit(); db.refresh(new_customer)
        return {"success": True, "customer": {"id": new_customer.id, "phone": new_customer.phone, "name": new_customer.name, "town": new_customer.town, "pincode": new_customer.pincode, "address": new_customer.address}}
    finally: db.close()
@app.post("/api/customer/place-order")
def customer_place_order(req: PlaceOrderRequest):
    phone = clean_phone(req.phone or req.customerPhone or "")
    db = SessionLocal()
    try:
        # FIX 1: Admin ne Customer App ya Order band kiya hai to order mat lo
        if not control_bool(db, "isUserAppLive") or not control_bool(db, "isOrderTakingLive"):
            raise HTTPException(status_code=403, detail=" BazarHaat is currently closed. Please come back in a while.")

        if len(phone) != 10:
            raise HTTPException(status_code=400, detail=" Please enter a valid 10 digit mobile number")
        if not req.cart:
            raise HTTPException(status_code=400, detail="Cart is empty, please select items first")

        customer = db.query(Customer).filter(Customer.phone == phone).first()
        if not customer:
            cust_name = req.customerName or req.customer_name or req.name or "Customer"
            customer = Customer(id=f"CUST-{uuid.uuid4().hex[:6].upper()}", phone=phone, name=cust_name, town=req.town or "Hatidhura", address=req.address or "", pincode=req.pincode or "783332", house_no=req.house_no or "", street=req.street or "", landmark=req.landmark or "", house_color=req.house_color or "", lat=req.lat or req.customer_lat or 0, lng=req.lng or req.customer_lng or 0)
            db.add(customer); db.commit(); db.refresh(customer)
        real_name = req.customerName or req.customer_name or req.name or customer.name or "Customer"
        if real_name in ["", "User", "user"]: real_name = customer.name
        vendor_id = MAIN_VENDOR
        if req.vendor_id and req.vendor_id.strip() not in ["", OLD_VENDOR]: vendor_id = str(req.vendor_id).strip()
        elif req.cart and len(req.cart) > 0:
            first_item = req.cart[0]
            vid = first_item.get("vendor_id") or first_item.get("vendorId") or ""
            if vid and str(vid).strip() not in ["", OLD_VENDOR]: vendor_id = str(vid).strip()
            elif vid and str(vid).strip() == OLD_VENDOR: vendor_id = MAIN_VENDOR
        store_id = (req.store_id or req.storeId or "").strip()
        if not store_id and req.cart and len(req.cart) > 0:
            store_id = str(req.cart[0].get("store_id") or req.cart[0].get("storeId") or "").strip()
        if not store_id:
            v = db.query(Vendor).filter(Vendor.id == vendor_id).first()
            if v and v.store_id: store_id = v.store_id

        if not store_id:
            town_lower = (req.town or "").lower().strip()
            if town_lower:
                for sid, s in FIXED_STORES.items():
                    if s["name"].lower() in town_lower or town_lower in s["name"].lower():
                        store_id = sid
                        break
            if not store_id and req.pincode:
                for sid, s in FIXED_STORES.items():
                    if s["pincode"] == str(req.pincode).strip():
                        store_id = sid
                        break
            if not store_id:
                c_lat = req.customer_lat or req.lat or 0
                c_lng = req.customer_lng or req.lng or 0
                if c_lat and c_lng:
                    best = None
                    best_d = 999999
                    for sid, s in FIXED_STORES.items():
                        d = distance_km(c_lat, c_lng, s["lat"], s["lng"])
                        if d < best_d:
                            best_d = d
                            best = sid
                    if best:
                        store_id = best
            if not store_id:
                store_id = "BH-ST-001"

        # FIX 2: Admin ne ye wali dukaan band ki hai to is dukaan ka order mat lo
        if not control_bool(db, f"store_{store_id}"):
            store_name = FIXED_STORES.get(store_id, {}).get("name", store_id)
            raise HTTPException(status_code=403, detail=f"{store_name}  store is currently closed. Please order from another store.")

        if store_id in FIXED_STORES:
            vendor_id = FIXED_STORES[store_id].get("vendorId", vendor_id)

        order_id = f"BH-{random.randint(100,999)}-{uuid.uuid4().hex[:3].upper()}"
        delivery_otp = str(random.randint(1000,9999))
        total = req.total or sum([float(i.get('price',0))*int(i.get('qty',1) if 'qty' in i else i.get('quantity',1)) for i in req.cart])
        full_address = req.address or customer.address or ""
        town = req.town or customer.town or "Hatidhura"; pincode = req.pincode or customer.pincode or "783332"
        if town and town not in full_address: full_address = f"{full_address}, {town}" if full_address else town
        if pincode and pincode not in full_address: full_address = f"{full_address} - {pincode}"
        if not full_address: full_address = f"{town} - {pincode}"
        fixed_cart = [fix_item_image(it, None) for it in (req.cart or [])]
        for it in fixed_cart:
            if not it.get("vendor_id"): it["vendor_id"] = vendor_id; it["vendorId"] = vendor_id
            if not it.get("store_id") and store_id: it["store_id"] = store_id; it["storeId"] = store_id
        earning = 10.0
        new_order = Order(id=order_id, otp=delivery_otp, delivery_otp=delivery_otp, pickup_otp="", store_qr=f"STORE-{order_id}", amount=total, customer=real_name, customer_phone=phone, phone=phone, address=full_address, house_no=req.house_no or customer.house_no or "", street=req.street or customer.street or "", landmark=req.landmark or customer.landmark or "", house_color=req.house_color or customer.house_color or "", town=town, pincode=pincode, customer_lat=req.customer_lat or req.lat or customer.lat or 0, customer_lng=req.customer_lng or req.lng or customer.lng or 0, status="New", earning=earning, vendor_id=vendor_id, store_id=store_id, items=json.dumps(fixed_cart), payment_method=req.payment_id or "COD", total_items=len(fixed_cart))
        db.add(new_order); db.commit()
        return {"success": True, "id": order_id, "order_id": order_id, "vendor_id": vendor_id, "store_id": store_id, "customer": real_name, "address": full_address, "delivery_otp": delivery_otp}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"❌ Place order error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally: db.close()
@app.post("/api/customer/order")
def customer_place_order_alias(req: PlaceOrderRequest): return customer_place_order(req)
@app.post("/api/orders")
def place_order_generic(req: dict):
    db = SessionLocal()
    try:
        if not control_bool(db, "isUserAppLive") or not control_bool(db, "isOrderTakingLive"):
            raise HTTPException(status_code=403, detail="BazarHaat is currently closed. Please come back in a while.")

        phone = clean_phone(req.get("customerPhone") or req.get("phone") or "")
        if len(phone) != 10:
            raise HTTPException(status_code=400, detail="Please enter a valid 10 digit mobile number")
        order_id = f"BH-{random.randint(100,999)}-{uuid.uuid4().hex[:3].upper()}"
        delivery_otp = str(req.get("otp")) if req.get("otp") else str(random.randint(1000,9999))
        items_list = req.get("items") or req.get("cart") or []
        total = req.get("total") or req.get("grandTotal") or req.get("amount") or 0
        if total == 0 and items_list: total = sum([float(i.get('price',0)) * int(i.get('qty',1) if 'qty' in i else i.get('quantity',1)) for i in items_list])
        vendor_id = req.get("vendor_id") or req.get("vendorId") or MAIN_VENDOR
        if vendor_id == OLD_VENDOR: vendor_id = MAIN_VENDOR
        store_id = str(req.get("store_id") or req.get("storeId") or "").strip()

        if not store_id:
            town_lower = str(req.get("town") or req.get("location") or "").lower().strip()
            if town_lower:
                for sid, s in FIXED_STORES.items():
                    if s["name"].lower() in town_lower or town_lower in s["name"].lower():
                        store_id = sid
                        break
            if not store_id and req.get("pincode"):
                for sid, s in FIXED_STORES.items():
                    if s["pincode"] == str(req.get("pincode")).strip():
                        store_id = sid
                        break
            if not store_id:
                try:
                    c_lat = float(req.get("customer_lat") or req.get("lat") or 0)
                    c_lng = float(req.get("customer_lng") or req.get("lng") or 0)
                    if c_lat and c_lng:
                        best = None
                        best_d = 999999
                        for sid, s in FIXED_STORES.items():
                            d = distance_km(c_lat, c_lng, s["lat"], s["lng"])
                            if d < best_d:
                                best_d = d
                                best = sid
                        if best:
                            store_id = best
                except:
                    pass
            if not store_id:
                store_id = "BH-ST-001"

        if not control_bool(db, f"store_{store_id}"):
            store_name = FIXED_STORES.get(store_id, {}).get("name", store_id)
            raise HTTPException(status_code=403, detail=f"{store_name} store is currently closed. Please order from another store.")

        if store_id in FIXED_STORES:
            vendor_id = FIXED_STORES[store_id].get("vendorId", vendor_id)

        cust = db.query(Customer).filter(Customer.phone == phone).first()
        real_name = req.get("customerName") or req.get("customer_name") or req.get("name") or "Customer"
        if (not real_name or real_name in ["User", "Customer"]) and cust: real_name = cust.name
        full_address = req.get("address") or req.get("customerAddress") or (cust.address if cust else "") or "Hatidhura - 783332"
        fixed_items = [fix_item_image(it, None) for it in (items_list or [])]
        for it in fixed_items:
            if not it.get("vendor_id"): it["vendor_id"] = vendor_id; it["vendorId"] = vendor_id
            if not it.get("store_id") and store_id: it["store_id"] = store_id; it["storeId"] = store_id
        earning = 10.0
        now_dt = datetime.now(timezone.utc)
        now_ist_display = now_dt.astimezone(IST)
        created_at_str = now_ist_display.strftime("%d %b, %I:%M %p")
        eta_str = (now_ist_display + timedelta(minutes=30)).strftime("%I:%M %p")
        new_order = Order(id=order_id, otp=delivery_otp, delivery_otp=delivery_otp, pickup_otp="", store_qr=f"STORE-{order_id}", amount=total, customer=real_name, customer_phone=phone, phone=phone, address=full_address, house_no=req.get("house_no") or "", street=req.get("street") or "", landmark=req.get("landmark") or "", house_color=req.get("house_color") or "", town=req.get("town") or req.get("location") or "Hatidhura", pincode=req.get("pincode") or "783332", customer_lat=float(req.get("customer_lat") or req.get("lat") or 0), customer_lng=float(req.get("customer_lng") or req.get("lng") or 0), status="New", earning=earning, vendor_id=vendor_id, store_id=store_id, items=json.dumps(fixed_items), payment_method="COD", total_items=len(fixed_items), created_at=now_ist(), eta=eta_str)
        db.add(new_order); db.commit()
        return {"success": True, "id": order_id, "order_id": order_id, "delivery_otp": delivery_otp, "total": total, "vendor_id": vendor_id, "store_id": store_id, "created_at": created_at_str, "eta": eta_str}
    except HTTPException: raise
    except Exception as e:
        db.rollback(); print(f"❌ /api/orders Error: {e}"); raise HTTPException(status_code=500, detail=str(e))
    finally: db.close()
@app.get("/api/rider/location/{order_id}")
def get_rider_location(order_id: str):
    db = SessionLocal()
    try:
        loc = db.query(RiderLocation).filter(RiderLocation.order_id == order_id).order_by(RiderLocation.updated_at.desc()).first()
        if not loc: return {"found": False, "order_id": order_id}
        return {"found": True, "order_id": loc.order_id, "rider_id": loc.rider_id, "lat": loc.lat, "lng": loc.lng, "updated_at": _ist_iso(loc.updated_at)}
    finally: db.close()
@app.post("/api/rider/location/update")
def update_rider_location(data: dict):
    db = SessionLocal()
    try:
        rider_id = str(data.get("rider_id") or ""); lat = float(data.get("lat") or 0); lng = float(data.get("lng") or 0); order_id = str(data.get("order_id") or "")
        r = db.query(Rider).filter(Rider.id == rider_id).first()
        if r: r.current_lat = lat; r.current_lng = lng; r.last_location_at = now_ist()
        db.add(RiderLocation(order_id=order_id, rider_id=rider_id, lat=lat, lng=lng, updated_at=now_ist()))
        db.commit(); return {"success": True}
    finally: db.close()
@app.get("/api/vendors")
def get_vendors():
    db = SessionLocal()
    try:
        vs = db.query(Vendor).filter(Vendor.status == "approved").all()
        return [{"id": v.id, "name": v.name, "owner": v.owner, "phone": v.phone, "city": v.city, "address": v.address, "status": v.status, "categories": v.categories, "store_id": v.store_id or "", "storeId": v.store_id or "", "lat": v.lat or 0, "lng": v.lng or 0} for v in vs]
    finally: db.close()
@app.post("/api/vendor/register")
def vendor_register(req: VendorRegisterRequest):
    db = SessionLocal()
    try:
        phone = clean_phone(req.mobile or req.phone or "")
        owner_name = req.ownerName or req.owner or req.name or ""
        store_name = req.storeName or req.store_name or req.name or owner_name or "BazarHaat Store"
        user_id = (req.userId or req.user_id or req.vendorId or req.vendor_id or "").strip().upper()
        store_id = (req.storeId or req.store_id or "").strip()
        pwd = (req.password or "").strip()
        if len(phone) != 10: raise HTTPException(status_code=400, detail="Invalid phone - 10 digit required")
        if not pwd: raise HTTPException(status_code=400, detail=" Password required - Password is empty")
        existing = db.query(Vendor).filter(Vendor.phone == phone).first()
        if existing:
            try: old_list = json.loads(existing.store_ids or "[]")
            except: old_list = []
            if store_id and store_id not in old_list: old_list.append(store_id)
            existing.password = pwd
            existing.store_ids = json.dumps(old_list)
            if store_id and not existing.store_id: existing.store_id = store_id
            if owner_name: existing.owner = owner_name
            db.commit()
            return {"success": True, "vendorId": existing.id, "vendor_id": existing.id, "userId": existing.id, "status": existing.status, "storeIds": old_list, "message": " Password updated - Login with new password"}
        if user_id:
            by_id = db.query(Vendor).filter(Vendor.id == user_id).first()
            if by_id:
                by_id.password = pwd; by_id.phone = phone
                if owner_name: by_id.owner = owner_name
                if store_id: by_id.store_id = store_id
                db.commit()
                return {"success": True, "vendorId": by_id.id, "userId": by_id.id, "status": by_id.status, "message": "Password updated"}
        vendor_id = user_id if user_id else f"VENDOR-{int(time.time())}"
        new_vendor = Vendor(id=vendor_id, name=store_name, owner=owner_name, phone=phone, address=req.address or "", city=req.city or "Hatidhura", categories=",".join(req.categories) if req.categories else "General", status="pending", isOnline=False, isActive=True, orders=0, password=pwd, store_id=store_id, store_ids=json.dumps([store_id] if store_id else []), lat=req.lat or 0, lng=req.lng or 0)
        db.add(new_vendor); db.commit()
        return {"success": True, "vendorId": vendor_id, "vendor_id": vendor_id, "userId": vendor_id, "status": "pending", "storeIds": [store_id] if store_id else [], "message": "Account Created - Pending Approval"}
    except HTTPException as he: raise he
    except Exception as e: db.rollback(); print(f"❌ Vendor register error: {e}"); raise HTTPException(status_code=500, detail=str(e))
    finally: db.close()
@app.post("/api/vendor/login")
def vendor_login(req: VendorLoginRequest):
    db = SessionLocal()
    try:
        uid = (req.userId or req.user_id or req.vendorId or req.userName or "").strip().upper()
        phone = clean_phone(req.mobile or req.phone or ""); pwd = (req.password or "").strip(); v = None
        if uid: v = db.query(Vendor).filter(Vendor.id == uid).first()
        if not v and phone: v = db.query(Vendor).filter(Vendor.phone == phone).first()
        if not v: raise HTTPException(status_code=404, detail="User ID not found - Please create account first")
        if not v.password or v.password.strip() != pwd: raise HTTPException(status_code=401, detail="Wrong Password - Enter the password used at account creation")
        try: store_ids = json.loads(v.store_ids or "[]")
        except: store_ids = []
        if not store_ids and v.store_id: store_ids = [v.store_id]
        return {"success": True, "vendorId": v.id, "vendor_id": v.id, "userId": v.id, "vendor": {"userId": v.id, "vendorId": v.id, "ownerName": v.owner, "owner": v.owner, "name": v.name, "phone": v.phone, "mobile": v.phone, "city": v.city, "address": v.address, "status": v.status}, "store": {"id": v.store_id or "", "storeId": v.store_id or "", "name": v.name, "address": v.address}, "storeIds": store_ids, "store_ids": store_ids, "status": v.status}
    finally: db.close()
@app.get("/api/vendor/reset-password/{vendor_id}/{new_password}")
def vendor_reset_password(vendor_id: str, new_password: str):
    db = SessionLocal()
    try:
        v = db.query(Vendor).filter(Vendor.id == vendor_id.strip().upper()).first()
        if not v: raise HTTPException(status_code=404, detail="Vendor not found")
        v.password = new_password.strip(); db.commit()
        return {"success": True, "vendorId": v.id, "message": f"Password reset done - Login with {new_password}"}
    finally: db.close()
@app.get("/api/vendor/profile/{vendor_id}")
def vendor_profile(vendor_id: str):
    vendor_id = vendor_id.strip(); db = SessionLocal()
    try:
        v = db.query(Vendor).filter(Vendor.id == vendor_id).first()
        if not v: raise HTTPException(status_code=404, detail="Vendor not found")
        try: store_ids = json.loads(v.store_ids or "[]")
        except: store_ids = []
        return {"id": v.id, "vendorId": v.id, "name": v.name, "owner": v.owner, "phone": v.phone, "city": v.city, "address": v.address, "status": v.status, "categories": v.categories, "isOnline": v.isOnline, "isActive": v.isActive, "store_id": v.store_id or "", "storeId": v.store_id or "", "storeIds": store_ids, "lat": v.lat or 0, "lng": v.lng or 0}
    finally: db.close()
@app.post("/api/vendor/approve/{vendor_id}")
@app.get("/api/vendor/approve/{vendor_id}")
def vendor_approve(vendor_id: str):
    vendor_id = vendor_id.strip(); db = SessionLocal()
    try:
        v = db.query(Vendor).filter(Vendor.id == vendor_id).first()
        if not v: raise HTTPException(status_code=404, detail="Vendor not found")
        v.status = "approved"; v.isOnline = True; v.isActive = True; db.commit()
        return {"success": True, "vendorId": vendor_id, "status": "approved"}
    finally: db.close()

@app.get("/api/admin/vendors")
def admin_all_vendors():
    db = SessionLocal()
    try:
        all_v = db.query(Vendor).order_by(Vendor.created_at.desc()).all()
        return [{"id": v.id, "name": v.name, "phone": v.phone, "city": v.city, "status": v.status, "categories": v.categories, "store_id": v.store_id or "", "created_at": _ist_iso(v.created_at)} for v in all_v]
    finally: db.close()
@app.get("/api/products")
def get_products(category: Optional[str] = None, vendor_id: Optional[str] = None, store_id: Optional[str] = None, lat: Optional[float] = None, lng: Optional[float] = None):
    db = SessionLocal()
    try:
        def _cat_filter(q, category):
            if category and category != "All":
                if category.lower() in ["vegetables", "vegetable", "sabzi", "sabji"]:
                    return q.filter(Product.category.ilike("%veget%") | Product.category.ilike("%sabzi%") | Product.category.ilike("%sabji%"))
                else:
                    return q.filter(Product.category.ilike(f"%{category}%"))
            return q

        # Sirf usi Store ka product dikhao, dusre store ka mat dikhao
        q = db.query(Product)
        if vendor_id:     
            if vendor_id == MAIN_VENDOR or vendor_id == OLD_VENDOR:         
                q = q.filter(Product.vendor_id.in_([MAIN_VENDOR, OLD_VENDOR]))    
            else:         
                q = q.filter(Product.vendor_id == vendor_id)
        if store_id: q = q.filter(Product.store_id == store_id)
        q = _cat_filter(q, category)
        result = [product_to_dict(p) for p in q.order_by(Product.id.desc()).limit(1000).all()]
        return result
    finally:
        db.close()
@app.get("/api/vendor/products/{vendor_id}")
def get_vendor_products(vendor_id: str, store_id: Optional[str] = None):
    db = SessionLocal()
    try:
        vendor_id = vendor_id.strip()
        if vendor_id == OLD_VENDOR:
            vendor_id = MAIN_VENDOR

        # FIX 1: Sirf usi vendor ka product
        if vendor_id == MAIN_VENDOR:
            q = db.query(Product).filter(Product.vendor_id.in_([MAIN_VENDOR, OLD_VENDOR]))
        else:
            q = db.query(Product).filter(Product.vendor_id == vendor_id)

        # FIX 2: Sirf usi store ka product
        if store_id and store_id.strip() not in ["", "ALL", "all"]:
            q = q.filter(Product.store_id == store_id.strip())

        p = q.order_by(Product.id.desc()).limit(1000).all()
        return [product_to_dict(x) for x in p]
    finally:
        db.close()
@app.post("/api/vendor/products")
@app.post("/vendor/add-product")
async def vendor_add_product(vendor_id: str = Form("ANAMU7028"), store_id: str = Form(""), storeId: str = Form(""), name: str = Form(None), Product_Name: str = Form(None), price: float = Form(None), sell_price: float = Form(None), original_price: float = Form(0), discount: float = Form(0), discount_percent: float = Form(0), stock: int = Form(100), category: str = Form("General"), offer_text: str = Form(""), description: str = Form(""), image: UploadFile = File(None), image_file: UploadFile = File(None), file: UploadFile = File(None), image_url: str = Form(""), imageUrl: str = Form(""), image_url_text: str = Form(""), base64_image: str = Form(""), image_base64: str = Form("")):
    db = SessionLocal()
    try:
        vendor_id = str(vendor_id or MAIN_VENDOR).strip()
        if vendor_id == OLD_VENDOR: vendor_id = MAIN_VENDOR
        # ✅ FIX 3 - Khali aaye to error, Hatidhura me mat daalo
        final_store_id = str(store_id or storeId or "").strip()
        if not final_store_id:
            raise HTTPException(status_code=400, detail="store_id required - Please select store first")
        final_name = str(name or Product_Name or "Product").strip()
        if final_name in ["None", ""]: final_name = "Product"
        final_category = str(category or "General").strip()
        final_offer = str(offer_text or "").strip()
        final_desc = str(description or "").strip()
        if not final_desc or final_desc == "None": final_desc = f"Fresh {final_name} - Premium Quality from BazarHaat"
        final_price = price
        if final_price is None: final_price = sell_price
        if final_price is None: final_price = 0
        final_price = float(final_price)
        final_discount = float(discount or discount_percent or 0)
        final_image_url = (image_url or imageUrl or image_url_text or "").strip()
        if final_image_url in ["None", "null", "undefined"]: final_image_url = ""
        if final_image_url.startswith("data:image") or (len(final_image_url) > 2000 and "http" not in final_image_url):
            try:
                import base64, io
                b64_tmp = final_image_url.split(",", 1)[1] if "," in final_image_url else final_image_url
                file_bytes = base64.b64decode(b64_tmp)
                filename = f"{uuid.uuid4().hex[:8]}_product.jpg"
                final_image_url = upload_to_firebase(io.BytesIO(file_bytes), filename, folder="bazarhaat_products")
            except Exception as e:
                print(f"❌ image_url Base64 error: {e}"); final_image_url = ""
        upload_file = image or image_file or file
        if upload_file and getattr(upload_file, 'filename', None) and upload_file.filename:
            try:
                safe_name = os.path.basename(upload_file.filename).replace(" ", "_")
                filename = f"{uuid.uuid4().hex[:8]}_{safe_name}"
                final_image_url = upload_to_firebase(upload_file.file, filename, folder="bazarhaat_products")
            except Exception as e:
                print(f"❌ Firebase error: {e}"); raise HTTPException(status_code=500, detail=f" Photo upload failed: {str(e)}")
        b64 = (base64_image or image_base64 or "").strip()
        if not final_image_url and b64 and len(b64) > 100:
            try:
                import base64, io
                if "," in b64: b64 = b64.split(",", 1)[1]
                file_bytes = base64.b64decode(b64)
                filename = f"{uuid.uuid4().hex[:8]}_product.jpg"
                final_image_url = upload_to_firebase(io.BytesIO(file_bytes), filename, folder="bazarhaat_products")
            except Exception as e: print(f"❌ Base64 error: {e}")
        if not final_image_url: print(f"⚠️ WARNING: Product {final_name} is being created without photo")
        if not final_offer and final_discount: final_offer = f"{int(final_discount)}% OFF"
        new_product = Product(name=final_name, price=final_price, original_price=float(original_price or final_price), discount=final_discount, offer_text=final_offer, stock=int(stock), image=final_image_url, category=final_category, vendor_id=vendor_id, description=final_desc, store_id=final_store_id)
        db.add(new_product); db.commit(); db.refresh(new_product)
        print(f"✅ PRODUCT ADDED: {final_name} - {final_price} - {vendor_id} - Store:{final_store_id}")
        return {"success": True, "product_id": new_product.id, "message": "Product Added", "image": final_image_url, "imageUrl": final_image_url, "store_id": final_store_id, "vendor_id": vendor_id}
    except HTTPException as he: raise he
    except Exception as e:
        db.rollback(); import traceback; traceback.print_exc(); print(f"❌ Add product error: {e}"); raise HTTPException(status_code=500, detail=str(e))
    finally: db.close()
@app.delete("/api/vendor/products/{pid}")
def delete_vendor_product(pid: int):
    db = SessionLocal()
    try:
        p = db.query(Product).filter(Product.id == pid).first()
        if not p: raise HTTPException(status_code=404, detail="Product not found")
        db.delete(p); db.commit(); return {"success": True, "deleted": pid}
    finally: db.close()
@app.get("/api/admin/fix-images")
def fix_all_images():
    db = SessionLocal()
    try:
        prods = db.query(Product).all(); fixed = 0
        for p in prods:
            old = p.image or ""; new = fix_old_firebase_url(old)
            if old != new: p.image = new; fixed += 1
        db.commit(); return {"success": True, "fixed": fixed, "total": len(prods)}
    finally: db.close()
@app.put("/api/vendor/products/{pid}")
@app.post("/api/vendor/products/{pid}/update")
@app.post("/api/vendor/products/update")
async def update_vendor_product(pid: int = 0, request: Request = None):
    data = {}
    image_file = None
    try:
        ct = (request.headers.get("content-type") or "")
        if "application/json" in ct:
            data = await request.json() or {}
        else:
            form = await request.form()
            for k, v in form.items():
                # Photo file ko alag rakho, data me mat daalo
                if hasattr(v, "filename"):
                    if k in ["image", "image_file", "file"]:
                        image_file = v
                else:
                    data[k] = v
    except: pass
    db = SessionLocal()
    try:
        if not pid:
            pid = int(data.get("id") or data.get("product_id") or 0)
        p = db.query(Product).filter(Product.id == pid).first()
        if not p:
            raise HTTPException(status_code=404, detail="Product not found")
        if data.get("name"): p.name = str(data.get("name"))
        if data.get("price") not in [None, ""]: p.price = float(data.get("price"))
        if data.get("original_price") not in [None, ""]: p.original_price = float(data.get("original_price"))
        if data.get("stock") not in [None, ""]: p.stock = int(data.get("stock"))
        if data.get("category"): p.category = str(data.get("category"))
        if data.get("description") is not None: p.description = str(data.get("description"))
        if data.get("offer_text") is not None: p.offer_text = str(data.get("offer_text"))
        if data.get("discount") not in [None, ""]: p.discount = float(data.get("discount"))
        img = data.get("image") or data.get("imageUrl") or data.get("image_url") or ""
        if isinstance(img, str) and img: p.image = fix_old_firebase_url(str(img))
        if image_file and getattr(image_file, 'filename', None) and image_file.filename:
            fname = f"{uuid.uuid4().hex[:8]}_{os.path.basename(image_file.filename).replace(' ','_')}"
            p.image = upload_to_firebase(image_file.file, fname, folder="bazarhaat_products")
        db.commit()
        return {"success": True, "product_id": p.id, "message": "Product Updated"}
    finally:
        db.close()
@app.get("/api/vendor/orders/{vendor_id}")
def get_vendor_orders(vendor_id: str, store_id: Optional[str] = None):
    vendor_id = vendor_id.strip()
    if vendor_id == OLD_VENDOR: vendor_id = MAIN_VENDOR
    db = SessionLocal()
    try:
        q = db.query(Order).filter(Order.vendor_id == vendor_id)
        if store_id and store_id.strip() not in ["", "ALL", "all"]:
            q = q.filter(Order.store_id == store_id.strip())
        orders = q.order_by(Order.created_at.desc()).limit(50).all()
        if not orders and vendor_id == MAIN_VENDOR and not store_id:
            orders = db.query(Order).filter(Order.vendor_id == OLD_VENDOR).order_by(Order.created_at.desc()).limit(50).all()
        return [order_to_dict(o, "vendor") for o in orders]
    finally:
        db.close()
@app.get("/api/vendor/stats/{vendor_id}")
def vendor_stats(vendor_id: str, store_id: Optional[str] = None):
    vendor_id = vendor_id.strip()
    if vendor_id == OLD_VENDOR: vendor_id = MAIN_VENDOR
    db = SessionLocal()
    try:
        q = db.query(Order).filter(Order.vendor_id == vendor_id)
        if store_id: q = q.filter(Order.store_id == store_id)
        total_orders = q.count()

        # Product count for this vendor only
        if vendor_id == MAIN_VENDOR:
            pc_q = db.query(Product).filter(Product.vendor_id.in_([MAIN_VENDOR, OLD_VENDOR]))
        else:
            pc_q = db.query(Product).filter(Product.vendor_id == vendor_id)
        if store_id:
            pc_q = pc_q.filter(Product.store_id == store_id)
        pc = pc_q.count()

        new_orders = q.filter(Order.status == "New").count()
        def _sum_with_store(status=None):
            sq = db.query(func.coalesce(func.sum(Order.amount), 0)).filter(Order.vendor_id == vendor_id)
            if store_id: sq = sq.filter(Order.store_id == store_id)
            if status: sq = sq.filter(Order.status == status)
            return sq.scalar() or 0
        total_income = _sum_with_store()
        delivered_income = _sum_with_store("Delivered")
        today_start = (datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).replace(tzinfo=None))
        today_orders = q.filter(Order.created_at >= today_start).count()
        today_income_q = db.query(func.coalesce(func.sum(Order.amount), 0)).filter(Order.vendor_id == vendor_id, Order.created_at >= today_start)
        if store_id: today_income_q = today_income_q.filter(Order.store_id == store_id)
        today_income = today_income_q.scalar() or 0
        return {"product_count": int(pc), "total_orders": int(total_orders), "new_orders": int(new_orders), "pending_orders": int(new_orders), "today_income": float(today_income), "today_orders": int(today_orders), "total_income": float(total_income), "earnings": float(delivered_income), "vendor_id": vendor_id, "rating": 4.8}
    finally: db.close()
@app.post("/api/vendor/orders/{order_id}/accept")
def vendor_accept_order(order_id: str):
    order_id = order_id.strip(); db = SessionLocal()
    try:
        # FIX 1: Admin ne Vendor App band kiya hai to Accept nahi hoga
        if not control_bool(db, "isVendorAppLive"):
            raise HTTPException(status_code=403, detail="Vendor App is closed by Admin")

        o = db.query(Order).filter(Order.id == order_id).first()
        if not o: raise HTTPException(status_code=404, detail="Order not found")

        # FIX 2: Admin ne ye dukaan band ki hai to is dukaan ka order Accept nahi hoga
        if o.store_id and not control_bool(db, f"store_{o.store_id}"):
            store_name = FIXED_STORES.get(o.store_id, {}).get("name", o.store_id)
            raise HTTPException(status_code=403, detail=f"{store_name} store is currently closed")

        if o.status in ["Rejected_by_Vendor", "Cancelled", "Delivered"]:
            raise HTTPException(status_code=400, detail=f"Order is {o.status} - Cannot accept")

        # Pehle se Accept hai to wahi OTP wapas do, naya mat banao
        if o.status in ["Accepted_by_Vendor", "ReadyForPickup", "Accepted_by_Rider", "Picked_by_Rider", "OutForDelivery"] and o.pickup_otp:
            return {"success": True, "order_id": order_id, "status": o.status, "pickup_otp": o.pickup_otp}

        # FIX 3: Sirf New / Preparing wala order hi Accept hoga
        if o.status not in ["New", "Preparing"]:
            raise HTTPException(status_code=400, detail=f" Order is now {o.status} - Cannot accept")

        # OTP pehle se bana hai to wahi rakho, rider ko purana wala pata hoga
        pickup_otp = o.pickup_otp or str(random.randint(1000,9999))
        o.status = "Accepted_by_Vendor"; o.pickup_otp = pickup_otp; db.commit()
        return {"success": True, "order_id": order_id, "status": "Accepted_by_Vendor", "pickup_otp": pickup_otp, "message": f"Sent to Rider - Pickup OTP {pickup_otp}"}
    except HTTPException: raise
    except Exception as e: db.rollback(); print(f"❌ Accept error: {e}"); raise HTTPException(status_code=500, detail=str(e))
    finally: db.close()
@app.post("/api/vendor/orders/{order_id}/status")
def vendor_update_status(order_id: str, data: dict):
    db = SessionLocal()
    try:
        if not control_bool(db, "isVendorAppLive"):
            raise HTTPException(status_code=403, detail="Vendor App is closed by Admin")

        o = db.query(Order).filter(Order.id == order_id).first()
        if not o: raise HTTPException(status_code=404, detail="Order not found")

        if o.store_id and not control_bool(db, f"store_{o.store_id}"):
            store_name = FIXED_STORES.get(o.store_id, {}).get("name", o.store_id)
            raise HTTPException(status_code=403, detail=f"{store_name} store is currently closed")

        ns = data.get("status") or data.get("new_status") or ""
        if ns in ["Preparing","Accepted","Accepted_by_Vendor","ReadyForPickup","Rejected_by_Vendor"]:
            if ns in ["Accepted", "Accepted_by_Vendor"] and not o.pickup_otp:
                o.pickup_otp = str(random.randint(1000,9999))
            o.status = ns; db.commit()
            return {"success": True, "order_id": order_id, "status": ns, "pickup_otp": o.pickup_otp or ""}
        raise HTTPException(status_code=400, detail="Invalid status")
    finally: db.close()
@app.post("/api/vendor/orders/{order_id}/reject")
def vendor_reject_order(order_id: str):
    order_id = order_id.strip(); db = SessionLocal()
    try:
        o = db.query(Order).filter(Order.id == order_id).first()
        if not o: raise HTTPException(status_code=404, detail="Order not found")
        if o.status in ["Delivered", "Picked_by_Rider", "OutForDelivery", "Accepted_by_Rider", "Rejected_by_Vendor", "Cancelled"]:
            raise HTTPException(status_code=400, detail=f"Order is {o.status} - Cannot reject")
        o.status = "Rejected_by_Vendor"; db.commit()
        return {"success": True, "order_id": order_id, "status": "Rejected_by_Vendor"}
    except HTTPException: raise
    except Exception as e: db.rollback(); print(f"❌ Reject error: {e}"); raise HTTPException(status_code=500, detail=str(e))
    finally: db.close()
@app.post("/api/vendor/orders/{order_id}/call")
def vendor_masked_call(order_id: str):
    order_id = order_id.strip(); db = SessionLocal()
    try:
        o = db.query(Order).filter(Order.id == order_id).first()
        if not o: raise HTTPException(status_code=404, detail="Order not found")
        real_phone = o.customer_phone or o.phone or ""
        masked = real_phone[:5] + "XXXXX" if len(real_phone) >= 10 else real_phone
        return {"success": True, "order_id": order_id, "maskedNumber": masked, "message": "Call connecting..."}
    finally: db.close()
@app.get("/api/rider/orders")
@app.get("/api/orders")
def get_rider_available_orders(store_id: Optional[str] = None, show_all: Optional[str] = None, rider_id: Optional[str] = None):
    db = SessionLocal()
    try:
        if not control_bool(db, "isRiderAppLive"):
            return []

        # Sirf pichhle 2 din ka pending order, Monday wala hisaab hata diya
        since = now_ist() - timedelta(days=2)

        q = db.query(Order).filter(
            Order.status.in_(["Accepted_by_Vendor", "ReadyForPickup", "Assigned"]),
            Order.created_at >= since
        )
        if store_id and show_all != "1" and store_id.strip() not in ["", "ALL", "all"]:
            q = q.filter(Order.store_id == store_id.strip())

        orders = q.order_by(Order.created_at.desc().nullslast()).limit(100).all()

        # Band dukaan ka order mat dikhao - ek baar me sab check
        closed_stores = {
            r.key.replace("store_", "")
            for r in db.query(Setting).filter(Setting.key.like("store_%"), Setting.value != "true").all()
        }
        orders = [o for o in orders if o.store_id not in closed_stores]

        if rider_id:
            rider_id = rider_id.strip()
            # Dusre rider ka order aur mera reject kiya order mat dikhao
            orders = [
                o for o in orders
                if (not o.rider_id or o.rider_id == rider_id)
                and rider_id not in (o.rejected_by or "").split(",")
            ]
            # Mera liya hua order bhi dikhao
            my_orders = db.query(Order).filter(
                Order.rider_id == rider_id,
                Order.status.in_(["Accepted_by_Rider", "Picked_by_Rider"]),
                Order.created_at >= since
            ).all()
            seen = {o.id for o in orders}
            orders += [o for o in my_orders if o.id not in seen]

        orders = sorted(orders, key=lambda x: x.created_at or datetime.min, reverse=True)

        # "rider" likhne se OTP chhup jayega
        return [order_to_dict(o, "rider") for o in orders]
    finally:
        db.close()
# ===== ACCEPT - YE WALA MAT BHULNA, YAHI MISSING THA =====
@app.post("/api/rider/orders/{order_id}/accept")
def rider_accept_order(order_id: str, data: dict = None, rider_id: Optional[str] = None):
    db = SessionLocal()
    try:
        data = data or {}

        if not control_bool(db, "isRiderAppLive"):
            raise HTTPException(status_code=403, detail=" Rider App is closed by Admin")

        o = db.query(Order).filter(Order.id == order_id).first()
        if not o: raise HTTPException(status_code=404, detail="Order not found")

        if o.store_id and not control_bool(db, f"store_{o.store_id}"):
            store_name = FIXED_STORES.get(o.store_id, {}).get("name", o.store_id)
            raise HTTPException(status_code=403, detail=f"{store_name} store is currently closed")

        if o.status not in ["Accepted_by_Vendor","ReadyForPickup","Assigned"]:
            raise HTTPException(status_code=400, detail=f"Order is now {o.status} - Vendor must accept first")

        rid = (data.get("rider_id") or data.get("riderId") or rider_id or "").strip()
        if not rid: raise HTTPException(status_code=400, detail="rider_id required")
        if o.rider_id and o.rider_id != rid: raise HTTPException(status_code=400, detail="This order is taken by another Rider")
        o.status = "Accepted_by_Rider"; o.rider_id = rid; db.commit()
        return {"success": True, "order_id": order_id, "status": "Accepted_by_Rider"}
    finally:
        db.close()
@app.post("/api/rider/orders/{order_id}/reject")
def rider_reject_order(order_id: str, data: dict = None):
    db = SessionLocal()
    try:
        data = data or {}
        o = db.query(Order).filter(Order.id == order_id).first()
        if not o: raise HTTPException(status_code=404, detail="Order not found")
        if o.status in ["Delivered", "Picked_by_Rider"]:
            raise HTTPException(status_code=400, detail=f"Order is {o.status} - Cannot reject")
        rid = str(data.get("rider_id") or data.get("riderId") or "").strip()
        if not rid: raise HTTPException(status_code=400, detail="rider_id required")
        old = getattr(o, "rejected_by", "") or ""
        lst = [x for x in old.split(",") if x]
        if rid not in lst:
            lst.append(rid)
        o.rejected_by = ",".join(lst)
        if o.rider_id == rid:
            o.rider_id = None
            o.status = "Accepted_by_Vendor"
        db.commit()
        return {"success": True, "order_id": order_id, "message": "Rejected - Will go to another rider"}
    finally:
        db.close()
# --- RIDER DELIVER / VERIFY - Earning Rs 10 FIX ke saath ---
@app.post("/api/rider/orders/{order_id}/deliver")
def rider_deliver_order(order_id: str, data: dict = None):
    db = SessionLocal()
    try:
        data = data or {}
        o = db.query(Order).filter(Order.id == order_id).first()
        if not o: raise HTTPException(status_code=404, detail="Order not found")
        if o.status == "Delivered": return {"success": True, "message": " Already Delivered"}
        if o.status != "Picked_by_Rider": raise HTTPException(status_code=400, detail="Please pickup first!")

        rider_id = str(data.get("rider_id") or data.get("riderId") or "").strip()
        if o.rider_id and rider_id and o.rider_id != rider_id:
            raise HTTPException(status_code=400, detail="This order belongs to another Rider")

        entered = str(data.get("delivery_otp") or data.get("deliveryOtp") or data.get("otp") or data.get("code") or "").strip()
        real = str(o.delivery_otp or o.otp or "").strip()
        if entered != real: raise HTTPException(status_code=400, detail="Wrong Delivery OTP - Take correct OTP from Customer")

        o.status = "Delivered"
        if rider_id and not o.rider_id:
            o.rider_id = rider_id

        # FIX: Earning yahi milega, kyunki App yahi API dabata hai
        r = db.query(Rider).filter(Rider.id == (o.rider_id or rider_id)).first()
        if r:
            r.earning = float(r.earning or 0) + 10.0
            r.total_deliveries = int(r.total_deliveries or 0) + 1

        db.commit()
        return {"success": True, "status": "Delivered", "earning_added": 10}
    finally:
        db.close()
@app.get("/api/riders")
def get_all_riders_alias():
    db = SessionLocal()
    try:
        rs = db.query(Rider).all()
        return [{"id": r.id, "name": r.name, "phone": r.phone, "is_verified": r.is_verified, "bike_number": r.bike_number, "earning": r.earning, "photo_url": r.photo_url or "", "current_lat": r.current_lat or 0, "current_lng": r.current_lng or 0} for r in rs]
    finally: db.close()
@app.get("/api/rider/all")
def get_rider_all(): return get_all_riders_alias()
@app.get("/api/admin/riders")
def admin_get_all_riders(): return get_all_riders_alias()

@app.post("/api/admin/riders/{rider_id}/verify")
def admin_verify_rider_by_id(rider_id: str):
    db = SessionLocal()
    try:
        r = db.query(Rider).filter(Rider.id == rider_id).first()
        if not r: raise HTTPException(status_code=404, detail="Rider not found")
        r.is_verified = True; db.commit(); return {"success": True, "rider_id": rider_id, "is_verified": True}
    finally: db.close()
@app.post("/api/rider/verify/{rider_id}")
def rider_verify_path(rider_id: str):
    db = SessionLocal()
    try:
        r = db.query(Rider).filter(Rider.id == rider_id).first()
        if not r: r = db.query(Rider).filter(Rider.phone == rider_id).first()
        if not r: raise HTTPException(status_code=404, detail="Rider not found")
        r.is_verified = True; db.commit(); return {"success": True, "rider_id": r.id, "is_verified": True}
    finally: db.close()
@app.post("/api/riders/{rider_id}/verify")
def riders_verify_alias(rider_id: str): return rider_verify_path(rider_id)

@app.post("/api/admin/approve-rider")
def admin_approve_rider(req: ApproveRiderRequest):
    fid = req.rider_id or req.id
    if not fid: raise HTTPException(status_code=400, detail="rider_id required")
    db = SessionLocal()
    try:
        r = db.query(Rider).filter(Rider.id == fid).first()
        if not r: r = db.query(Rider).filter(Rider.phone == fid).first()
        if not r: raise HTTPException(status_code=404, detail="Rider not found")
        r.is_verified = True; db.commit(); return {"success": True, "rider_id": fid, "is_verified": True}
    finally: db.close()
@app.post("/api/rider/approve")
def rider_approve_body(req: ApproveRiderRequest): return admin_approve_rider(req)

@app.post("/api/rider/reject/{rider_id}")
def rider_reject(rider_id: str):
    db = SessionLocal()
    try:
        r = db.query(Rider).filter(Rider.id == rider_id).first()
        if not r: raise HTTPException(status_code=404, detail="Rider not found")
        r.is_verified = False; db.commit(); return {"success": True, "rejected": True}
    finally: db.close()

@app.get("/api/settings")
def get_settings_api():
    db = SessionLocal()
    try:
        rows = db.query(Setting).all(); d = {r.key: (r.value == "true") for r in rows}
        return {
            "isUserAppLive": d.get("isUserAppLive", True),
            "isVendorAppLive": d.get("isVendorAppLive", True),
            "isRiderAppLive": d.get("isRiderAppLive", True),
            "isMainWebsiteLive": d.get("isMainWebsiteLive", True),
            "isOrderTakingLive": d.get("isOrderTakingLive", True),
            "isAppLive": d.get("isAppLive", True)
        }
    finally: db.close()

@app.post("/api/settings")
def update_settings_api(data: dict = None):
    data = data or {}
    db = SessionLocal()
    try:
        for k, v in data.items():
            val = "true" if v in [True, "true", 1, "1", "True"] else "false"
            row = db.query(Setting).filter(Setting.key == k).first()
            if row: row.value = val
            else: db.add(Setting(key=k, value=val))
        db.commit(); return {"success": True}
    finally: db.close()

@app.get("/api/admin/orders")
def admin_orders():
    db = SessionLocal()
    try:
        orders = db.query(Order).order_by(Order.created_at.desc()).limit(100).all()
        return [order_to_dict(o) for o in orders]
    finally: db.close()

@app.get("/api/admin/payouts")
def admin_payouts():
    db = SessionLocal()
    try:
        ps = db.query(Payout).order_by(Payout.created_at.desc()).limit(100).all()
        return [{"id": p.id, "rider_id": p.rider_id, "amount": p.amount, "method": p.method, "upi_id": p.upi_id, "bank_account": p.bank_account, "status": p.status} for p in ps]
    finally: db.close()

@app.post("/api/admin/payouts/{payout_id}/approve")
def admin_payout_approve(payout_id: str):
    db = SessionLocal()
    try:
        p = db.query(Payout).filter(Payout.id == payout_id).first()
        if not p: raise HTTPException(status_code=404, detail="Payout not found")
        if p.status == "Paid": return {"success": True, "payout_id": payout_id, "status": "Paid", "message": "Already Paid"}
        p.status = "Paid"
        r = db.query(Rider).filter(Rider.id == p.rider_id).first()
        if r: r.earning = max(0, (r.earning or 0) - (p.amount or 0))
        db.commit(); return {"success": True, "payout_id": payout_id, "status": "Paid"}
    finally: db.close()

@app.get("/api/admin/complaints")
def admin_complaints(): return []
@app.post("/api/admin/complaints/resolve/{cid}")
def admin_complaint_resolve(cid: str): return {"success": True, "id": cid}

@app.get("/api/rider/payouts/{rider_id}")
def get_payouts(rider_id: str):
    db = SessionLocal()
    try:
        ps = db.query(Payout).filter(Payout.rider_id == rider_id).all()
        return [{"id": p.id, "rider_id": p.rider_id, "amount": p.amount, "method": p.method, "status": p.status} for p in ps]
    finally: db.close()

@app.post("/api/rider/payout/request")
def request_payout(data: dict = None):
    data = data or {}
    db = SessionLocal()
    try:
        new_id = f"PAYOUT-{uuid.uuid4().hex[:6].upper()}"
        try: amt = float(data.get("amount") or 0)
        except: amt = 0
        if amt <= 0: raise HTTPException(status_code=400, detail=" Enter correct amount")
        if not data.get("rider_id"): raise HTTPException(status_code=400, detail="rider_id required")
        r = db.query(Rider).filter(Rider.id == data.get("rider_id")).first()
        if r and amt > float(r.earning or 0): raise HTTPException(status_code=400, detail=f"Cannot take more than earning - Earning: {r.earning}")
        payout = Payout(id=new_id, rider_id=data.get("rider_id"), amount=amt, method=data.get("method"), upi_id=data.get("upi_id"), bank_account=data.get("bank_account"), ifsc=data.get("ifsc"), status="Processing")
        db.add(payout); db.commit(); return {"success": True, "payout_id": new_id}
    finally: db.close()

@app.post("/api/rider/register")
async def register_rider(request: Request):
    db = SessionLocal()
    try:
        form = await request.form()
        def f(*keys):
            for k in keys:
                v = form.get(k)
                if v is not None and not hasattr(v, "filename"):
                    s = str(v).strip()
                    if s and s != "null":
                        return s
            return ""
        def file_of(*keys):
            for k in keys:
                v = form.get(k)
                if v is not None and hasattr(v, "filename") and v.filename:
                    return v
            return None

        phone = clean_phone(f("phone", "mobile", "phone_number"))
        rider_id = f("rider_id", "riderId", "user_id", "userId", "id").upper()
        if not rider_id and phone:
            rider_id = f"RIDER-{phone}"
        name = f("name", "rider_name", "full_name")
        bike = f("bike_number", "bikeNumber", "vehicle_number", "vehicle", "rc_number")

        if len(phone) != 10:
            raise HTTPException(status_code=400, detail="Enter valid 10 digit mobile number")
        if not name:
            raise HTTPException(status_code=400, detail="Enter name")

        # FIX 1: ID se nahi mila to phone se dekho, duplicate crash nahi hoga
        rider = db.query(Rider).filter(Rider.id == rider_id).first()
        if not rider:
            rider = db.query(Rider).filter(Rider.phone == phone).first()
        if not rider:
            rider = Rider(id=rider_id, phone=phone, earning=0, is_verified=False)
            db.add(rider)

        rider.name = name
        rider.phone = phone
        if bike:
            rider.vehicle = bike
            rider.bike_number = bike
        if f("bank_account", "account_number"):
            rider.bank_account = f("bank_account", "account_number")
        if f("ifsc", "ifsc_code"):
            rider.ifsc = f("ifsc", "ifsc_code")
        if f("upi", "upi_id"):
            rider.upi = f("upi", "upi_id")

        # FIX 2: Photo fail ho to register mat roko
        def up(file, prefix):
            try:
                fname = f"{prefix}_{rider.id}_{uuid.uuid4().hex[:6]}_{os.path.basename(file.filename).replace(' ','_')}"
                return upload_to_firebase(file.file, fname, folder="bazarhaat_riders")
            except Exception as e:
                print(f"⚠️ Rider photo upload fail {prefix}: {e}")
                return ""
        photo = file_of("photo", "profile_photo", "image", "rider_photo")
        rc = file_of("rc", "rc_photo", "rc_image")
        lic = file_of("license", "licence", "license_photo", "driving_license")
        aad = file_of("aadhaar", "aadhar", "aadhaar_photo", "aadhar_photo")
        if photo: rider.photo_url = up(photo, "photo") or rider.photo_url
        if rc: rider.rc_url = up(rc, "rc") or rider.rc_url
        if lic: rider.license_url = up(lic, "license") or rider.license_url
        if aad: rider.aadhaar_url = up(aad, "aadhaar") or rider.aadhaar_url

        db.commit(); db.refresh(rider)
        return {"success": True, "status": "success", "rider_id": rider.id,
                "profile": {"rider_id": rider.id, "name": rider.name, "phone": rider.phone,
                            "bike_number": rider.bike_number, "is_verified": rider.is_verified,
                            "photo_url": rider.photo_url or ""}}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        print(f"❌ Rider register error: {e}")
        raise HTTPException(status_code=500, detail=f"Register failed: {e}")
    finally:
        db.close()

@app.post("/api/rider/verify-pickup")
def verify_pickup(data: dict = None):
    data = data or {}
    db = SessionLocal()
    try:
        order_id = str(data.get("order_id") or data.get("orderId") or data.get("id") or "").strip()
        entered = str(data.get("pickup_otp") or data.get("pickupOtp") or data.get("otp") or "").strip()
        rider_id = str(data.get("rider_id") or data.get("riderId") or "").strip()
        if not order_id or not entered: return {"success": False, "message": "order_id and pickup_otp required"}
        o = db.query(Order).filter(Order.id == order_id).first()
        if not o: return {"success": False, "message": "Order not found"}
        if o.status == "Picked_by_Rider": return {"success": True, "order_id": order_id, "status": "Picked_by_Rider", "message": "Already picked up"}
        if o.status == "Delivered": return {"success": False, "message": "This order is already Delivered"}
        if o.status not in ["Accepted_by_Vendor","ReadyForPickup","Accepted_by_Rider","Assigned"]: return {"success": False, "message": f"Order is now {o.status} - Vendor must accept first"}
        if o.rider_id and rider_id and o.rider_id != rider_id: return {"success": False, "message": "This order belongs to another Rider"}
        if not o.pickup_otp: return {"success": False, "message": "Vendor has not accepted yet - Pickup OTP not created"}
        if entered != str(o.pickup_otp).strip(): return {"success": False, "message": "Wrong Pickup OTP - Take correct OTP from Vendor"}
        o.status = "Picked_by_Rider"
        if rider_id: o.rider_id = rider_id
        db.commit()
        try: items_list = json.loads(o.items) if o.items else []
        except Exception: items_list = []
        return {"success": True, "order_id": order_id, "status": "Picked_by_Rider", "message": "Pickup Done!", "items": items_list, "customer": o.customer, "address": o.address, "amount": o.amount}
    except Exception as e:
        db.rollback(); return {"success": False, "message": str(e)}
    finally: db.close()
@app.post("/api/rider/verify-otp")
def verify_delivery_otp(data: dict = None):
    data = data or {}
    order_id = str(data.get("order_id") or data.get("orderId") or data.get("id") or "").strip()
    entered = str(data.get("otp") or data.get("delivery_otp") or data.get("deliveryOtp") or data.get("code") or "").strip()
    if not order_id or not entered:
        return {"success": False, "message": "order_id and otp required"}
    try:
        # FIX: Earning yahan nahi, sirf deliver wale me milega
        result = rider_deliver_order(order_id, data)
        return {"success": True, "order_id": order_id, "status": "Delivered", "message": "Delivered!"}
    except HTTPException as e:
        return {"success": False, "message": e.detail}
    except Exception as e:
        return {"success": False, "message": str(e)}
@app.get("/api/admin/migrate-vendor/{old_id}/{new_id}")
def migrate_vendor(old_id: str, new_id: str):
    db = SessionLocal()
    try:
        if old_id.strip() == new_id.strip(): return {"success": False, "error": "old_id and new_id are same - enter different"}
        orders = db.query(Order).filter(Order.vendor_id == old_id).all()
        for o in orders:
            o.vendor_id = new_id
            try:
                items = json.loads(o.items) if o.items else []
                changed = False
                for it in items:
                    if isinstance(it, dict) and str(it.get("vendor_id") or it.get("vendorId") or "") == old_id:
                        it["vendor_id"] = new_id; it["vendorId"] = new_id; changed = True
                if changed: o.items = json.dumps(items)
            except: pass
        prods = db.query(Product).filter(Product.vendor_id == old_id).all()
        v_new = db.query(Vendor).filter(Vendor.id == new_id).first()
        for p in prods:
            p.vendor_id = new_id
            if not p.store_id and v_new and v_new.store_id: p.store_id = v_new.store_id
        old_v = db.query(Vendor).filter(Vendor.id == old_id).first(); new_v = v_new
        if old_v and not new_v:
            new_vendor = Vendor(id=new_id, name=old_v.name, owner=old_v.owner, phone=old_v.phone, address=old_v.address, city=old_v.city, categories=old_v.categories, status="approved", isOnline=True, isActive=True, orders=old_v.orders or 0, password=old_v.password, store_id=old_v.store_id, store_ids=old_v.store_ids or "[]", lat=old_v.lat or 0, lng=old_v.lng or 0)
            db.add(new_vendor)
        elif new_v: new_v.status = "approved"; new_v.isOnline = True; new_v.isActive = True
        db.commit(); return {"success": True, "message": f"{len(orders)} Orders + {len(prods)} Products transferred", "orders": len(orders), "products": len(prods), "old_id": old_id, "new_id": new_id}
    except Exception as e: db.rollback(); return {"success": False, "error": str(e)}
    finally: db.close()

@app.get("/api/admin/migrate-to-anamu")
def migrate_to_anamu(): return migrate_vendor(OLD_VENDOR, MAIN_VENDOR)

@app.get("/api/admin/remove-sabzi-image")
def remove_sabzi_image():
    db = SessionLocal()
    try:
        all_p = db.query(Product).all(); fixed = 0
        for p in all_p:
            img = (p.image or "")
            if "1542838132" in img: p.image = ""; fixed += 1
        all_o = db.query(Order).all(); fixed_orders = 0
        for o in all_o:
            try: items = json.loads(o.items) if o.items else []
            except: continue
            changed = False
            for it in items:
                if isinstance(it, dict):
                    for k in ["image","imageUrl","image_url","img","photo"]:
                        if k in it and "1542838132" in str(it[k]):
                            it[k] = ""; changed = True
            if changed: o.items = json.dumps(items); fixed_orders += 1
        db.commit(); return {"success": True, "message": f" Done! Vegetable photo removed from {fixed} Products + {fixed_orders} Orders", "fixed": fixed, "fixed_orders": fixed_orders}
    finally: db.close()
@app.get("/api/customer/my-orders/{phone}")
@app.get("/api/customer/orders/{phone}")
def get_customer_orders(phone: str):
    db = SessionLocal()
    try:
        clean = clean_phone(phone)
        orders = db.query(Order).filter(Order.customer_phone == clean).order_by(Order.created_at.desc()).limit(100).all()
        if not orders:
            orders = db.query(Order).filter(Order.phone == clean).order_by(Order.created_at.desc()).limit(100).all()
        return [order_to_dict(o, "customer") for o in orders]
    finally:
        db.close()
@app.get("/api/orders/{order_id}")
def get_order_by_id(order_id: str):
    db = SessionLocal()
    try:
        o = db.query(Order).filter(Order.id == order_id).first()
        if not o: raise HTTPException(status_code=404, detail="Order not found")
        return order_to_dict(o)
    finally:
        db.close()

@app.get("/api/rider/orders/{rider_id}")
def get_rider_my_orders(rider_id: str):
    db = SessionLocal()
    try:
        if not control_bool(db, "isRiderAppLive"):
            return []
        orders = db.query(Order).filter(Order.rider_id == rider_id).order_by(Order.created_at.desc()).limit(50).all()
        return [order_to_dict(o) for o in orders]
    finally:
        db.close()
@app.get("/api/admin/restore-products-from-orders")
def restore_products_from_orders():
    db = SessionLocal()
    try:
        # 1. Jo product abhi bache hai, unke naam nikal lo - taaki double na ho
        existing = {p.name.strip().lower() for p in db.query(Product).all() if p.name}
        
        # 2. Saare orders se items nikalo
        orders = db.query(Order).all()
        restored = 0
        skipped = 0
        
        for o in orders:
            try:
                items = json.loads(o.items) if o.items else []
            except:
                continue
            for it in items:
                if not isinstance(it, dict):
                    continue
                name = str(it.get("name") or "").strip()
                if not name or name.lower() in existing:
                    skipped += 1
                    continue
                # Ye product delete ho gaya tha, ab dobara banao
                img = it.get("image") or it.get("imageUrl") or ""
                price = float(it.get("price") or 0)
                vendor = str(it.get("vendor_id") or it.get("vendorId") or "ANAMU7028")
                store = str(it.get("store_id") or it.get("storeId") or "BH-ST-001")
                category = str(it.get("category") or "General")
                
                new_p = Product(
                    name=name, price=price,
                    original_price=price,
                    stock=100, image=img,
                    category=category,
                    vendor_id=vendor,
                    description=f"Fresh {name} - Premium Quality from BazarHaat",
                    store_id=store
                )
                db.add(new_p)
                existing.add(name.lower())
                restored += 1
        db.commit()
        return {"success": True, "restored": restored, "message": f" Done! {restored} products restored"}
    finally:
        db.close()
# ===== APP JO MANGTA HAI, WO API - BACKEND FAIL FIX =====
@app.post("/api/rider/deliver")
@app.post("/api/rider/complete-order")
def rider_deliver_alias(data: dict = None):
    data = data or {}
    order_id = str(data.get("order_id") or data.get("orderId") or "").strip()
    if not order_id:
        return {"success": False, "message": "order_id required"}
    try:
        return rider_deliver_order(order_id, data)
    except HTTPException as e:
        return {"success": False, "message": e.detail}

@app.post("/api/rider/collect-cash")
@app.post("/api/rider/collect")
def rider_collect_cash(data: dict = None):
    data = data or {}
    order_id = str(data.get("order_id") or data.get("orderId") or "").strip()
    db = SessionLocal()
    try:
        o = db.query(Order).filter(Order.id == order_id).first()
        if not o:
            return {"success": False, "message": "Order not found"}
        return {"success": True, "order_id": order_id, "amount": data.get("amount") or o.amount}
    finally:
        db.close()

@app.post("/api/rider/status")
@app.get("/api/rider/status")
def rider_status(data: dict = None):
    db = SessionLocal()
    try:
        live = control_bool(db, "isRiderAppLive")
        return {"success": live, "isRiderAppLive": live, "is_live": live,
                "message": "" if live else " Rider App is closed by Admin"}
    finally:
        db.close()

# ===== ADMIN CONTROL ROOM =====
CONTROL_DEFAULTS = {
    "isUserAppLive": "true",
    "isVendorAppLive": "true",
    "isRiderAppLive": "true",
    "isMainWebsiteLive": "true",
    "isOrderTakingLive": "true",
    "commissionPerOrder": "15",
    "deliveryCharge": "20",
    "riderEarningPerOrder": "10",
    "minOrderAmount": "0",
    "closedMessage": " BazarHaat is currently closed. Please come back in a while.",
}

def get_control(db):
    rows = db.query(Setting).all()
    d = {r.key: r.value for r in rows}
    out = {}
    for k, v in CONTROL_DEFAULTS.items():
        out[k] = d.get(k, v)
    for k, v in d.items():
        if k.startswith("store_"):
            out[k] = v
    return out

def control_bool(db, key):
    row = db.query(Setting).filter(Setting.key == key).first()
    if not row:
        return CONTROL_DEFAULTS.get(key, "true") == "true"
    return row.value == "true"

@app.get("/api/admin/control")
@app.get("/api/control")
def admin_control_get():
    db = SessionLocal()
    try:
        c = get_control(db)
        return {
            "isUserAppLive": c["isUserAppLive"] == "true",
            "isVendorAppLive": c["isVendorAppLive"] == "true",
            "isRiderAppLive": c["isRiderAppLive"] == "true",
            "isMainWebsiteLive": c["isMainWebsiteLive"] == "true",
            "isOrderTakingLive": c["isOrderTakingLive"] == "true",
            "commissionPerOrder": int(float(c["commissionPerOrder"])),
            "deliveryCharge": int(float(c["deliveryCharge"])),
            "riderEarningPerOrder": int(float(c["riderEarningPerOrder"])),
            "minOrderAmount": int(float(c["minOrderAmount"])),
            "closedMessage": c["closedMessage"],
            "stores": {sid: c.get(f"store_{sid}", "true") == "true" for sid in FIXED_STORES},
        }
    finally: db.close()

@app.post("/api/admin/control")
def admin_control_set(data: dict = None):
    data = data or {}
    db = SessionLocal()
    try:
        for k, v in data.items():
            if k == "stores" and isinstance(v, dict):
                for sid, on in v.items():
                    key = f"store_{sid}"
                    val = "true" if on in [True, "true", 1, "1"] else "false"
                    row = db.query(Setting).filter(Setting.key == key).first()
                    if row: row.value = val
                    else: db.add(Setting(key=key, value=val))
                continue
            if k not in CONTROL_DEFAULTS:
                continue
            if isinstance(v, bool):
                val = "true" if v else "false"
            else:
                val = str(v)
            row = db.query(Setting).filter(Setting.key == k).first()
            if row: row.value = val
            else: db.add(Setting(key=k, value=val))
        db.commit()
        return {"success": True, "control": admin_control_get()}
    finally: db.close()

# Vendor approve / reject / block - Admin se
@app.post("/api/admin/vendor/{vendor_id}/approve")
def admin_vendor_approve(vendor_id: str):
    db = SessionLocal()
    try:
        v = db.query(Vendor).filter(Vendor.id == vendor_id.strip().upper()).first()
        if not v: raise HTTPException(status_code=404, detail="Vendor not found")
        v.status = "approved"; v.isOnline = True; v.isActive = True; db.commit()
        return {"success": True, "vendor_id": v.id, "status": "approved"}
    finally: db.close()

@app.post("/api/admin/vendor/{vendor_id}/reject")
@app.post("/api/admin/vendor/{vendor_id}/block")
def admin_vendor_block(vendor_id: str):
    db = SessionLocal()
    try:
        v = db.query(Vendor).filter(Vendor.id == vendor_id.strip().upper()).first()
        if not v: raise HTTPException(status_code=404, detail="Vendor not found")
        v.status = "blocked"; v.isOnline = False; v.isActive = False; db.commit()
        return {"success": True, "vendor_id": v.id, "status": "blocked"}
    finally: db.close()

# Dukaan ON / OFF - Admin se
@app.post("/api/admin/store/{store_id}/on")
@app.post("/api/admin/store/{store_id}/off")
def admin_store_on_off(store_id: str, request: Request):
    on = request.url.path.endswith("/on")
    db = SessionLocal()
    try:
        key = f"store_{store_id}"
        row = db.query(Setting).filter(Setting.key == key).first()
        if row: row.value = "true" if on else "false"
        else: db.add(Setting(key=key, value="true" if on else "false"))
        db.commit()
        return {"success": True, "store_id": store_id, "is_live": on}
    finally: db.close()

@app.post("/api/admin/clear-test-orders")
def clear_test_orders(data: dict = None):
    data = data or {}
    if data.get("confirm") != "DELETE-TEST":
        return {"success": False, "message": "Send confirm = DELETE-TEST"}
    db = SessionLocal()
    try:
        today = datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).replace(tzinfo=None)
        n = db.query(Order).filter(Order.created_at < today).delete()
        db.commit()
        return {"success": True, "deleted": n, "message": f"{n} old test orders deleted"}
    finally: db.close()
app.mount("/uploads", StaticFiles(directory=UPLOAD_BASE), name="uploads")
if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
