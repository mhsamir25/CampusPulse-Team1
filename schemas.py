from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserPublic(BaseModel):
    id: int
    email: str
    role: str


class Token(BaseModel):
    access_token: str
    token_type: str

class EventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str
    description: str
    venue: str


class RegistrationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: int