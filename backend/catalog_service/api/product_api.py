import uuid
from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, Query, status, UploadFile, File as FastAPIFile
from sqlalchemy.ext.asyncio import AsyncSession

from catalog_service.database import get_db
from catalog_service.schemas.product import ProductCreateSchema, ProductOut, AddReviewRequest
from catalog_service.service.product import ProductService
from catalog_service.service.file import ProductFileFacade
from storage.schemas.file import FileOut
from security.token import get_current_user_id


router = APIRouter(prefix="/products", tags=["products"])

def get_product_service(db: Annotated[AsyncSession, Depends(get_db)]) -> ProductService:
    return ProductService(db)

def get_product_file_facade(db: Annotated[AsyncSession, Depends(get_db)]) -> ProductFileFacade:
    return ProductFileFacade(db)

@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
async def create_product(
    body: ProductCreateSchema,
    seller_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    service: Annotated[ProductService, Depends(get_product_service)],
):
    return await service.create_product(seller_id=seller_id, data=body)

@router.get("", response_model=List[ProductOut])
async def list_products(
    user_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    category_id: Optional[int] = Query(None, description="Фильтр по категории"),
    min_price: Optional[float] = Query(None, description="Минимальная цена"),
    max_price: Optional[float] = Query(None, description="Максимальная цена"),
    service: Annotated[ProductService, Depends(get_product_service)] = None,
):
    return await service.get_recommendations(user_id=user_id, category_id=category_id, min_price=min_price, max_price=max_price)


@router.get("/{product_id}", response_model=ProductOut)
async def get_product_details(
    product_id: uuid.UUID,
    service: Annotated[ProductService, Depends(get_product_service)],
):
    return await service.get_product_by_id(product_id)

@router.get("/{product_id}/rendered-variants")
async def get_product_variants_rendered(
    product_id: uuid.UUID,
    service: Annotated[ProductService, Depends(get_product_service)],
):
    return await service.render_product_variants_flyweight(product_id)


@router.post(
    "/{product_id}/media",
    response_model=FileOut,
    status_code=status.HTTP_201_CREATED,
    summary="Прикрепить фото или видео к карточке товара (максимум 15)",
)
async def attach_media_to_product(
    product_id: uuid.UUID,
    file: Annotated[UploadFile, FastAPIFile(...)],
    seller_id: Annotated[uuid.UUID, Depends(get_current_user_id)],
    file_facade: Annotated[ProductFileFacade, Depends(get_product_file_facade)],
):
    return await file_facade.upload_product_media(owner_id=seller_id, product_id=product_id, upload_file=file)


@router.get(
    "/{product_id}/media",
    response_model=List[FileOut],
    summary="Получить список фото/видео карточки товара",
)
async def get_product_media(
        product_id: uuid.UUID,
        file_facade: Annotated[ProductFileFacade, Depends(get_product_file_facade)],
):
    return await file_facade.get_product_attachments(product_id)


@router.patch("/{product_id}/add_review", status_code=status.HTTP_204_NO_CONTENT)
async def add_review_to_product(
    product_id: uuid.UUID,
    body: AddReviewRequest,
    service: Annotated[ProductService, Depends(get_product_service)],
):
    await service.add_review_to_product(product_id=product_id, review_id=body.review_id)