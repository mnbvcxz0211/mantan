# 代码重构：函数名和变量名修改，保持业务逻辑不变
from fastapi import UploadFile, HTTPException, status
from PIL import Image
import io
from typing import Optional
from config import app_settings
import logging

log_handler = logging.getLogger(__name__)


def check_upload_file_type(uploaded_file: UploadFile) -> str:
    """
    Validate file type and return media type (image or video)
    """
    mime_type = uploaded_file.content_type.lower()

    if mime_type in app_settings.image_mimetypes_as_list:
        return "image"
    elif mime_type in app_settings.video_mimetypes_as_list:
        return "video"
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type '{mime_type}' is not allowed. Allowed types: {app_settings.permitted_image_mimetypes}, {app_settings.permitted_video_mimetypes}",
        )


def check_upload_file_size(uploaded_file: UploadFile, size_limit: int = None) -> int:
    """
    Validate file size and return size in bytes
    """
    if size_limit is None:
        size_limit = app_settings.upload_size_in_bytes

    # Read file to get size
    uploaded_file.file.seek(0, 2)  # Seek to end
    total_bytes = uploaded_file.file.tell()
    uploaded_file.file.seek(0)  # Seek back to beginning

    if total_bytes > size_limit:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size ({total_bytes / (1024 * 1024):.2f} MB) exceeds maximum allowed size ({size_limit / (1024 * 1024):.0f} MB)",
        )

    return total_bytes


def create_thumbnail_from_image(raw_image_data: bytes, dimensions: tuple = (300, 300)) -> Optional[bytes]:
    """
    Generate thumbnail from image data
    Returns thumbnail as bytes or None if failed
    """
    try:
        # Open image
        source_image = Image.open(io.BytesIO(raw_image_data))

        # Convert RGBA to RGB if necessary
        if source_image.mode in ("RGBA", "LA", "P"):
            rgb_background = Image.new("RGB", source_image.size, (255, 255, 255))
            if source_image.mode == "P":
                source_image = source_image.convert("RGBA")
            rgb_background.paste(source_image, mask=source_image.split()[-1] if source_image.mode == "RGBA" else None)
            source_image = rgb_background

        # Generate thumbnail
        source_image.thumbnail(dimensions, Image.Resampling.LANCZOS)

        # Save to bytes
        byte_stream = io.BytesIO()
        source_image.save(byte_stream, format="JPEG", quality=85, optimize=True)
        byte_stream.seek(0)

        return byte_stream.read()

    except Exception as error:
        log_handler.error(f"Failed to generate thumbnail: {error}")
        return None


def convert_bytes_to_readable_size(total_bytes: int) -> str:
    """Format file size in human-readable format"""
    for size_unit in ["B", "KB", "MB", "GB"]:
        if total_bytes < 1024.0:
            return f"{total_bytes:.2f} {size_unit}"
        total_bytes /= 1024.0
    return f"{total_bytes:.2f} TB"
