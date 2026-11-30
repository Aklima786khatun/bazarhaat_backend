import os, json, random, time, uuid, shutil
from urllib.parse import quote_plus
from datetime import datetime, date
from typing import Optional, List
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, Text, func, text, create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
import uvicorn
import firebase_admin
from firebase_admin import auth as firebase_auth, credentials, storage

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

def upload_to_firebase(file_obj, filename):
    bucket = storage.bucket()
    blob = bucket.blob(f"bazarhaat_products/{filename}")
    file_obj.seek(0)
    blob.upload_from_file(file_obj, content_type="image/jpeg")
    return f"https://storage.googleapis.com/{bucket.name}/bazarhaat_products/{filename}"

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

print(f"🔗 Using DB: {DATABASE_URL.split('@')[-1] if '@' in DATABASE_URL else DATABASE_URL}")

if "sqlite" in DATABASE_URL:
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=10, max_overflow=20)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base = declarative_base()
app = FastAPI(title="BazarHaat Backend v7 Final - ANAMU7028 - STORES FIXED - FAST", version="7.0.1")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

UPLOAD_BASE = "/tmp/uploads" if os.path.exists("/tmp") and os.access("/tmp", os.W_OK) else "uploads"
os.makedirs(os.path.join(UPLOAD_BASE, "riders"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_BASE, "products"), exist_ok=True)
UPLOAD_RIDERS = os.path.join(UPLOAD_BASE, "riders")
UPLOAD_PRODUCTS = os.path.join(UPLOAD_BASE, "products")

MAIN_VENDOR = "ANAMU7028"
OLD_VENDOR = "VENDOR-1793297620"

# ✅ FIX - Ab ek DEFAULT nahi, har Category ki apni photo
CATEGORY_IMAGES = {
    "groceries": "https://images.unsplash.com/photo-1542838132-92c53300491e?w=500",
    "grocery": "https://images.unsplash.com/photo-1542838132-92c53300491e?w=500",
    "fruits": "https://images.unsplash.com/photo-1610832958506-aa56368176cf?w=500",
    "fruit": "https://images.unsplash.com/photo-1610832958506-aa56368176cf?w=500",
    "vegetables": "https://images.unsplash.com/photo-1540420773420-3366772f4999?w=500",
    "vegetable": "https://images.unsplash.com/photo-1540420773420-3366772f4999?w=500",
    "beauty": "https://images.unsplash.com/photo-1596462502278-27bfdc403348?w=500",
    "cosmetic": "https://images.unsplash.com/photo-1596462502278-27bfdc403348?w=500",
    "cosmetics": "https://images.unsplash.com/photo-1596462502278-27bfdc403348?w=500",
    "electronic accessories": "https://images.unsplash.com/photo-1498049794561-7780e7231661?w=500",
    "electronics": "https://images.unsplash.com/photo-1498049794561-7780e7231661?w=500",
    "charger": "https://images.unsplash.com/photo-1583863788434-e58a36330cf0?w=500",
    "clothing": "https://images.unsplash.com/photo-1445205170230-053b83016050?w=500",
    "ladies": "https://images.unsplash.com/photo-1445205170230-053b83016050?w=500",
    "personal care": "https://images.unsplash.com/photo-1556228720-195a672e8a03?w=500",
    "pet care": "https://images.unsplash.com/photo-1450778869180-41d0601e046e?w=500",
    "kitchen": "https://images.unsplash.com/photo-1556911220-bff31c812dba?w=500",
    "home": "https://images.unsplash.com/photo-1556911220-bff31c812dba?w=500",
    "general": "https://images.unsplash.com/photo-1542838132-92c53300491e?w=500",
}
DEFAULT_IMG = "https://images.unsplash.com/photo-1542838132-92c53300491e?w=500"

def get_category_image(category: str):
    if not category:
        return DEFAULT_IMG
    c = category.strip().lower()
    if c in CATEGORY_IMAGES:
        return CATEGORY_IMAGES[c]
    for k, v in CATEGORY_IMAGES.items():
        if k in c or c in k:
            return v
    return DEFAULT_IMG

def clean_phone(p: str) -> str:
    if not p: return ""
    p = str(p).replace("+91","").replace(" ","").replace("-","").strip()
    return p[-10:] if len(p) >= 10 else p

def product_to_dict(p):
    img = p.image or ""
    if not img or img.strip() == "":
        img = get_category_image(p.category)
    return {"id": p.id, "name": p.name, "price": p.price, "original_price": p.original_price, "discount": p.discount, "offer_text": p.offer_text or "", "stock": p.stock, "image": img, "imageUrl": img, "category": p.category, "vendor_id": p.vendor_id, "vendorId": p.vendor_id, "store_id": getattr(p, "store_id", "") or "", "storeId": getattr(p, "store_id", "") or "", "description": p.description or ""}

def fix_item_image(item: dict, db=None):
    it = dict(item)
    img = it.get("image") or it.get("imageUrl") or it.get("image_url") or it.get("img") or it.get("photo") or ""
    if not img:
        img = get_category_image(it.get("category") or "General")
    it["image"] = img
    it["imageUrl"] = img
    if not it.get("name"):
        it["name"] = it.get("productName") or it.get("title") or "Product"
    if it.get("qty") is None:
        it["qty"] = it.get("quantity") or 1
    if not it.get("vendor_id") and it.get("vendorId"):
        it["vendor_id"] = it["vendorId"]
    if not it.get("vendorId") and it.get("vendor_id"):
        it["vendorId"] = it["vendor_id"]
    return it

class Vendor(Base):
    __tablename__ = "vendors"
    id = Column(String, primary_key=True)
    name = Column(String)
    owner = Column(String)
    phone = Column(String)
    address = Column(String)
    city = Column(String)
    orders = Column(Integer, default=0)
    isOnline = Column(Boolean, default=True)
    isActive = Column(Boolean, default=True)
    status = Column(String, default="pending")
    categories = Column(String, default="General")
    password = Column(String, default="")
    store_id = Column(String, default="")
    created_at = Column(DateTime, default=datetime.now)

class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True, autoincrement=True); name = Column(String); price = Column(Float)
    original_price = Column(Float, nullable=True); discount = Column(Float, default=0); offer_text = Column(String, default="")
    stock = Column(Integer, default=100); image = Column(Text); category = Column(String, default="General"); vendor_id = Column(String)
    description = Column(Text, default="")
    store_id = Column(String, default="")

class Rider(Base):
    __tablename__ = "riders"
    id = Column(String, primary_key=True); name = Column(String, default=""); phone = Column(String, unique=True, index=True)
    is_verified = Column(Boolean, default=False); user_type = Column(String, default="RIDER"); vehicle = Column(String, default="")
    bike_number = Column(String, default=""); bank_account = Column(String, default=""); ifsc = Column(String, default="")
    upi = Column(String, default=""); rating = Column(Float, default=4.8); total_deliveries = Column(Integer, default=0)
    earning = Column(Float, default=0.0); photo_url = Column(String, default=""); rc_url = Column(String, default="")
    license_url = Column(String, default=""); aadhaar_url = Column(String, default="")

