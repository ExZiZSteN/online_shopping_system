import os
import uuid
from fastapi import UploadFile, status, HTTPException
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import func, select
from storage.minio import MinioStorageSubSystem
from storage.file_validator import FileValidatorProduct
from storage.schemas.file import FileOut
from catalog_service.service.product import ProductService
from catalog_service.models.product import Product
from catalog_service.models.file import ProductFile


class ProductFileRepositorySubsystem:

    def __init__(self, db: AsyncSession):
        self.db = db
        self.product_service = ProductService(db)

    async def get_product(self, product_id: uuid.UUID) -> Optional[Product]:
        product = await self.product_service.get_product_by_id(product_id)
        return product


    async def count_product_files(self, product_id: uuid.UUID) -> int:
        stmt = select(func.count(ProductFile.id)).where(ProductFile.product_id == product_id)
        res = await self.db.execute(stmt)
        return res.scalar() or 0


    async def save_file_record(
            self,
            owner_id: uuid.UUID,
            product_id: uuid.UUID,
            filename: str,
    ) -> ProductFile:
        file_record = ProductFile(
            owner_id=owner_id,
            product_id=product_id,
            filename=filename,
        )
        self.db.add(file_record)
        await self.db.commit()
        await self.db.refresh(file_record)
        return file_record

    async def get_files_by_product(self, product_id: uuid.UUID) -> List[ProductFile]:
        stmt = select(ProductFile).where(ProductFile.product_id == product_id)
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

class ProductFileFacade:
    def __init__(self, db: AsyncSession):
        self.validator = FileValidatorProduct
        self.storage = MinioStorageSubSystem(file_validator=FileValidatorProduct)
        self.repository = ProductFileRepositorySubsystem(db)

    async def upload_product_media(
            self,
            owner_id: uuid.UUID,
            product_id: uuid.UUID,
            upload_file: UploadFile,
    ) -> FileOut:
        product = await self.repository.get_product(product_id)
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Товар не найден",
            )

        if product.seller_id != owner_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Нельзя прикреплять файлы к чужому товару",
            )

        current_count = await self.repository.count_product_files(product_id)
        if current_count >= self.validator.MAX_FILES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"К карточке товара нельзя прикрепить больше {self.validator.MAX_FILES} фото/видео",
            )


        saved_object_name = self.storage.upload_file_stream(upload_file, subfolder="products")

        file_url = self.storage.get_file_url(saved_object_name)

        try:
            db_file = await self.repository.save_file_record(
                owner_id=owner_id,
                product_id=product_id,
                filename=saved_object_name,
            )
        except Exception:
            self.storage.remove_object(saved_object_name)
            raise

        return FileOut(
            id=db_file.id,
            url=file_url,
            owner_id=db_file.owner_id,
            filename=db_file.filename,
            created_at=db_file.created_at,
        )

    async def get_product_attachments(self, product_id: uuid.UUID) -> List[FileOut]:
        files = await self.repository.get_files_by_product(product_id)

        return [
            FileOut(
                id=file.id,
                url=self.storage.get_file_url(file.filename),
                owner_id=file.owner_id,
                filename=file.filename,
                created_at=file.created_at,
            )
            for file in files
        ]

    