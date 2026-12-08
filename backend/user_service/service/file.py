import os
import uuid
from pathlib import Path
from typing import List, Optional

from minio import Minio
from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from storage.file_validator import FileValidatorReview
from storage.minio import MinioStorageSubSystem
from storage.schemas.file import FileOut
from user_service.models.file import File
from user_service.models.reviews import Review

class FileRepositorySubsystem:
    """Репозиторий метаданных в PostgreSql"""
    def  __init__(self, db: AsyncSession):
        self.db = db


    async def get_review(self, review_id: uuid.UUID) -> Optional[Review]:
        stmt = select(Review).where(Review.id == review_id)
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()


    async def count_review_files(self, review_id: uuid.UUID) -> int:
        stmt = select(func.count(File.id)).where(File.review_id == review_id)
        res = await self.db.execute(stmt)
        return res.scalar() or 0


    async def save_file_record(self, owner_id: uuid.UUID, review_id: uuid.UUID, filename: str) -> File:
        file_record = File(
            owner_id=owner_id,
            filename=filename,
            review_id= review_id,
        )
        self.db.add(file_record)
        await self.db.commit()
        await self.db.refresh(file_record)
        return file_record


    async def get_review_files(self, review_id: uuid.UUID) -> List[File]:
        stmt = select(File).where(File.review_id == review_id)
        res = await self.db.execute(stmt)
        return list(res.scalars().all())



class FileReviewFacade:
    def __init__(self, db: AsyncSession):
        self.validator = FileValidatorReview()
        self.storage = MinioStorageSubSystem(file_validator=FileValidatorReview)
        self.repository = FileRepositorySubsystem(db)


    async def upload_review_media(
            self,
            owner_id: uuid.UUID,
            review_id: uuid.UUID,
            upload_file: UploadFile,
    ) -> File:
        
        review = await self.repository.get_review(review_id)
        if not review:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Отзыв не найден")
        if review.user_id != owner_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Нельзя прикрепить медиафайлы к чужому отзыву",
            )

        current_count = await self.repository.count_review_files(review_id)
        if current_count >= self.validator.MAX_FILES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"К отзыву нельзхя прикрепить больше {self.validator.MAX_FILES} фото/видео",
            )

        self.validator.validate_media_type(upload_file)

        saved_object_name = self.storage.upload_file_stream(upload_file)
        file_url = self.storage.get_file_url(saved_object_name)

        try:
            db_file = await self.repository.save_file_record(
                owner_id=owner_id,
                review_id=review.id,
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

    async def get_review_attachments(self, review_id: uuid.UUID) -> List[FileOut]:
        files = await self.repository.get_review_files(review_id)

        return [
            FileOut(
                id=file.id,
                owner_id=file.owner_id,
                url=self.storage.get_file_url(file),
                filename=file.filename,
                created_at=file.created_at,
            )
            for file in files
        ]