class Order(Base):
    __tablename__ = "orders"
    id = Column(String, primary_key=True)
    otp = Column(String)
    delivery_otp = Column(String)
    pickup_otp = Column(String)
    store_qr = Column(String)
    amount = Column(Float)
    customer = Column(String)
    customer_phone = Column(String, index=True)
    phone = Column(String)
    address = Column(Text)
    status = Column(String, default="New", index=True)
    earning = Column(Float, default=45)
    vendor_id = Column(String, index=True)
    rider_id = Column(String, nullable=True, index=True)
    items = Column(Text, default="[]")
    payment_method = Column(String, default="COD")
    total_items = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.now)

class Payout(Base):
    __tablename__ = "payouts"
    id = Column(String, primary_key=True); rider_id = Column(String); amount = Column(Float); method = Column(String)
    upi_id = Column(String, nullable=True); bank_account = Column(String, nullable=True); ifsc = Column(String, nullable=True)
    status = Column(String, default="Processing"); created_at = Column(DateTime, default=datetime.now)

class RiderLocation(Base):
    __tablename__ = "rider_locations"
    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(String, index=True)
    rider_id = Column(String, index=True)
    lat = Column(Float)
    lng = Column(Float)
    updated_at = Column(DateTime, default=datetime.now)

class Customer(Base):
    __tablename__ = "customers"
    id = Column(String, primary_key=True)
    name = Column(String, default="BazarHaat Customer")
    phone = Column(String, unique=True, index=True)
    email = Column(String, nullable=True)
    address = Column(String, nullable=True)
    town = Column(String, nullable=True, default="Hatidhura")
    pincode = Column(String, nullable=True, default="783332")
    created_at = Column(DateTime, default=datetime.now)

Base.metadata.create_all(bind=engine)
otp_store = {}; rider_otp_store = {}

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
            "ALTER TABLE products ADD COLUMN vendor_id VARCHAR",
            "ALTER TABLE products ADD COLUMN category VARCHAR DEFAULT 'General'",
            "ALTER TABLE products ADD COLUMN original_price FLOAT DEFAULT 0",
            "ALTER TABLE products ADD COLUMN discount FLOAT DEFAULT 0",
            "ALTER TABLE products ADD COLUMN offer_text VARCHAR DEFAULT ''",
            "ALTER TABLE products ADD COLUMN description TEXT DEFAULT ''",
            "ALTER TABLE products ADD COLUMN store_id VARCHAR DEFAULT ''",
            "ALTER TABLE customers ADD COLUMN town VARCHAR DEFAULT 'Hatidhura'",
            "ALTER TABLE customers ADD COLUMN pincode VARCHAR DEFAULT '783332'",
            "ALTER TABLE vendors ADD COLUMN status VARCHAR DEFAULT 'pending'",
            "ALTER TABLE vendors ADD COLUMN categories VARCHAR DEFAULT 'General'",
            "ALTER TABLE vendors ADD COLUMN created_at TIMESTAMP DEFAULT NOW()",
            "ALTER TABLE vendors ADD COLUMN password VARCHAR DEFAULT ''",
            "ALTER TABLE vendors ADD COLUMN store_id VARCHAR DEFAULT ''",
            "ALTER TABLE orders ADD COLUMN items TEXT DEFAULT '[]'",
            "ALTER TABLE orders ADD COLUMN payment_method VARCHAR DEFAULT 'COD'",
            "ALTER TABLE orders ADD COLUMN total_items INTEGER DEFAULT 1",
            "ALTER TABLE orders ADD COLUMN delivery_otp VARCHAR DEFAULT ''",
            "ALTER TABLE orders ADD COLUMN pickup_otp VARCHAR DEFAULT ''",
        ]
        for s in stmts:
            pg = s.replace("ADD COLUMN", "ADD COLUMN IF NOT EXISTS") if "sqlite" not in DATABASE_URL else s
            try:
                conn.execute(text(pg))
            except Exception as ex:
                print(f"Migration skip: {pg} -> {ex}")
        try:
            if "sqlite" not in DATABASE_URL:
                conn.execute(text("CREATE TABLE IF NOT EXISTS rider_locations (id SERIAL PRIMARY KEY, order_id VARCHAR, rider_id VARCHAR, lat FLOAT, lng FLOAT, updated_at TIMESTAMP DEFAULT NOW())"))
            else:
                conn.execute(text("CREATE TABLE IF NOT EXISTS rider_locations (id INTEGER PRIMARY KEY AUTOINCREMENT, order_id VARCHAR, rider_id VARCHAR, lat FLOAT, lng FLOAT, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"))
            print("✅ rider_locations table OK")
        except Exception as ex:
            print(f"rider_locations create skip: {ex}")
        conn.commit()
        print("✅ Migration OK")
except Exception as e:
    print(f"Migration Note: {e}")

class RiderOtpRequest(BaseModel): phone: str
class RiderOtpVerify(BaseModel): phone: str; otp: str
class FirebaseVerifyRequest(BaseModel): idToken: str; phone: str
class CustomerLoginRequest(BaseModel): phone: str
class CustomerVerifyRequest(BaseModel): phone: str; otp: str; name: Optional[str] = None
class CustomerRegisterRequest(BaseModel):
    phone: str
    name: str
    town: Optional[str] = "Hatidhura"
    address: Optional[str] = ""
    pincode: Optional[str] = "783332"
class PlaceOrderRequest(BaseModel):
    phone: str
    cart: List[dict]
    total: float
    address: Optional[str] = ""
    payment_id: Optional[str] = "COD"
    vendor_id: Optional[str] = None
    town: Optional[str] = None
    zone: Optional[str] = None
    customerName: Optional[str] = None
    customer_name: Optional[str] = None
    name: Optional[str] = None
    customerPhone: Optional[str] = None
    pincode: Optional[str] = None
class ApproveRiderRequest(BaseModel):
    rider_id: Optional[str] = None
    id: Optional[str] = None
    is_verified: Optional[bool] = True

@app.get("/")
def home():
    return {"message": "BazarHaat Backend v7 Final - FAST", "status": "OK"}

@app.get("/api/stores")
def get_stores():
    db = SessionLocal()
    try:
        all_v = db.query(Vendor).filter(Vendor.status == "approved").all()
        return [{"id": v.id, "storeId": v.store_id or v.id, "store_id": v.store_id or v.id, "vendorId": v.id, "vendor_id": v.id, "name": v.name, "owner": v.owner, "ownerName": v.owner, "phone": v.phone, "city": v.city, "address": v.address, "status": v.status, "categories": v.categories, "isOnline": v.isOnline, "isActive": v.isActive} for v in all_v]
    finally:
        db.close()

@app.get("/api/store/{store_id}")
def get_store_by_id(store_id: str):
    db = SessionLocal()
    try:
        v = db.query(Vendor).filter(Vendor.id == store_id).first()
        if not v:
            v = db.query(Vendor).filter(Vendor.store_id == store_id).first()
        if not v:
            raise HTTPException(status_code=404, detail="Store not found")
        if v.status != "approved":
            raise HTTPException(status_code=404, detail="Store not approved yet")
        return {"id": v.id, "storeId": v.store_id or v.id, "vendorId": v.id, "name": v.name, "owner": v.owner, "phone": v.phone, "city": v.city, "address": v.address, "status": v.status, "categories": v.categories}
    finally:
        db.close()

