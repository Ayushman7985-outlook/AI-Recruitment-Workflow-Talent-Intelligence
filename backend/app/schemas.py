from datetime import date, datetime
from pydantic import BaseModel, EmailStr, ConfigDict, Field
from typing import Optional

class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8)
class UserOut(BaseModel):
    id: int; name: str; email: EmailStr
    model_config = ConfigDict(from_attributes=True)
class Token(BaseModel):
    access_token: str; token_type: str = "bearer"; user: UserOut
class LoginIn(BaseModel):
    email: EmailStr; password: str
class ApplicationIn(BaseModel):
    company: str = Field(min_length=1, max_length=160)
    role: str = Field(min_length=1, max_length=160)
    location: Optional[str] = None
    job_url: Optional[str] = None
    salary: Optional[str] = None
    status: str = "Applied"
    applied_date: date = Field(default_factory=date.today)
    deadline: Optional[date] = None
    job_description: Optional[str] = None
    notes: Optional[str] = None
class ApplicationOut(ApplicationIn):
    id: int; user_id: int; created_at: datetime
    model_config = ConfigDict(from_attributes=True)
class TaskIn(BaseModel):
    title: str; application_id: Optional[int] = None; due_date: Optional[date] = None; priority: str = "Medium"; completed: bool = False
class TaskOut(TaskIn):
    id: int; user_id: int
    model_config = ConfigDict(from_attributes=True)
class ContactIn(BaseModel):
    name: str; role: Optional[str] = None; email: Optional[EmailStr] = None; notes: Optional[str] = None
class ContactOut(ContactIn):
    id: int; application_id: int
    model_config = ConfigDict(from_attributes=True)
