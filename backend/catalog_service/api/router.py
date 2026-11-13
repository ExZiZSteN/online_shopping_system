from fastapi import APIRouter
from catalog_service.api.product_api import router as product_router
from catalog_service.api.category_api import router as category_router

router = APIRouter()
router.include_router(product_router)
router.include_router(category_router)