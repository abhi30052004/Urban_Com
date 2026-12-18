from contextlib import asynccontextmanager
from datetime import date,datetime
from zoneinfo import ZoneInfo
from fastapi import FastAPI, Depends, HTTPException, Query, APIRouter
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .config import settings
from .db import get_db
from .models import User,Service,Booking
from .schemas import *
from .auth import issue,password_hash,current_user,require,user_dict

@asynccontextmanager
async def lifespan(app):
    if len(settings.jwt_secret)<32:
        raise RuntimeError("Set JWT_SECRET to a random string of at least 32 characters")
    yield

app=FastAPI(title="HomeKind API",version="1.0.0",lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=[x.strip() for x in settings.cors_origins.split(",") if x.strip()],allow_credentials=False,allow_methods=["GET","POST","PATCH","OPTIONS"],allow_headers=["Authorization","Content-Type"])
api=APIRouter(prefix="/api")
admin=require("admin")
professional=require("professional")
customer=require("customer")
def booking_dict(b):
    return {k:getattr(b,k) for k in ["id","customer","email","area","address","phone","date","slot","payment","items","total","status","provider","review","created_at"]}

def future_day(day):
    if day<datetime.now(ZoneInfo("Asia/Kolkata")).date():
        raise HTTPException(422,"Choose today or a future date")

def get_booking(db,id,owner=None,provider=None,lock=False):
    q=select(Booking).where(Booking.id==id)
    if owner is not None:q=q.where(Booking.customer_id==owner)
    if provider is not None:q=q.where(Booking.provider_id==provider)
    if lock:q=q.with_for_update()
    b=db.scalar(q)
    if not b:raise HTTPException(404,"Booking not found")
    return b

def provider_available(db,provider_id,day,slot,exclude):
    # Serialize assignment on the professional row in PostgreSQL.
    db.scalar(select(User).where(User.id==provider_id).with_for_update())
    clash=db.scalar(select(Booking).where(Booking.provider_id==provider_id,Booking.date==day,Booking.slot==slot,
       Booking.id!=exclude,Booking.status.in_(["assigned","in_progress","confirmed"])))
    if clash:raise HTTPException(409,"Professional already assigned at that time")

@app.get("/")
def root():return {"service":"HomeKind API","docs":"/docs","health":"/api/health"}

