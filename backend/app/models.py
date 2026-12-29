import enum
import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Index, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class TokenStatus(enum.StrEnum):
    WAITING = "waiting"
    SERVING = "serving"
    DONE = "done"
    SKIPPED = "skipped"


class TokenSource(enum.StrEnum):
    ONLINE = "online"
    WALK_IN = "walk_in"


def _enum(cls: type[enum.StrEnum], name: str) -> Enum:
    return Enum(
        cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=16,
        values_callable=lambda members: [m.value for m in members],
    )


class Doctor(Base):
    __tablename__ = "doctors"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    specialty: Mapped[str] = mapped_column(String(120))
    room: Mapped[str] = mapped_column(String(40))


class Token(Base):
    __tablename__ = "tokens"
    __table_args__ = (
        UniqueConstraint("doctor_id", "service_date", "number", name="uq_token_doctor_date_number"),
        Index(
            "uq_one_serving_per_doctor",
            "doctor_id",
            unique=True,
            postgresql_where=text("status = 'serving'"),
        ),
        Index("ix_token_doctor_finished", "doctor_id", "finished_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    public_id: Mapped[uuid.UUID] = mapped_column(unique=True, default=uuid.uuid4)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctors.id"))
    service_date: Mapped[date] = mapped_column(Date)
    number: Mapped[int]
    patient_name: Mapped[str] = mapped_column(String(80))
    status: Mapped[TokenStatus] = mapped_column(
        _enum(TokenStatus, "token_status"), default=TokenStatus.WAITING
    )
    source: Mapped[TokenSource] = mapped_column(
        _enum(TokenSource, "token_source"), default=TokenSource.ONLINE
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    called_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
