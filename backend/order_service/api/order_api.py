import uuid
from typing import Annotated, List
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from order_service.database import get_db
from order_service.service.order import OrderService
from order_service.schemas.order import OrderOut
from security.token import get_current_user_id

router = APIRouter(prefix="/orders", tags=["orders"])

def get_order_service(db: Annotated[AsyncSession, Depends(get_db)]) -> OrderService:
    return OrderService(db)


@router.post("/checkout", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
async def checkout(
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    service: Annotated[OrderService, Depends(get_order_service)],
):
    return await service.checkout(user_id)


@router.get("", response_model=List[OrderOut])
async def list_my_orders(
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    service: Annotated[OrderService, Depends(get_order_service)],
):
    return await service.get_user_orders(user_id)


@router.get("/{order_id}", response_model=OrderOut)
async def get_order(
    order_id: uuid.UUID,
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    service: Annotated[OrderService, Depends(get_order_service)],
):
    return await service.get_order_by_id(order_id=order_id, user_id=user_id)


@router.patch("/{order_id}/confirm", response_model=OrderOut)
async def confirm_order(
    order_id: uuid.UUID,
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    service: Annotated[OrderService, Depends(get_order_service)],
):
    return await service.confirm_order(order_id=order_id)


@router.patch("/{order_id}/cancel", response_model=OrderOut)
async def cancel_order(
    order_id: uuid.UUID,
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    service: Annotated[OrderService, Depends(get_order_service)],
):
    return await service.cancel_order(order_id=order_id, user_id=user_id)


@router.patch("/{order_id}/refund", response_model=OrderOut)
async def refund_order(
    order_id: uuid.UUID,
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    service: Annotated[OrderService, Depends(get_order_service)],
):
    return await service.refund_order(order_id=order_id, user_id=user_id)


@router.patch("/{order_id}/ship", response_model=OrderOut)
async def ship_order(
    order_id: uuid.UUID,
    service: Annotated[OrderService, Depends(get_order_service)],
):
    return await service.ship_order(order_id=order_id)


@router.patch("/{order_id}/deliver", response_model=OrderOut)
async def deliver_order(
    order_id: uuid.UUID,
    service: Annotated[OrderService, Depends(get_order_service)],
):
    return await service.deliver_order(order_id=order_id)