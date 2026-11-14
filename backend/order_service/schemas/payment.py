import uuid
from datetime import datetime
from typing import List
from pydantic import BaseModel, ConfigDict, Field


class PaymentTransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID
    external_transaction_id: str
    currency: str
    price: int
    created_at: datetime


class PaymentCreateRequest(BaseModel):
    order_id: uuid.UUID
    currency: str = Field("RUB", max_length=20)