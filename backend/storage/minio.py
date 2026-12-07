import os
import uuid
from pathlib import Path
from typing import Optional, Type
from fastapi import UploadFile
from minio import Minio
from storage.file_validator import FileValidatorInterface


class MinioStorageSubSystem:
    """Подсистема взаимодействия с MinIO"""

    def __init__(self, file_validator: Optional[Type[FileValidatorInterface]]) -> None:
        self.endpoint = os.getenv("MINIO_ENDPOINT")
        self.access_key= os.getenv("MINIO_ACCESS_KEY")
        self.secret_key = os.getenv("MINIO_SECRET_KEY")
        self.bucket_name = os.getenv("MINIO_BUCKET_NAME")
        self.secure = os.getenv("MINIO_SECURE").lower() == "true"
        self.file_validator = file_validator or FileValidatorInterface
        self.client = Minio(
            endpoint=self.endpoint,
            access_key=self.access_key,
            secret_key=self.secret_key,
            secure=self.secure,
        )
        self._ensure_bucket_exists()


    def _ensure_bucket_exists(self) -> None:
        try:
            if not self.client.bucket_exists(self.bucket_name):
                self.client.make_bucket(self.bucket_name)
        except Exception:
            pass


    def upload_file_stream(self, upload_file: UploadFile, subfolder: Optional[str] = None) -> str:
        """Загружает файл в бакет MinIO и возвращает сгенерированное имя объекта"""
        self.file_validator.validate_media_type(upload_file)
        
        file_size = upload_file.size or 0
        if file_size > 0:
            self.file_validator.validate_file_size(file_size)

        file_ext = Path(upload_file.filename or "").suffix.lower()
        folder = subfolder or self.file_validator.STORAGE_FOLDER
        unique_object_name = f"{folder}/{uuid.uuid4()}{file_ext}"


        upload_file.file.seek(0)

        self.client.put_object(
            bucket_name=self.bucket_name,
            object_name=unique_object_name,
            data=upload_file.file,
            length=file_size if file_size > 0 else -1,
            part_size=10 * 1024 * 1024 if file_size <= 0 else 0,
            content_type=upload_file.content_type,
        )
        return unique_object_name


    def remove_object(self, object_name: str) -> None:
        """Удаляет файл из MinIO при сбое в БД."""
        try:
            self.client.remove_object(self.bucket_name, object_name)
        except Exception:
            pass


    def get_file_url(self, object_name: str) -> str:
        return f"{'https' if self.secure else 'http'}://{self.endpoint}/{self.bucket_name}/{object_name}"