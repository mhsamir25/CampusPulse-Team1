import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import Session, select
from sqlalchemy.exc import IntegrityError
from database import create_db_and_tables, get_session
from models import User, Event, Registration
from schemas import UserCreate, UserPublic, Token
from auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
)
from schemas import (
    UserCreate,
    UserPublic,
    Token,
    EventCreate,
    RegistrationCreate,
)

DEFAULT_ROLE = os.environ["DEFAULT_ROLE"]
if DEFAULT_ROLE not in {"student", "resident"}:
    raise ValueError("Invalid default role")


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    yield


app = FastAPI(lifespan=lifespan)


@app.post("/register", response_model=UserPublic, status_code=201)
def register(data: UserCreate, session: Session = Depends(get_session)):
    user = User(
        email=data.email.strip().lower(),
        password_hash=hash_password(data.password),
        role=DEFAULT_ROLE,
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, "Email already registered")
    session.refresh(user)
    return user


@app.post("/login", response_model=Token)
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    session: Session = Depends(get_session),
):
    email = form.username.strip().lower()
    user = session.exec(select(User).where(User.email == email)).first()
    if user is None or not verify_password(form.password, user.password_hash):
        raise HTTPException(
            401,
            "Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
    }


@app.get("/me", response_model=UserPublic)
def read_profile(current_user: User = Depends(get_current_user)):
    return current_user


@app.post("/events", response_model=Event, status_code=201)
def create_event(data: EventCreate, current_user: User = Depends(get_current_user),session: Session = Depends(get_session)):

    if current_user.role != "organizer":
        raise HTTPException(403, "Organizers only")
    record = Event(**data.model_dump(), organizer_id=current_user.id)
    session.add(record)
    session.commit()
    session.refresh(record)
    return record

@app.get("/events", response_model=list[Event])
def list_events(session: Session = Depends(get_session)):
    return session.exec(select(Event)).all()

@app.put("/events/{event_id}", response_model=Event)
def update_event(
    event_id: int,
    data: EventCreate,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    if current_user.role != "organizer":
        raise HTTPException(403, "Organizers only")
    record = session.get(Event, event_id)
    if record is None:
        raise HTTPException(404, "Event not found")
    if record.organizer_id != current_user.id:
        raise HTTPException(403, "Forbidden")
    for key, value in data.model_dump().items():
        setattr(record, key, value)
    session.add(record)
    session.commit()
    session.refresh(record)
    return record

@app.post("/registrations", response_model=Registration, status_code=201)
def register_for_event(
    data: RegistrationCreate,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    if current_user.role != "student":
        raise HTTPException(403, "Students only")
    event = session.get(Event, data.event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    record = Registration(event_id=data.event_id, user_id=current_user.id)
    session.add(record)
    session.commit()
    session.refresh(record)
    return record

@app.get("/registrations", response_model=list[Registration])
def list_my_registrations(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    if current_user.role != "student":
        raise HTTPException(403, "Students only")
    return session.exec(
        select(Registration).where(Registration.user_id == current_user.id)
    ).all()