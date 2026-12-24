"""What callers send, and what they get back."""

from pydantic import BaseModel, ConfigDict


class BookingRequest(BaseModel):
    slot: str
    service: str
    name: str
    phone: str


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    slot: str
    service: str
    name: str
    phone: str
    status: str
    created_at: str
    cancelled_at: str | None