@app.get("/api/app-status")
def app_status():
    return {"isUserAppLive": True, "isVendorAppLive": True, "isRiderAppLive": True, "status": "OK", "main_vendor": MAIN_VENDOR}

@app.get("/api/status")
def status_api():
    return {"status": "OK", "message": "BazarHaat Backend Live"}

@app.post("/api/rider/auth/firebase-verify")
def firebase_verify_rider(req: FirebaseVerifyRequest):
    db = SessionLocal()
    try:
        phone = clean_phone(req.phone)
        try:
            decoded = firebase_auth.verify_id_token(req.idToken)
            phone = clean_phone(decoded.get("phone_number",""))
        except: pass
        if len(phone)!=10: raise HTTPException(status_code=400, detail=f"Invalid phone: {phone}")
        rider = db.query(Rider).filter(Rider.phone == phone).first()
        if not rider:
            new_id = f"RIDER-{phone[-4:]}-{uuid.uuid4().hex[:3].upper()}"
            rider = Rider(id=new_id, phone=phone, is_verified=False, earning=0, name="")
            db.add(rider); db.commit(); db.refresh(rider)
            return {"success": True, "rider_id": rider.id, "isNewUser": True, "profileExists": False}
        return {"success": True, "rider_id": rider.id, "isNewUser": False, "profileExists": bool(rider.name and rider.bike_number), "is_verified": rider.is_verified}
    finally: db.close()

@app.post("/api/rider/auth/send-otp")
def rider_send_otp(req: RiderOtpRequest):
    phone = clean_phone(req.phone)
    otp = str(random.randint(100000, 999999))
    rider_otp_store[phone] = {"otp": otp, "time": time.time()}
    print(f"🔐 RIDER OTP {phone} = {otp}")
    return {"success": True, "message": "OTP sent", "otp": otp, "demo_otp": "123456", "phone": phone}

@app.post("/api/rider/auth/verify-otp")
def rider_verify_otp(req: RiderOtpVerify):
    phone = clean_phone(req.phone)
    if req.otp == "123456":
        db = SessionLocal()
        try:
            rider = db.query(Rider).filter(Rider.phone == phone).first()
            if not rider:
                new_id = f"RIDER-{phone[-4:]}-{uuid.uuid4().hex[:3].upper()}"
                rider = Rider(id=new_id, phone=phone, is_verified=False, earning=0)
                db.add(rider); db.commit(); db.refresh(rider)
                return {"success": True, "rider_id": rider.id, "isNewUser": True, "profileExists": False}
            return {"success": True, "rider_id": rider.id, "isNewUser": False, "profileExists": bool(rider.name and rider.bike_number), "is_verified": rider.is_verified}
        finally: db.close()
    saved = rider_otp_store.get(phone)
    if not saved: raise HTTPException(status_code=400, detail="OTP not sent")
    if time.time() - saved["time"] > 300: raise HTTPException(status_code=400, detail="Expired")
    if saved["otp"]!= req.otp: raise HTTPException(status_code=400, detail="Invalid OTP")
    del rider_otp_store[phone]
    db = SessionLocal()
    try:
        rider = db.query(Rider).filter(Rider.phone == phone).first()
        if not rider:
            new_id = f"RIDER-{phone[-4:]}-{uuid.uuid4().hex[:3].upper()}"
            rider = Rider(id=new_id, phone=phone, is_verified=False, earning=0)
            db.add(rider); db.commit(); db.refresh(rider)
        return {"success": True, "rider_id": rider.id}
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
        return {"rider_id": rider.id, "phone": rider.phone, "name": rider.name, "bike_number": rider.bike_number, "is_verified": rider.is_verified, "earning": float(rider.earning or 0), "total_deliveries": int(rider.total_deliveries or 0), "rating": float(rider.rating or 4.8), "vehicle": rider.vehicle or "", "upi": rider.upi or "", "bank_account": rider.bank_account or "", "ifsc": rider.ifsc or ""}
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
            db.commit(); db.refresh(existing)
            return {"success": True, "message": "Already registered", "customer": {"id": existing.id, "phone": existing.phone, "name": existing.name, "town": existing.town, "pincode": existing.pincode}}
        new_customer = Customer(id=f"CUST-{uuid.uuid4().hex[:6].upper()}", phone=phone, name=req.name, town=req.town or "Hatidhura", address=req.address or "", pincode=req.pincode or "783332")
        db.add(new_customer); db.commit(); db.refresh(new_customer)
        print(f"✅ NEW CUSTOMER REGISTERED: {phone} - {req.name}")
        return {"success": True, "customer": {"id": new_customer.id, "phone": new_customer.phone, "name": new_customer.name, "town": new_customer.town, "pincode": new_customer.pincode, "address": new_customer.address}}
    finally: db.close()

@app.post("/api/customer/send-otp")
def send_customer_otp(req: CustomerLoginRequest):
    phone = clean_phone(req.phone)
    if len(phone)!=10: raise HTTPException(status_code=400, detail="Invalid phone")
    db = SessionLocal()
    try:
        customer = db.query(Customer).filter(Customer.phone == phone).first()
        if not customer:
            raise HTTPException(status_code=404, detail="Number not registered - Pehle Create Account karo")
        otp = str(random.randint(1000, 9999))
        otp_store[phone] = {"otp": otp, "time": time.time()}
        print(f"🔐 CUSTOMER OTP {phone} = {otp} (10 min valid) - {customer.name}")
        return {"success": True, "message": "OTP sent - 10 min valid", "otp": otp, "phone": phone, "name": customer.name}
    finally: db.close()

@app.post("/api/customer/verify-otp")
def verify_customer_otp(req: CustomerVerifyRequest):
    phone = clean_phone(req.phone)
    db = SessionLocal()
    try:
        saved = otp_store.get(phone)
        if saved is None: raise HTTPException(status_code=400, detail="OTP not sent - Send OTP first")
        if isinstance(saved, dict):
            if time.time() - saved["time"] > 600:
                otp_store.pop(phone, None)
                raise HTTPException(status_code=400, detail="OTP expired - 10 min over, Resend karo")
            stored_otp = saved["otp"]
        else: stored_otp = saved
        if str(req.otp)!=str(stored_otp): raise HTTPException(status_code=400, detail="Wrong OTP")
        customer = db.query(Customer).filter(Customer.phone == phone).first()
        if not customer: raise HTTPException(status_code=404, detail="Number not registered")
        otp_store.pop(phone, None)
        return {"success": True, "customer": {"id": customer.id, "phone": customer.phone, "name": customer.name, "town": customer.town or "Hatidhura", "pincode": customer.pincode or "783332", "address": customer.address or ""}, "token": f"token_{customer.id}_{int(time.time())}"}
    finally: db.close()

