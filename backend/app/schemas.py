from datetime import date as Date
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

Category=Literal["Cleaning","Appliance repair","Beauty & wellness","Electrician","Plumbing","Painting","Pest control","Carpentry"]
Area=Literal["Salt Lake","New Town","Ballygunge","Park Street","Garia","Behala","Dum Dum","Howrah"]
Slot=Literal["9:00 AM","11:00 AM","1:00 PM","3:00 PM","5:00 PM","7:00 PM"]
Status=Literal["confirmed","assigned","in_progress","completed","cancelled"]

class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8,max_length=128)

class Register(Login):
    name: str=Field(min_length=2,max_length=100)

class ServiceInput(BaseModel):
    name: str=Field(min_length=2,max_length=150)
    category: Category
    price: int=Field(gt=0,le=1000000)
    original_price: int=Field(gt=0,le=1000000)
    duration: int=Field(ge=10,le=720)
    rating: float=Field(default=0,ge=0,le=5)
    reviews: int=Field(default=0,ge=0)
    image: str=Field(pattern=r"^/images/[a-z]+\.webp$")
    description: str=Field(min_length=5,max_length=2000)
    active: bool=True
    @model_validator(mode="after")
    def validate_cost(self):
        if self.original_price<self.price: raise ValueError("Original price must be at least the selling price")
        return self

class ServiceOut(ServiceInput):
    model_config=ConfigDict(from_attributes=True)
    id:int

class CartItem(BaseModel):
    service_id:int=Field(gt=0)
    quantity:int=Field(ge=1,le=10)

class BookingCreate(BaseModel):
    items:list[CartItem]=Field(min_length=1,max_length=20)
    area:Area
    address:str=Field(min_length=8,max_length=500)
    phone:str=Field(pattern=r"^[0-9]{10}$")
    date:Date
    slot:Slot
    payment:Literal["cash"]="cash"

class CustomerUpdate(BaseModel):
    status:Literal["cancelled"]|None=None
    date:Date|None=None
    slot:Slot|None=None

class AdminUpdate(BaseModel):
    status:Status|None=None
    provider:str|None=Field(default=None,max_length=254)

class ProviderUpdate(BaseModel):
    status:Literal["in_progress","completed"]

class ReviewInput(BaseModel):
    rating:int=Field(ge=1,le=5)
    comment:str=Field(default="",max_length=1000)
