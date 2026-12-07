import uuid
from typing import Annotated, List

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession


from catalog_service.database import get_db
from catalog_service.schemas.category import CategoryCreate, CategoryOut, ProductCategoryUpdate
from catalog_service.schemas.product import ProductOut
from catalog_service.service.category import CategoryService
from security.token import get_current_user_id

router = APIRouter(prefix="/categories", tags=["categories"])


def get_category_service(db: Annotated[AsyncSession, Depends(get_db)]) -> CategoryService:
    return CategoryService(db)


@router.get("", response_model=List[CategoryOut])
async def list_categories(service: Annotated[CategoryService, Depends(get_category_service)]):
    return await service.get_all_categories()


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
async def create_category(
    body: CategoryCreate,
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    service: Annotated[CategoryService, Depends(get_category_service)],
):
    return await service.create_category(data=body)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    category_id: int,
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    service: Annotated[CategoryService, Depends(get_category_service)],
):
    await service.delete_category(category_id)


@router.patch("/products/{product_id}/category", response_model=ProductOut)
async def update_product_category(
    product_id: uuid.UUID,
    body: ProductCategoryUpdate,
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    service: Annotated[CategoryService, Depends(get_category_service)]
):

    return await service.change_product_category(
        product_id=product_id,
        new_category_id=body.category_id,
        current_user_id=user_id,
    )