@api.get("/health")
def health(db:Session=Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(503,"Database unavailable")
    return {"status":"ok","database":"reachable"}

@api.post("/auth/register",status_code=201)
def register(data:Register,db:Session=Depends(get_db)):
    email=data.email.lower()
    user=User(name=data.name.strip(),email=email,password_hash=password_hash.hash(data.password),role="customer")
    db.add(user)
    try:db.commit()
    except IntegrityError:raise HTTPException(409,"Email is already registered")
    return issue(user)

@api.post("/auth/login")
def login(data:Login,db:Session=Depends(get_db)):
    user=db.scalar(select(User).where(User.email==data.email.lower()))
    if not user or not password_hash.verify(data.password,user.password_hash):
        raise HTTPException(401,"Invalid email or password")
    return issue(user)

@api.get("/auth/me")
def me(user:User=Depends(current_user)):return user_dict(user)

@api.get("/services",response_model=list[ServiceOut])
def services(category:str|None=None,q:str|None=Query(None,max_length=100),db:Session=Depends(get_db)):
    stmt=select(Service).where(Service.active.is_(True))
    if category:stmt=stmt.where(Service.category==category)
    if q:stmt=stmt.where(Service.name.ilike("%"+q+"%")|Service.description.ilike("%"+q+"%"))
    return db.scalars(stmt.order_by(Service.id)).all()

@api.get("/services/{id}",response_model=ServiceOut)
def service(id:int,db:Session=Depends(get_db)):
    s=db.get(Service,id)
    if not s or not s.active:raise HTTPException(404,"Service not found")
    return s

@api.post("/bookings",status_code=201)
def create_booking(data:BookingCreate,user:User=Depends(customer),db:Session=Depends(get_db)):
    future_day(data.date)
    quantities={}
    for i in data.items:
        quantities[i.service_id]=quantities.get(i.service_id,0)+i.quantity
    if any(q>10 for q in quantities.values()):raise HTTPException(422,"Maximum quantity per service is 10")
    items=[]
    for id,quantity in quantities.items():
        s=db.get(Service,id)
        if not s or not s.active:raise HTTPException(400,"One or more selected services are unavailable")
        items.append({"service_id":id,"quantity":quantity,"name":s.name,"price":s.price})
    b=Booking(customer_id=user.id,customer=user.name,email=user.email,area=data.area,address=data.address,phone=data.phone,date=data.date.isoformat(),slot=data.slot,payment=data.payment,items=items,total=sum(i["price"]*i["quantity"] for i in items)+49,status="confirmed")
    db.add(b);db.commit()
    return booking_dict(b)

@api.get("/bookings")
def bookings(user:User=Depends(customer),db:Session=Depends(get_db)):
    return [booking_dict(b) for b in db.scalars(select(Booking).where(Booking.customer_id==user.id).order_by(Booking.id.desc()))]

@api.patch("/bookings/{id}")
def customer_update(id:int,data:CustomerUpdate,user:User=Depends(customer),db:Session=Depends(get_db)):
    b=get_booking(db,id,owner=user.id,lock=True)
    if b.status not in ("confirmed","assigned"):raise HTTPException(409,"This booking cannot be changed")
    if data.status=="cancelled":
        b.status="cancelled"
    elif data.date and data.slot:
        future_day(data.date)
        if b.provider_id:provider_available(db,b.provider_id,data.date.isoformat(),data.slot,b.id)
        b.date=data.date.isoformat();b.slot=data.slot
    else:raise HTTPException(422,"Provide a date and slot or cancel the booking")
    db.commit()
    return booking_dict(b)

@api.post("/bookings/{id}/review")
def review(id:int,data:ReviewInput,user:User=Depends(customer),db:Session=Depends(get_db)):
    b=get_booking(db,id,owner=user.id,lock=True)
    if b.status!="completed" or b.review:raise HTTPException(409,"Review requires one completed, unreviewed booking")
    b.review=data.model_dump()
    # Update ratings using actual submitted reviews applied to the existing sample aggregate.
    for i in b.items:
        s=db.scalar(select(Service).where(Service.id==i["service_id"]).with_for_update())
        if s:
            s.rating=round((s.rating*s.reviews+data.rating)/(s.reviews+1),2);s.reviews+=1
    db.commit()
    return booking_dict(b)

@api.get("/admin/services",response_model=list[ServiceOut])
def admin_services(user:User=Depends(admin),db:Session=Depends(get_db)):
    return db.scalars(select(Service).order_by(Service.id)).all()

@api.post("/admin/services",response_model=ServiceOut,status_code=201)
def new_service(data:ServiceInput,user:User=Depends(admin),db:Session=Depends(get_db)):
    s=Service(**data.model_dump());db.add(s);db.commit();return s

@api.patch("/admin/services/{id}",response_model=ServiceOut)
def edit_service(id:int,data:ServiceInput,user:User=Depends(admin),db:Session=Depends(get_db)):
    s=db.get(Service,id)
    if not s:raise HTTPException(404,"Service not found")
    for k,v in data.model_dump().items():setattr(s,k,v)
    db.commit();return s

@api.get("/admin/bookings")
def admin_bookings(user:User=Depends(admin),db:Session=Depends(get_db)):
    return [booking_dict(b) for b in db.scalars(select(Booking).order_by(Booking.id.desc()))]

@api.patch("/admin/bookings/{id}")
def manage_booking(id:int,data:AdminUpdate,user:User=Depends(admin),db:Session=Depends(get_db)):
    b=get_booking(db,id,lock=True)
    transitions={"confirmed":{"confirmed","assigned","cancelled"},"assigned":{"assigned","in_progress","cancelled"},
                 "in_progress":{"in_progress","completed"},"completed":{"completed"},"cancelled":{"cancelled"}}
    if data.status and data.status not in transitions[b.status]:raise HTTPException(409,"Invalid booking status transition")
    if data.provider is not None:
        if b.status in ("completed","cancelled","in_progress") and data.provider!=b.provider:raise HTTPException(409,"Cannot reassign this booking")
        if data.provider:
            p=db.scalar(select(User).where(User.email==data.provider.lower(),User.role=="professional"))
            if not p:raise HTTPException(404,"Professional email not found")
            provider_available(db,p.id,b.date,b.slot,b.id)
            b.provider_id=p.id;b.provider=p.email
        else:b.provider_id=None;b.provider=None
    if data.status in ("assigned","in_progress","completed") and not b.provider_id:raise HTTPException(422,"Assign a professional first")
    if data.status:b.status=data.status
    db.commit();return booking_dict(b)

@api.get("/professional/bookings")
def professional_bookings(user:User=Depends(professional),db:Session=Depends(get_db)):
    return [booking_dict(b) for b in db.scalars(select(Booking).where(Booking.provider_id==user.id).order_by(Booking.id.desc()))]

@api.patch("/professional/bookings/{id}")
def professional_update(id:int,data:ProviderUpdate,user:User=Depends(professional),db:Session=Depends(get_db)):
    b=get_booking(db,id,provider=user.id,lock=True)
    if (b.status,data.status) not in [("assigned","in_progress"),("in_progress","completed")]:
        raise HTTPException(409,"Invalid job status transition")
    b.status=data.status;db.commit();return booking_dict(b)
app.include_router(api)