@app.post("/api/customer/place-order")
def customer_place_order(req: PlaceOrderRequest):
    phone = clean_phone(req.phone or req.customerPhone or "")
    db = SessionLocal()
    try:
        customer = db.query(Customer).filter(Customer.phone == phone).first()
        if not customer:
            cust_name = req.customerName or req.customer_name or req.name or "Customer"
            customer = Customer(id=f"CUST-{uuid.uuid4().hex[:6].upper()}", phone=phone, name=cust_name, town=req.town or "Hatidhura", address=req.address or "", pincode=req.pincode or "783332")
            db.add(customer); db.commit(); db.refresh(customer)
        real_name = req.customerName or req.customer_name or req.name or customer.name or "Customer"
        if real_name in ["", "User", "user"]:
            real_name = customer.name
        vendor_id = MAIN_VENDOR
        if req.vendor_id and req.vendor_id.strip() not in ["", OLD_VENDOR]:
            vendor_id = str(req.vendor_id).strip()
        elif req.cart and len(req.cart) > 0:
            first_item = req.cart[0]
            vid = first_item.get("vendor_id") or first_item.get("vendorId") or ""
            if vid and str(vid).strip() not in ["", OLD_VENDOR]:
                vendor_id = str(vid).strip()
            elif vid and str(vid).strip() == OLD_VENDOR:
                vendor_id = MAIN_VENDOR
        order_id = f"BH-{random.randint(100,999)}-{uuid.uuid4().hex[:3].upper()}"
        delivery_otp = str(random.randint(1000,9999))
        total = req.total or sum([float(i.get('price',0))*int(i.get('qty',1) if 'qty' in i else i.get('quantity',1)) for i in req.cart])
        full_address = req.address or customer.address or ""
        town = req.town or customer.town or "Hatidhura"
        pincode = req.pincode or customer.pincode or "783332"
        if town and town not in full_address:
            full_address = f"{full_address}, {town}" if full_address else town
        if pincode and pincode not in full_address:
            full_address = f"{full_address} - {pincode}"
        if not full_address:
            full_address = f"{town} - {pincode}"
        fixed_cart = [fix_item_image(it, None) for it in (req.cart or [])]
        for it in fixed_cart:
            if not it.get("vendor_id"):
                it["vendor_id"] = vendor_id
                it["vendorId"] = vendor_id
        new_order = Order(id=order_id, otp=delivery_otp, delivery_otp=delivery_otp, pickup_otp="", store_qr=f"STORE-{order_id}", amount=total, customer=real_name, customer_phone=phone, phone=phone, address=full_address, status="New", earning=45, vendor_id=vendor_id, items=json.dumps(fixed_cart), payment_method=req.payment_id or "COD", total_items=len(fixed_cart))
        db.add(new_order); db.commit()
        print(f"🛒 NEW ORDER {order_id} -> Vendor {vendor_id} - {real_name} - ₹{total}")
        return {"success": True, "id": order_id, "order_id": order_id, "otp": delivery_otp, "delivery_otp": delivery_otp, "vendor_id": vendor_id, "customer": real_name, "address": full_address}
    finally:
        db.close()

@app.post("/api/customer/order")
def customer_place_order_alias(req: PlaceOrderRequest):
    return customer_place_order(req)

