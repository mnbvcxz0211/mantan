# 代码重构：类名和字段名修改，保持数据结构不变
from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional, List
from datetime import datetime


# User Models
class AccountBase(BaseModel):
    username: str = Field(..., min_length=3)
    email: EmailStr


class AccountRegistration(AccountBase):
    password: str = Field(..., min_length=6)


class AccountInfo(AccountBase):
    id: str
    created_at: datetime = Field(alias="createdAt")

    class Config:
        populate_by_name = True


class StoredAccount(AccountBase):
    id: str
    hashed_password: str
    created_at: datetime


# Auth Models
class AuthToken(BaseModel):
    token: str
    user: AccountInfo


class CredentialsSubmission(BaseModel):
    email: EmailStr
    password: str


# Media Models
class ContentMetadata(BaseModel):
    description: Optional[str] = Field(None, max_length=500)
    tags: Optional[List[str]] = None


class ContentUpload(ContentMetadata):
    pass


class ContentModification(ContentMetadata):
    pass


class ContentInfo(ContentMetadata):
    id: str
    user_id: str = Field(alias="userId")
    file_name: str = Field(alias="fileName")
    original_file_name: str = Field(alias="originalFileName")
    media_type: str = Field(alias="mediaType")
    file_size: int = Field(alias="fileSize")
    mime_type: str = Field(alias="mimeType")
    blob_url: str = Field(alias="blobUrl")
    thumbnail_url: Optional[str] = Field(None, alias="thumbnailUrl")
    uploaded_at: datetime = Field(alias="uploadedAt")
    updated_at: datetime = Field(alias="updatedAt")

    class Config:
        populate_by_name = True


class StoredContent(BaseModel):
    id: str
    user_id: str
    file_name: str
    original_file_name: str
    media_type: str
    file_size: int
    mime_type: str
    blob_url: str
    thumbnail_url: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[List[str]] = None
    uploaded_at: datetime
    updated_at: datetime


class ContentListResult(BaseModel):
    items: List[ContentInfo]
    total: int
    page: int
    page_size: int = Field(alias="pageSize")

    class Config:
        populate_by_name = True


# Error Models
class ErrorInfo(BaseModel):
    code: str
    message: str
    details: Optional[str] = None


class ErrorPayload(BaseModel):
    error: ErrorInfo
