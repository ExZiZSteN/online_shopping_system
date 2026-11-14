import uuid
from datetime import datetime
from typing import List
from pydantic import BaseModel, ConfigDict, Field



class CartItemAdd(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(..., ge=1)


class CartItemUpdate(BaseModel):
    quantity: int = Field(..., ge=1)


class CartItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    product_id: uuid.UUID
    price: int
    quantity: int
    added_at: datetime


class CartSummaryOut(BaseModel):
    items: List[CartItemOut]
    total_items: int
    total_price: int
