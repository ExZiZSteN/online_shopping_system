from fastapi import APIRouter

from order_service.api.payment_api import router as payment_router
from order_service.api.order_api import router as order_router
from order_service.api.cart_api import router as cart_router

router = APIRouter()

router.include_router(payment_router)
router.include_router(order_router)
router.include_router(cart_router)