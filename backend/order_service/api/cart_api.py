import uuid
from typing import Annotated
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from order_service.database import get_db
from order_service.schemas.cart import (
    CartItemAdd,
    CartItemOut,
    CartItemUpdate,
    CartSummaryOut
)
from order_service.service.cart import CartService
from security.token import get_current_user_id

router = APIRouter(prefix="/cart", tags=['cart'])

def get_cart_service(db: Annotated[AsyncSession, Depends(get_db)]) -> CartService:
    return CartService(db)

@router.get("", response_model=CartSummaryOut)
async def get_cart(
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    service: Annotated[CartService, Depends(get_cart_service)],
):
    return await service.get_user_cart(user_id)


@router.post("/items", response_model=CartItemOut, status_code=status.HTTP_201_CREATED)
async def add_cart_item(
    item: CartItemAdd,
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    service: Annotated[CartService, Depends(get_cart_service)],
):
    return await service.add_to_cart(user_id=user_id, data=item)

@router.patch("/items/{item_id}", response_model=CartItemOut)
async def update_cart_item(
    item_id: uuid.UUID,
    body: CartItemUpdate,
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    service: Annotated[CartService, Depends(get_cart_service)],
):
    return await service.update_quantity(user_id=user_id, item_id=item_id, data=body)

@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_cart_item(
    item_id: uuid.UUID,
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    service: Annotated[CartService, Depends(get_cart_service)],
):
    await service.remove_item(user_id=user_id, item_id=item_id)

