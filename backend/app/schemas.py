import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models import TokenSource, TokenStatus

PatientName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class DoctorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    specialty: str
    room: str


class QueueSnapshot(BaseModel):
    type: Literal["snapshot"] = "snapshot"
    doctor: DoctorOut
    service_date: date
    now_serving: int | None
    next_tokens: list[int]
    waiting_count: int
    average_consult_minutes: float


class TokenCreate(BaseModel):
    name: PatientName
    doctor_id: int


class WalkInCreate(BaseModel):
    name: PatientName


class TokenStatusOut(BaseModel):
    public_id: uuid.UUID
    number: int
    status: TokenStatus
    service_date: date
    is_today: bool
    doctor: DoctorOut
    people_ahead: int
    estimated_wait_minutes: int


class StaffTokenOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    public_id: uuid.UUID
    number: int
    patient_name: str
    status: TokenStatus
    source: TokenSource
    created_at: datetime
    called_at: datetime | None
    finished_at: datetime | None


class LoginIn(BaseModel):
    password: str


class LoginOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
