# 代码重构:变量名、函数名、类名全改,保持媒体路由逻辑不变
from fastapi import APIRouter, HTTPException, status, Depends, UploadFile, File, Form, Query
from typing import Optional, List
from models import ContentInfo, ContentModification, ContentListResult
from auth import extract_authenticated_user_id
from database import database_client
from storage import file_storage
from utils import check_upload_file_type, check_upload_file_size, create_thumbnail_from_image
from datetime import datetime
import uuid
import json
import logging

log_handler = logging.getLogger(__name__)

media_router = APIRouter(prefix="/media", tags=["Media Management"])


@media_router.post("", response_model=ContentInfo, status_code=status.HTTP_201_CREATED)
async def handle_upload(
    file: UploadFile = File(...),
    description: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),
    owner_id: str = Depends(extract_authenticated_user_id),
):
    """
    Upload a new image or video file
    """
    try:
        # Validate file type
        content_type = check_upload_file_type(file)

        # Validate file size
        total_bytes = check_upload_file_size(file)

        # Parse tags if provided
        parsed_tags = None
        if tags:
            try:
                parsed_tags = json.loads(tags)
                if not isinstance(parsed_tags, list):
                    raise ValueError("Tags must be an array")
            except json.JSONDecodeError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid tags format. Must be a JSON array.",
                )

        # Read file content
        raw_data = await file.read()
        await file.seek(0)

        # Upload to blob storage
        storage_name, secure_url = file_storage.upload_file(
            file.file, owner_id, file.filename, file.content_type
        )

        # Generate thumbnail for images
        preview_url = None
        if content_type == "image":
            preview_data = create_thumbnail_from_image(raw_data)
            if preview_data:
                try:
                    import io
                    preview_file = io.BytesIO(preview_data)
                    preview_storage_name, preview_url = file_storage.upload_file(
                        preview_file,
                        owner_id,
                        f"thumb_{file.filename}",
                        "image/jpeg",
                    )
                except Exception as error:
                    log_handler.warning(f"Failed to upload thumbnail: {error}")

        # Create media document
        content_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat()
        content_document = {
            "id": content_id,
            "userId": owner_id,
            "fileName": storage_name,
            "originalFileName": file.filename,
            "mediaType": content_type,
            "fileSize": total_bytes,
            "mimeType": file.content_type,
            "blobUrl": secure_url,
            "thumbnailUrl": preview_url,
            "description": description,
            "tags": parsed_tags,
            "uploadedAt": timestamp,
            "updatedAt": timestamp,
        }

        # Save to database
        uploaded_content = database_client.create_media(content_document)

        # Return response
        return ContentInfo(**uploaded_content)

    except HTTPException:
        raise
    except Exception as error:
        log_handler.error(f"Upload error: {error}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload media: {str(error)}",
        )


@media_router.get("/search", response_model=ContentListResult, status_code=status.HTTP_200_OK)
async def handle_search(
    search_text: str = Query(..., min_length=1, alias="query"),
    page_number: int = Query(1, ge=1, alias="page"),
    items_per_page: int = Query(20, ge=1, le=100, alias="pageSize"),
    owner_id: str = Depends(extract_authenticated_user_id),
):
    """
    Search media files by filename, description, or tags
    """
    try:
        results, total_count = database_client.search_media(
            owner_id=owner_id, search_text=search_text, page_number=page_number, items_per_page=items_per_page
        )

        content_collection = [ContentInfo(**item) for item in results]

        return ContentListResult(
            items=content_collection, total=total_count, page=page_number, pageSize=items_per_page
        )

    except Exception as error:
        log_handler.error(f"Search media error: {error}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to search media",
        )


@media_router.get("", response_model=ContentListResult, status_code=status.HTTP_200_OK)
async def fetch_content_list(
    page_number: int = Query(1, ge=1, alias="page"),
    items_per_page: int = Query(20, ge=1, le=100, alias="pageSize"),
    content_filter: Optional[str] = Query(None, regex="^(image|video)$", alias="mediaType"),
    owner_id: str = Depends(extract_authenticated_user_id),
):
    """
    Retrieve paginated list of user's media files
    """
    try:
        results, total_count = database_client.get_user_media(
            owner_id=owner_id, page_number=page_number, items_per_page=items_per_page, content_type=content_filter
        )

        content_collection = [ContentInfo(**item) for item in results]

        return ContentListResult(
            items=content_collection, total=total_count, page=page_number, pageSize=items_per_page
        )

    except Exception as error:
        log_handler.error(f"Get media list error: {error}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve media list",
        )


@media_router.get("/{media_id}", response_model=ContentInfo, status_code=status.HTTP_200_OK)
async def fetch_content_details(
    media_id: str,
    owner_id: str = Depends(extract_authenticated_user_id),
):
    """
    Retrieve details of a specific media file
    """
    try:
        content_item = database_client.get_media_by_id(media_id, owner_id)

        if not content_item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Media not found"
            )

        # Verify ownership
        if content_item["userId"] != owner_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to access this media",
            )

        return ContentInfo(**content_item)

    except HTTPException:
        raise
    except Exception as error:
        log_handler.error(f"Get media error: {error}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve media",
        )


@media_router.put("/{media_id}", response_model=ContentInfo, status_code=status.HTTP_200_OK)
async def modify_content_metadata(
    media_id: str,
    modification_data: ContentModification,
    owner_id: str = Depends(extract_authenticated_user_id),
):
    """
    Update description and tags of a media file
    """
    try:
        # Get existing media
        content_item = database_client.get_media_by_id(media_id, owner_id)

        if not content_item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Media not found"
            )

        # Verify ownership
        if content_item["userId"] != owner_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to update this media",
            )

        # Prepare updates
        changes = {"updatedAt": datetime.utcnow().isoformat()}

        if modification_data.description is not None:
            changes["description"] = modification_data.description

        if modification_data.tags is not None:
            changes["tags"] = modification_data.tags

        # Update in database
        modified_content = database_client.update_media(media_id, owner_id, changes)

        return ContentInfo(**modified_content)

    except HTTPException:
        raise
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        )
    except Exception as error:
        log_handler.error(f"Update media error: {error}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update media",
        )


@media_router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_content(
    media_id: str,
    owner_id: str = Depends(extract_authenticated_user_id),
):
    """
    Delete a media file and its metadata
    """
    try:
        # Get existing media
        content_item = database_client.get_media_by_id(media_id, owner_id)

        if not content_item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Media not found"
            )

        # Verify ownership
        if content_item["userId"] != owner_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to delete this media",
            )

        # Delete from blob storage
        file_storage.delete_file(content_item["fileName"])

        # Delete thumbnail if exists
        if content_item.get("thumbnailUrl"):
            # Extract blob name from thumbnail URL
            try:
                preview_storage_name = content_item["fileName"].replace(
                    content_item["originalFileName"].split("/")[-1],
                    f"thumb_{content_item['originalFileName'].split('/')[-1]}",
                )
                file_storage.delete_file(preview_storage_name)
            except Exception as error:
                log_handler.warning(f"Failed to delete thumbnail: {error}")

        # Delete from database
        database_client.delete_media(media_id, owner_id)

        return None

    except HTTPException:
        raise
    except Exception as error:
        log_handler.error(f"Delete media error: {error}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete media",
        )
