from fastapi import HTTPException, status, UploadFile



class FileValidatorInterface:
    """Подсистема валидации формата, размера и лимитов прикрепляемых файлов"""

    ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
    ALLOWED_VIDEO_TYPES = {"video/mp4", "video/webm", "video/quicktime"}
    MAX_FILE_SIZE: int = 20 * 1024 * 1024 # 20 MB
    MAX_FILES: int = 10
    STORAGE_FOLDER: str = "media"

    @classmethod
    def validate_media_type(cls, file: UploadFile) -> str:
        content_type = file.content_type
        if content_type in cls.ALLOWED_IMAGE_TYPES:
            return "image"
        if content_type in cls.ALLOWED_VIDEO_TYPES:
            return "video"
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Недопустимый формат файла. " \
            "Разрешены только фото (JPEG, PNG, WEBP) и видео (MP4, WEBM, MOV)"
        )

    @classmethod
    def validate_file_size(cls, size_in_bytes: int) -> None:
        if size_in_bytes > cls.MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Размер файла превышает максимально допустимый ({cls.MAX_FILE_SIZE // (1024 * 1024)} МБ)"
            )



class FileValidatorReview(FileValidatorInterface):
    MAX_FILES: int = 5
    STORAGE_FOLDER: str = "reviews"

class FileValidatorProduct(FileValidatorInterface):
    MAX_FILES: int = 15
    STORAGE_FOLDER: str = "products"