@app.post("/api/orders")
def place_order_generic(req: dict):
    db = SessionLocal()
    try:
        phone = clean_phone(req.get("customerPhone") or req.get("phone") or "9876543210")
        order_id = f"BH-{random.randint(100,999)}-{uuid.uuid4().hex[:3].upper()}"
        delivery_otp = str(req.get("otp")) if req.get("otp") else str(random.randint(1000,9999))
        items_list = req.get("items") or req.get("cart") or []
        total = req.get("total") or 0
        if total == 0 and items_list:
            total = sum([float(i.get('price',0)) * int(i.get('qty',1) if 'qty' in i else i.get('quantity',1)) for i in items_list])
        vendor_id = req.get("vendor_id") or MAIN_VENDOR
        if vendor_id == OLD_VENDOR:
            vendor_id = MAIN_VENDOR
        cust = db.query(Customer).filter(Customer.phone == phone).first()
        real_name = req.get("customerName") or "Customer"
        if (not real_name or real_name in ["User", "Customer"]) and cust:
            real_name = cust.name
        full_address = req.get("address") or (cust.address if cust else "") or "Hatidhura - 783332"
        fixed_items = [fix_item_image(it, None) for it in (items_list or [])]
        for it in fixed_items:
            if not it.get("vendor_id"):
                it["vendor_id"] = vendor_id
        new_order = Order(id=order_id, otp=delivery_otp, delivery_otp=delivery_otp, pickup_otp="", store_qr=f"STORE-{order_id}", amount=total, customer=real_name, customer_phone=phone, phone=phone, address=full_address, status="New", earning=45, vendor_id=vendor_id, items=json.dumps(fixed_items), payment_method="COD", total_items=len(fixed_items))
        db.add(new_order); db.commit()
        return {"success": True, "id": order_id, "order_id": order_id, "otp": delivery_otp, "delivery_otp": delivery_otp, "total": total, "vendor_id": vendor_id}
    except Exception as e:
        db.rollback()
        print(f"❌ /api/orders Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally: db.close()

@app.get("/api/rider/location/{order_id}")
def get_rider_location(order_id: str):
    db = SessionLocal()
    try:
        loc = db.query(RiderLocation).filter(RiderLocation.order_id == order_id).order_by(RiderLocation.updated_at.desc()).first()
        if not loc:
            return {"found": False, "order_id": order_id}
        return {"found": True, "order_id": loc.order_id, "rider_id": loc.rider_id, "lat": loc.lat, "lng": loc.lng, "updated_at": loc.updated_at.isoformat() if loc.updated_at else ""}
    finally:
        db.close()

@app.get("/api/vendors")
def get_vendors():
    db = SessionLocal()
    try:
        vs = db.query(Vendor).filter(Vendor.status == "approved").all()
        return [{"id": v.id, "name": v.name, "owner": v.owner, "phone": v.phone, "city": v.city, "address": v.address, "status": v.status, "categories": v.categories, "store_id": v.store_id or "", "storeId": v.store_id or ""} for v in vs]
    finally: db.close()

class VendorRegisterRequest(BaseModel):
    storeId: Optional[str] = ""
    store_id: Optional[str] = ""
    ownerName: Optional[str] = ""
    owner: Optional[str] = ""
    name: Optional[str] = ""
    mobile: Optional[str] = ""
    phone: Optional[str] = ""
    password: Optional[str] = ""
    userId: Optional[str] = ""
    user_id: Optional[str] = ""
    city: Optional[str] = "Hatidhura"
    address: Optional[str] = ""
    categories: Optional[List[str]] = []

class VendorLoginRequest(BaseModel):
    userId: Optional[str] = ""
    user_id: Optional[str] = ""
    vendorId: Optional[str] = ""
    mobile: Optional[str] = ""
    phone: Optional[str] = ""
    password: Optional[str] = ""
    userName: Optional[str] = ""

@app.post("/api/vendor/register")
def vendor_register(req: VendorRegisterRequest):
    db = SessionLocal()
    try:
        phone = clean_phone(req.mobile or req.phone or "")
        owner_name = req.ownerName or req.owner or req.name or ""
        store_name = req.name or owner_name or "BazarHaat Store"
        user_id = req.userId or req.user_id or ""
        store_id = req.storeId or req.store_id or ""
        pwd = req.password or ""
        if len(phone) != 10:
            raise HTTPException(status_code=400, detail="Invalid phone - 10 digit chahiye")
        existing = db.query(Vendor).filter(Vendor.phone == phone).first()
        if existing:
            return {"success": True, "vendorId": existing.id, "vendor_id": existing.id, "userId": existing.id, "status": existing.status, "message": "Already exists"}
        vendor_id = user_id if user_id else f"VENDOR-{int(time.time())}"
        new_vendor = Vendor(id=vendor_id, name=store_name, owner=owner_name, phone=phone, address=req.address or "", city=req.city or "Hatidhura", categories=",".join(req.categories) if req.categories else "General", status="pending", isOnline=False, isActive=True, orders=0, password=pwd, store_id=store_id)
        db.add(new_vendor); db.commit()
        return {"success": True, "vendorId": vendor_id, "vendor_id": vendor_id, "userId": vendor_id, "status": "pending", "message": "Account Created - Pending Approval"}
    except HTTPException as he:
        raise he
    except Exception as e:
        db.rollback()
        print(f"❌ Vendor register error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()

@app.post("/api/vendor/login")
def vendor_login(req: VendorLoginRequest):
    db = SessionLocal()
    try:
        uid = (req.userId or req.user_id or req.vendorId or req.userName or "").strip()
        phone = clean_phone(req.mobile or req.phone or "")
        pwd = req.password or ""
        v = None
        if uid:
            v = db.query(Vendor).filter(Vendor.id == uid).first()
        if not v and phone:
            v = db.query(Vendor).filter(Vendor.phone == phone).first()
        if not v:
            raise HTTPException(status_code=404, detail="User ID not found - Pehle Create Account karo")
        if v.password and pwd and v.password != pwd:
            raise HTTPException(status_code=401, detail="Wrong Password")
        return {"success": True, "vendorId": v.id, "vendor_id": v.id, "userId": v.id, "vendor": {"userId": v.id, "vendorId": v.id, "ownerName": v.owner, "owner": v.owner, "name": v.name, "phone": v.phone, "mobile": v.phone, "city": v.city, "address": v.address, "status": v.status}, "store": {"id": v.store_id or "", "storeId": v.store_id or "", "name": v.name, "address": v.address}, "storeIds": [v.store_id] if v.store_id else [v.id], "status": v.status}
    finally:
        db.close()

@app.get("/api/vendor/profile/{vendor_id}")
def vendor_profile(vendor_id: str):
    vendor_id = vendor_id.strip()
    db = SessionLocal()
    try:
        v = db.query(Vendor).filter(Vendor.id == vendor_id).first()
        if not v:
            raise HTTPException(status_code=404, detail="Vendor not found")
        return {"id": v.id, "vendorId": v.id, "name": v.name, "owner": v.owner, "phone": v.phone, "city": v.city, "address": v.address, "status": v.status, "categories": v.categories, "isOnline": v.isOnline, "isActive": v.isActive, "store_id": v.store_id or "", "storeId": v.store_id or ""}
    finally:
        db.close()

@app.post("/api/vendor/approve/{vendor_id}")
@app.get("/api/vendor/approve/{vendor_id}")
def vendor_approve(vendor_id: str):
    vendor_id = vendor_id.strip()
    db = SessionLocal()
    try:
        v = db.query(Vendor).filter(Vendor.id == vendor_id).first()
        if not v:
            raise HTTPException(status_code=404, detail="Vendor not found")
        v.status = "approved"; v.isOnline = True; v.isActive = True
        db.commit()
        return {"success": True, "vendorId": vendor_id, "status": "approved"}
    finally:
        db.close()

@app.get("/api/admin/vendors")
def admin_all_vendors():
    db = SessionLocal()
    try:
        all_v = db.query(Vendor).order_by(Vendor.created_at.desc()).all()
        return [{"id": v.id, "name": v.name, "phone": v.phone, "city": v.city, "status": v.status, "categories": v.categories, "created_at": v.created_at.isoformat() if v.created_at else ""} for v in all_v]
    finally:
        db.close()

@app.get("/api/products")
def get_products(category: Optional[str]=None, vendor_id: Optional[str]=None, store_id: Optional[str]=None):
    db=SessionLocal()
    try:
        q = db.query(Product).filter(Product.stock>0)
        if vendor_id:
            q = q.filter(Product.vendor_id==vendor_id)
        if store_id:
            q = q.filter(Product.store_id==store_id)
        if category and category!="All":
            q = q.filter(Product.category.ilike(f"%{category}%"))
        return [product_to_dict(p) for p in q.limit(200).all()]
    finally: db.close()

@app.get("/api/vendor/products/{vendor_id}")
def get_vendor_products(vendor_id: str):
    db=SessionLocal()
    try:
        vendor_id = vendor_id.strip()
        if vendor_id == OLD_VENDOR:
            vendor_id = MAIN_VENDOR
        p = db.query(Product).filter(Product.vendor_id==vendor_id).limit(200).all()
        if not p and vendor_id == MAIN_VENDOR:
            p = db.query(Product).filter(Product.vendor_id==OLD_VENDOR).limit(200).all()
        return [product_to_dict(x) for x in p]
    finally: db.close()

@app.get("/api/vendor/orders/{vendor_id}")
def get_vendor_orders(vendor_id: str):
    vendor_id = vendor_id.strip()
    if vendor_id == OLD_VENDOR:
        vendor_id = MAIN_VENDOR
    db = SessionLocal()
    try:
        orders = db.query(Order).filter(Order.vendor_id == vendor_id).order_by(Order.created_at.desc()).limit(50).all()
        if not orders and vendor_id == MAIN_VENDOR:
            orders = db.query(Order).filter(Order.vendor_id == OLD_VENDOR).order_by(Order.created_at.desc()).limit(50).all()
        result = []
        for o in orders:
            try:
                items_list = json.loads(o.items) if o.items else []
                if isinstance(items_list, dict): items_list = [items_list]
                if not isinstance(items_list, list): items_list = []
            except:
                items_list = []
            items_list = [fix_item_image(it, None) for it in items_list]
            result.append({"id": o.id, "orderId": o.id, "customer": o.customer, "customerName": o.customer, "amount": o.amount, "total": o.amount, "otp": o.delivery_otp or o.otp or "", "pickup_otp": o.pickup_otp or "", "delivery_otp": o.delivery_otp or o.otp or "", "store_qr": o.store_qr, "status": o.status, "address": o.address, "customer_phone": o.customer_phone, "phone": o.phone, "items": items_list, "total_items": o.total_items or len(items_list), "payment_method": o.payment_method or "COD", "created_at": o.created_at.isoformat() if o.created_at else "", "vendor_id": o.vendor_id})
        return result
    finally:
        db.close()

@app.get("/api/vendor/stats/{vendor_id}")
def vendor_stats(vendor_id: str):
    vendor_id = vendor_id.strip()
    if vendor_id == OLD_VENDOR:
        vendor_id = MAIN_VENDOR
    db = SessionLocal()
    try:
        total_orders = db.query(func.count(Order.id)).filter(Order.vendor_id == vendor_id).scalar() or 0
        if total_orders == 0 and vendor_id == MAIN_VENDOR:
            vendor_id_for_stats = OLD_VENDOR
            total_orders = db.query(func.count(Order.id)).filter(Order.vendor_id == OLD_VENDOR).scalar() or 0
        else:
            vendor_id_for_stats = vendor_id
        pc = db.query(func.count(Product.id)).filter(Product.vendor_id == vendor_id_for_stats).scalar() or 0
        new_orders = db.query(func.count(Order.id)).filter(Order.vendor_id == vendor_id_for_stats, Order.status == "New").scalar() or 0
        total_income = db.query(func.coalesce(func.sum(Order.amount), 0)).filter(Order.vendor_id == vendor_id_for_stats).scalar() or 0
        delivered_income = db.query(func.coalesce(func.sum(Order.amount), 0)).filter(Order.vendor_id == vendor_id_for_stats, Order.status == "Delivered").scalar() or 0
        today_start = datetime.combine(date.today(), datetime.min.time())
        today_orders = db.query(func.count(Order.id)).filter(Order.vendor_id == vendor_id_for_stats, Order.created_at >= today_start).scalar() or 0
        today_income = db.query(func.coalesce(func.sum(Order.amount), 0)).filter(Order.vendor_id == vendor_id_for_stats, Order.created_at >= today_start).scalar() or 0
        return {"product_count": int(pc), "total_orders": int(total_orders), "new_orders": int(new_orders), "pending_orders": int(new_orders), "today_income": float(today_income), "today_orders": int(today_orders), "total_income": float(total_income), "earnings": float(delivered_income), "vendor_id": vendor_id, "rating": 4.8}
    finally:
        db.close()

@app.post("/api/vendor/orders/{order_id}/accept")
def vendor_accept_order(order_id: str):
    order_id = order_id.strip()
    db = SessionLocal()
    try:
        o = db.query(Order).filter(Order.id == order_id).first()
        if not o:
            raise HTTPException(status_code=404, detail="Order not found")
        pickup_otp = str(random.randint(1000,9999))
        o.status = "Accepted_by_Vendor"
        o.pickup_otp = pickup_otp
        db.commit()
        return {"success": True, "order_id": order_id, "status": "Accepted_by_Vendor", "pickup_otp": pickup_otp, "message": f"Rider ko bhej diya - Pickup OTP {pickup_otp}"}
    except Exception as e:
        db.rollback()
        print(f"❌ Accept error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()

@app.get("/api/rider/pickup-otp/{order_id}")
def get_pickup_otp_for_rider(order_id: str):
    db = SessionLocal()
    try:
        o = db.query(Order).filter(Order.id == order_id).first()
        if not o:
            raise HTTPException(status_code=404, detail="Order not found")
        if o.status in ["New"]:
            return {"success": False, "message": "Vendor ne abhi Accept nahi kiya"}
        return {"success": True, "order_id": order_id, "pickup_otp": o.pickup_otp, "message": f"Vendor ne Accept kiya - Pickup OTP {o.pickup_otp}"}
    finally:
        db.close()

@app.post("/api/vendor/orders/{order_id}/reject")
def vendor_reject_order(order_id: str):
    order_id = order_id.strip()
    db = SessionLocal()
    try:
        o = db.query(Order).filter(Order.id == order_id).first()
        if not o:
            raise HTTPException(status_code=404, detail="Order not found")
        o.status = "Rejected_by_Vendor"; db.commit()
        return {"success": True}
    finally:
        db.close()

@app.post("/api/vendor/orders/{order_id}/call")
def vendor_masked_call(order_id: str):
    order_id = order_id.strip()
    db = SessionLocal()
    try:
        o = db.query(Order).filter(Order.id == order_id).first()
        if not o:
            raise HTTPException(status_code=404, detail="Order not found")
        real_phone = o.customer_phone or o.phone or ""
        return {"success": True, "order_id": order_id, "maskedNumber": real_phone, "proxyNumber": real_phone, "message": "Call connecting..."}
    finally:
        db.close()

@app.get("/api/rider/orders")
def get_rider_available_orders():
    db = SessionLocal()
    try:
        orders = db.query(Order).filter(Order.status.in_(["New","Accepted_by_Vendor","Assigned","Picked Up","Picked_by_Rider","Accepted_by_Rider"])).order_by(Order.created_at.desc()).limit(50).all()
        result = []
        for o in orders:
            try:
                items_list = json.loads(o.items) if o.items else []
                if isinstance(items_list, dict): items_list = [items_list]
                if not isinstance(items_list, list): items_list = []
            except:
                items_list = []
            items_list = [fix_item_image(it, None) for it in items_list]
            result.append({"id": o.id, "orderId": o.id, "customer": o.customer, "customerName": o.customer, "amount": o.amount, "total": o.amount, "otp": o.delivery_otp or o.otp or "", "pickup_otp": o.pickup_otp or "", "delivery_otp": o.delivery_otp or o.otp or "", "store_qr": o.store_qr, "status": o.status, "address": o.address, "customer_phone": o.customer_phone, "phone": o.phone, "vendor_id": o.vendor_id, "rider_id": o.rider_id, "items": items_list, "total_items": o.total_items or len(items_list), "payment_method": o.payment_method or "COD", "created_at": o.created_at.isoformat() if o.created_at else ""})
        return result
    finally:
        db.close()

@app.post("/api/rider/orders/{order_id}/accept")
def rider_accept_order(order_id: str, data: dict):
    db = SessionLocal()
    try:
        o = db.query(Order).filter(Order.id == order_id).first()
        if not o:
            raise HTTPException(status_code=404, detail="Order not found")
        o.status = "Accepted_by_Rider"; o.rider_id = data.get("rider_id", "RIDER-01")
        db.commit()
        return {"success": True, "order_id": order_id, "status": "Accepted_by_Rider", "pickup_otp": o.pickup_otp}
    finally:
        db.close()

@app.post("/api/rider/orders/{order_id}/deliver")
def rider_deliver_order(order_id: str, data: dict):
    db=SessionLocal()
    try:
        o=db.query(Order).filter(Order.id==order_id).first()
        if not o: raise HTTPException(status_code=404, detail="Order not found")
        entered = str(data.get("delivery_otp") or data.get("otp") or "").strip()
        real = str(o.delivery_otp or o.otp or "").strip()
        if entered != real: raise HTTPException(status_code=400, detail="Wrong Delivery OTP - Customer se sahi OTP lo")
        o.status="Delivered"
        if o.rider_id:
            r=db.query(Rider).filter(Rider.id==o.rider_id).first()
            if r:
                r.earning = (r.earning or 0) + (o.earning or 45)
                r.total_deliveries = (r.total_deliveries or 0) + 1
        db.commit()
        return {"success":True}
    finally: db.close()

@app.get("/api/riders")
def get_all_riders_alias():
    db=SessionLocal()
    try:
        rs=db.query(Rider).all()
        return [{"id": r.id, "name": r.name, "phone": r.phone, "is_verified": r.is_verified, "bike_number": r.bike_number, "earning": r.earning} for r in rs]
    finally: db.close()

@app.get("/api/rider/all")
def get_rider_all(): return get_all_riders_alias()
@app.get("/api/admin/riders")
def admin_get_all_riders(): return get_all_riders_alias()
@app.post("/api/admin/riders/{rider_id}/verify")
def admin_verify_rider_by_id(rider_id: str):
    db=SessionLocal()
    try:
        r=db.query(Rider).filter(Rider.id==rider_id).first()
        if not r: raise HTTPException(status_code=404, detail="Rider not found")
        r.is_verified=True; db.commit(); return {"success":True, "rider_id":rider_id, "is_verified":True}
    finally: db.close()
@app.post("/api/rider/verify/{rider_id}")
def rider_verify_path(rider_id: str):
    db=SessionLocal()
    try:
        r=db.query(Rider).filter(Rider.id==rider_id).first()
        if not r: r=db.query(Rider).filter(Rider.phone==rider_id).first()
        if not r: raise HTTPException(status_code=404, detail="Rider not found")
        r.is_verified=True; db.commit(); return {"success":True, "rider_id":r.id, "is_verified":True}
    finally: db.close()
@app.post("/api/riders/{rider_id}/verify")
def riders_verify_alias(rider_id: str): return rider_verify_path(rider_id)
@app.post("/api/admin/approve-rider")
def admin_approve_rider(req: ApproveRiderRequest):
    fid=req.rider_id or req.id
    if not fid: raise HTTPException(status_code=400, detail="rider_id required")
    db=SessionLocal()
    try:
        r=db.query(Rider).filter(Rider.id==fid).first()
        if not r: r=db.query(Rider).filter(Rider.phone==fid).first()
        if not r: raise HTTPException(status_code=404, detail="Rider not found")
        r.is_verified=True; db.commit(); return {"success":True, "rider_id":fid, "is_verified":True}
    finally: db.close()
@app.post("/api/rider/approve")
def rider_approve_body(req: ApproveRiderRequest): return admin_approve_rider(req)
@app.post("/api/rider/reject/{rider_id}")
def rider_reject(rider_id: str):
    db=SessionLocal()
    try:
        r=db.query(Rider).filter(Rider.id==rider_id).first()
        if not r: raise HTTPException(status_code=404, detail="Rider not found")
        r.is_verified=False; db.commit(); return {"success":True, "rejected":True}
    finally: db.close()
@app.get("/api/settings")
def get_settings_api(): return {"isUserAppLive": True, "isVendorAppLive": True, "isRiderAppLive": True}
@app.post("/api/settings")
def update_settings_api(data: dict): return {"success":True}
@app.get("/api/rider/payouts/{rider_id}")
def get_payouts(rider_id: str):
    db=SessionLocal()
    try:
        ps=db.query(Payout).filter(Payout.rider_id==rider_id).all()
        return [{"id": p.id, "rider_id": p.rider_id, "amount": p.amount, "method": p.method, "status": p.status} for p in ps]
    finally: db.close()
@app.post("/api/rider/payout/request")
def request_payout(data: dict):
    db=SessionLocal()
    try:
        new_id=f"PAYOUT-{uuid.uuid4().hex[:6].upper()}"
        payout=Payout(id=new_id, rider_id=data.get("rider_id"), amount=data.get("amount"), method=data.get("method"), upi_id=data.get("upi_id"), bank_account=data.get("bank_account"), ifsc=data.get("ifsc"), status="Processing")
        db.add(payout); db.commit(); return {"success":True, "payout_id":new_id}
    finally: db.close()

@app.post("/api/rider/register")
async def register_rider(rider_id: str = Form(...), name: str = Form(...), phone: str = Form(...), bike_number: str = Form(...), photo: UploadFile = File(None), rc: UploadFile = File(None), license: UploadFile = File(None), aadhaar: UploadFile = File(None)):
    def save_file(f, prefix):
        if not f or not f.filename: return ""
        fname = f"{prefix}_{rider_id}_{f.filename}"
        path = os.path.join(UPLOAD_RIDERS, fname)
        with open(path, "wb") as buffer: shutil.copyfileobj(f.file, buffer)
        return f"/uploads/riders/{fname}"
    db = SessionLocal()
    try:
        clean = clean_phone(phone)
        rider = db.query(Rider).filter(Rider.id == rider_id).first()
        if not rider:
            rider = Rider(id=rider_id, name=name, phone=clean, vehicle=bike_number, bike_number=bike_number, earning=0, is_verified=False)
            db.add(rider)
        else:
            rider.name = name; rider.phone = clean; rider.vehicle = bike_number; rider.bike_number = bike_number
        if photo and photo.filename: rider.photo_url = save_file(photo, "photo")
        if rc and rc.filename: rider.rc_url = save_file(rc, "rc")
        if license and license.filename: rider.license_url = save_file(license, "license")
        if aadhaar and aadhaar.filename: rider.aadhaar_url = save_file(aadhaar, "aadhaar")
        db.commit(); db.refresh(rider)
        return {"status": "success", "profile": {"rider_id": rider.id, "name": rider.name, "phone": rider.phone, "bike_number": rider.bike_number, "is_verified": rider.is_verified}}
    finally: db.close()

@app.post("/api/vendor/products")
@app.post("/vendor/add-product")
async def vendor_add_product(vendor_id: str = Form("ANAMU7028"), store_id: str = Form(""), storeId: str = Form(""), name: str = Form(None), Product_Name: str = Form(None), price: float = Form(None), sell_price: float = Form(None), original_price: float = Form(0), discount: float = Form(0), discount_percent: float = Form(0), stock: int = Form(100), category: str = Form("General"), offer_text: str = Form(""), description: str = Form(""), image: UploadFile = File(None), image_file: UploadFile = File(None), file: UploadFile = File(None)):
    db = SessionLocal()
    try:
        vendor_id = str(vendor_id or MAIN_VENDOR).strip()
        if vendor_id == OLD_VENDOR:
            vendor_id = MAIN_VENDOR
        final_store_id = str(store_id or storeId or "").strip()
        if not final_store_id:
            v = db.query(Vendor).filter(Vendor.id == vendor_id).first()
            if v and v.store_id:
                final_store_id = v.store_id
        final_name = str(name or Product_Name or "Product").strip()
        final_category = str(category or "General").strip()
        final_offer = str(offer_text or "").strip()
        final_desc = str(description or "").strip()
        if not final_desc:
            final_desc = f"Fresh {final_name} - Premium Quality from BazarHaat"
        final_price = price
        if final_price is None:
            final_price = sell_price
        if final_price is None:
            final_price = 0
        final_price = float(final_price)
        final_discount = discount or discount_percent or 0
        final_discount = float(final_discount)
        upload_file = image or image_file or file
        image_url = ""
        if upload_file and getattr(upload_file, 'filename', None) and upload_file.filename:
            try:
                safe_name = os.path.basename(upload_file.filename).replace(" ", "_")
                filename = f"{uuid.uuid4().hex[:8]}_{safe_name}"
                image_url = upload_to_firebase(upload_file.file, filename)
                print(f"✅ Firebase Upload: {image_url}")
            except Exception as e:
                print(f"❌ Firebase error: {e}")
                raise HTTPException(status_code=500, detail=f"Photo upload fail ho gaya: {str(e)} - Firebase Rules check karo")
        else:
            # ✅ Ab ek hi photo nahi, Category wali photo lagegi
            print(f"⚠️ No photo file for {final_name} - Using Category Image for {final_category}")
            image_url = get_category_image(final_category)
        if not final_offer and final_discount:
            final_offer = f"{int(final_discount)}% OFF"
        new_product = Product(name=final_name, price=final_price, original_price=float(original_price or final_price), discount=final_discount, offer_text=final_offer, stock=int(stock), image=image_url, category=final_category, vendor_id=vendor_id, description=final_desc, store_id=final_store_id)
        db.add(new_product)
        db.commit()
        db.refresh(new_product)
        print(f"✅ PRODUCT ADDED: {final_name} - ₹{final_price} - {vendor_id} - Store:{final_store_id}")
        return {"success": True, "product_id": new_product.id, "message": "Product Added", "image": image_url, "store_id": final_store_id, "vendor_id": vendor_id}
    except HTTPException as he:
        raise he
    except Exception as e:
        db.rollback()
        import traceback
        traceback.print_exc()
        print(f"❌ Add product error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()

@app.post("/api/rider/notify/{order_id}")
def rider_notify(order_id: str, data: dict = {}):
    print(f"🔔 Rider Notify for {order_id} - {data}")
    return {"success": True, "order_id": order_id, "message": "Riders notified"}

@app.post("/api/rider/verify-pickup")
def verify_pickup(data: dict):
    db = SessionLocal()
    try:
        order_id = str(data.get("order_id") or data.get("orderId") or "").strip()
        entered = str(data.get("pickup_otp") or data.get("otp") or data.get("store_qr") or data.get("qr") or data.get("code") or "").strip()
        rider_id = str(data.get("rider_id") or "")
        if not order_id or not entered:
            raise HTTPException(status_code=400, detail="order_id and pickup_otp required")
        o = db.query(Order).filter(Order.id == order_id).first()
        if not o:
            raise HTTPException(status_code=404, detail="Order not found")
        real = str(o.pickup_otp or "").strip()
        if not real:
            raise HTTPException(status_code=400, detail="Vendor ne abhi Accept nahi kiya - Pickup OTP nahi bana")
        if entered != real:
            raise HTTPException(status_code=400, detail="Wrong Pickup OTP - Vendor se sahi OTP lo")
        o.status = "Picked_by_Rider"
        if rider_id: o.rider_id = rider_id
        db.commit()
        return {"success": True, "order_id": order_id, "status": "Picked_by_Rider"}
    except HTTPException as he:
        raise he
    except Exception as e:
        db.rollback()
        print(f"❌ Verify error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()

@app.post("/api/rider/orders/{order_id}/verify-qr")
def verify_qr_alias(order_id: str, data: dict):
    data["order_id"] = order_id
    return verify_pickup(data)

@app.get("/api/admin/fix-order/{order_id}/{new_otp}")
def fix_old_order(order_id: str, new_otp: str):
    db = SessionLocal()
    try:
        o = db.query(Order).filter(Order.id == order_id).first()
        if not o:
            return {"success": False, "message": "Order not found"}
        o.delivery_otp = new_otp
        o.otp = new_otp
        o.pickup_otp = new_otp
        db.commit()
        return {"success": True, "order_id": order_id, "delivery_otp": new_otp, "message": "Ab is OTP se verify ho jayega"}
    finally:
        db.close()

@app.get("/api/admin/fix-all-orders")
def fix_all_orders():
    db = SessionLocal()
    try:
        orders = db.query(Order).limit(200).all()
        fixed = 0
        for o in orders:
            try:
                items = json.loads(o.items) if o.items else []
                if isinstance(items, dict): items = [items]
                if not isinstance(items, list): continue
                new_items = [fix_item_image(it, None) for it in items]
                o.items = json.dumps(new_items)
                fixed += 1
            except: pass
        db.commit()
        return {"success": True, "fixed": fixed, "message": f"{fixed} orders ki photo fix ho gayi"}
    finally:
        db.close()

@app.get("/api/admin/migrate-vendor/{old_id}/{new_id}")
def migrate_vendor(old_id: str, new_id: str):
    db = SessionLocal()
    try:
        orders = db.query(Order).filter(Order.vendor_id == old_id).all()
        for o in orders:
            o.vendor_id = new_id
        prods = db.query(Product).filter(Product.vendor_id == old_id).all()
        for p in prods:
            p.vendor_id = new_id
            if not p.store_id:
                v = db.query(Vendor).filter(Vendor.id == new_id).first()
                if v and v.store_id:
                    p.store_id = v.store_id
        old_v = db.query(Vendor).filter(Vendor.id == old_id).first()
        new_v = db.query(Vendor).filter(Vendor.id == new_id).first()
        if old_v and not new_v:
            new_vendor = Vendor(id=new_id, name=old_v.name, owner=old_v.owner, phone=old_v.phone, address=old_v.address, city=old_v.city, categories=old_v.categories, status="approved", isOnline=True, isActive=True, orders=old_v.orders or 0, password=old_v.password, store_id=old_v.store_id)
            db.add(new_vendor)
        elif new_v:
            new_v.status = "approved"; new_v.isOnline = True; new_v.isActive = True
        db.commit()
        return {"success": True, "message": f"Ho gaya! {len(orders)} Orders + {len(prods)} Products transfer ho gaye", "orders": len(orders), "products": len(prods), "old_id": old_id, "new_id": new_id}
    except Exception as e:
        db.rollback()
        return {"success": False, "error": str(e)}
    finally:
        db.close()

# ✅ PURANE 189 PRODUCT KO HAR CATEGORY KI ALAG PHOTO DENE KE LIYE - 1 BAAR CHALANA HAI
@app.get("/api/admin/fix-category-images")
def fix_category_images():
    db = SessionLocal()
    try:
        all_p = db.query(Product).all()
        fixed = 0
        for p in all_p:
            img = (p.image or "").strip()
            if "storage.googleapis.com" in img or "firebasestorage" in img:
                continue
            p.image = get_category_image(p.category)
            fixed += 1
        db.commit()
        return {"success": True, "message": f"Ho gaya Bhai! {fixed} Product ki Category wali alag-alag photo wapas aa gayi", "fixed": fixed, "total": len(all_p)}
    finally:
        db.close()

app.mount("/uploads", StaticFiles(directory=UPLOAD_BASE), name="uploads")
if __name__=="__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
