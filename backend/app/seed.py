"""Idempotently populate the sample catalog and optional staff accounts."""
import json
from pathlib import Path
from sqlalchemy import select
from .db import SessionLocal
from .models import User,Service
from .config import settings
from .auth import password_hash

def run():
    if len(settings.jwt_secret)<32:raise SystemExit("Set JWT_SECRET first")
    path=Path(__file__).resolve().parents[2]/"public"/"catalog.json"
    with SessionLocal() as db:
        # Let the database assign IDs; prevents PostgreSQL sequence collisions.
        for row in json.loads(path.read_text()):
            if not db.scalar(select(Service).where(Service.name==row["name"])):
                row.pop("id",None);db.add(Service(**row))
        for role,email,password,name in [
            ("admin",settings.admin_email,settings.admin_password,"HomeKind Admin"),
            ("professional",settings.professional_email,settings.professional_password,"HomeKind Professional")]:
            if not password:continue
            if len(password)<12:raise SystemExit(f"Set a {role} password of at least 12 characters")
            existing=db.scalar(select(User).where(User.email==email.lower()))
            if existing and existing.role!=role:raise SystemExit(f"Email already used for another role: {role}")
            if not existing:db.add(User(name=name,email=email.lower(),password_hash=password_hash.hash(password),role=role))
        db.commit()
    print("Seed complete.")
if __name__=="__main__":run()
