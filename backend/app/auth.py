import jwt
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config import settings
from .db import get_db
from .models import User

password_hash=PasswordHash.recommended()
oauth2=HTTPBearer()

def user_dict(user):
    return {"id":user.id,"name":user.name,"email":user.email,"role":user.role}

def issue(user):
    token=jwt.encode({"sub":str(user.id),"exp":datetime.now(timezone.utc)+timedelta(hours=8),
      "iat":datetime.now(timezone.utc)} , settings.jwt_secret, algorithm="HS256")
    return {"access_token":token,"token_type":"bearer","user":user_dict(user)}

def current_user(credentials:HTTPAuthorizationCredentials=Depends(oauth2), db:Session=Depends(get_db)):
    try:
        payload=jwt.decode(credentials.credentials,settings.jwt_secret,algorithms=["HS256"],options={"require":["sub","exp"]})
        user=db.get(User,int(payload["sub"]))
    except (jwt.PyJWTError,ValueError,KeyError):
        user=None
    if not user:
        raise HTTPException(401,"Invalid or expired session",headers={"WWW-Authenticate":"Bearer"})
    return user

def require(role):
    def check(user:User=Depends(current_user)):
        if user.role!=role:
            raise HTTPException(403,"Access denied")
        return user
    return check
