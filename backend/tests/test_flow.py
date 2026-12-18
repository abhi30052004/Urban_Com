import os
from pathlib import Path
from tempfile import TemporaryDirectory
import pytest

tmp=TemporaryDirectory()
os.environ["DATABASE_URL"]="sqlite:///"+str(Path(tmp.name)/"test.db")
os.environ["JWT_SECRET"]="test-secret-32-characters-minimum-abcdefghijk"
os.environ["ADMIN_EMAIL"]="admin@example.com"
os.environ["ADMIN_PASSWORD"]="TestAdminPassword123!"
os.environ["PROFESSIONAL_EMAIL"]="pro@example.com"
os.environ["PROFESSIONAL_PASSWORD"]="TestProPassword123!"

from fastapi.testclient import TestClient
from app.main import app
from app.db import Base,engine
from app.seed import run
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo

@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(engine)
    run()
    with TestClient(app) as c:yield c

def headers(c,email,password,register=False):
    data={"email":email,"password":password}
    if register:data["name"]="Test Customer"
    r=c.post("/api/auth/"+("register" if register else "login"),json=data)
    assert r.status_code in (200,201),r.text
    return {"Authorization":"Bearer "+r.json()["access_token"]}

def test_booking_lifecycle(client):
    c=client
    customer=headers(c,"customer@example.com","TestPassword123!",True)
    second=headers(c,"second@example.com","TestPassword123!",True)
    admin=headers(c,"admin@example.com","TestAdminPassword123!")
    pro=headers(c,"pro@example.com","TestProPassword123!")
    catalog=c.get("/api/services").json()
    assert len(catalog)==12
    service=catalog[0]
    day=(datetime.now(ZoneInfo("Asia/Kolkata")).date()+timedelta(days=2)).isoformat()
    data={"items":[{"service_id":service["id"],"quantity":2}],"area":"Salt Lake","address":"123 Test Street Kolkata","phone":"9876543210","date":day,"slot":"9:00 AM","payment":"cash","total":1}
    r=c.post("/api/bookings",headers=customer,json=data)
    assert r.status_code==201,r.text
    b=r.json()
    assert b["total"]==service["price"]*2+49
    i=b["id"]
    assert len(c.get("/api/bookings",headers=customer).json())==1
    assert c.get("/api/bookings",headers=second).json()==[]
    assert c.patch(f"/api/bookings/{i}",headers=second,json={"status":"cancelled"}).status_code==404
    assert c.get("/api/admin/bookings",headers=customer).status_code==403
    assert c.patch(f"/api/admin/bookings/{i}",headers=admin,json={"status":"assigned","provider":"pro@example.com"}).status_code==200
    assert c.get("/api/professional/bookings",headers=pro).json()[0]["id"]==i
    assert c.patch(f"/api/professional/bookings/{i}",headers=pro,json={"status":"completed"}).status_code==409
    assert c.patch(f"/api/professional/bookings/{i}",headers=pro,json={"status":"in_progress"}).status_code==200
    assert c.patch(f"/api/professional/bookings/{i}",headers=pro,json={"status":"completed"}).status_code==200
    assert c.post(f"/api/bookings/{i}/review",headers=customer,json={"rating":5,"comment":"Good job"}).status_code==200
    assert c.post(f"/api/bookings/{i}/review",headers=customer,json={"rating":5}).status_code==409
    assert c.patch(f"/api/bookings/{i}",headers=customer,json={"status":"cancelled"}).status_code==409
    r=c.post("/api/bookings",headers=customer,json=data)
    i2=r.json()["id"]
    assert c.patch(f"/api/bookings/{i2}",headers=customer,json={"date":day,"slot":"11:00 AM"}).status_code==200
    assert c.patch(f"/api/bookings/{i2}",headers=customer,json={"status":"cancelled"}).status_code==200

def test_catalog_permissions(client):
    c=client
    admin=headers(c,"admin@example.com","TestAdminPassword123!")
    s=c.get("/api/services").json()[0]
    s["active"]=False
    assert c.patch("/api/admin/services/"+str(s["id"]),headers=admin,json=s).status_code==200
    assert c.get("/api/services/"+str(s["id"])).status_code==404
    s["active"]=True
    assert c.patch("/api/admin/services/"+str(s["id"]),headers=admin,json=s).status_code==200
    s.pop("id");s["name"]="New test service"
    r=c.post("/api/admin/services",headers=admin,json=s)
    assert r.status_code==201
