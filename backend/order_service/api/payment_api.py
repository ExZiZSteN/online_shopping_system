import uuid
from typing import Annotated
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from order_service.database import get_db
from order_service.schemas.payment import PaymentCreateRequest, PaymentTransactionOut
from order_service.service.order import OrderService
from security.token import get_current_user_id


router = APIRouter(prefix="/payments", tags=['payments'])

def get_order_service(db: Annotated[AsyncSession, Depends(get_db)]) -> OrderService:
    return OrderService(db)

@router.post("/", response_model=PaymentTransactionOut, status_code=status.HTTP_201_CREATED)
async def pay_for_order(
    body: PaymentCreateRequest,
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    service: Annotated[OrderService, Depends(get_order_service)]
):
    return await service.process_payment(
        order_id=body.order_id,
        user_id=user_id,
        currency=body.currency,
    )

