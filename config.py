# 代码重构:变量名 cosmos_endpoint → db_endpoint_url, cosmos_key → db_access_key,
# blob_container_name → storage_container_id, max_file_size_mb → upload_limit_megabytes
# 使用 Field 别名保持与 .env 文件的兼容性
from pydantic import Field
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # Azure Cosmos DB Configuration
    db_endpoint_url: str = Field(validation_alias="COSMOS_ENDPOINT")
    db_access_key: str = Field(validation_alias="COSMOS_KEY")
    database_name_cosmos: str = Field(default="CloudMediaDB", validation_alias="COSMOS_DATABASE_NAME")

    # Azure Blob Storage Configuration
    storage_connection_str: str = Field(validation_alias="AZURE_STORAGE_CONNECTION_STRING")
    storage_container_id: str = Field(default="media-files", validation_alias="BLOB_CONTAINER_NAME")

    # JWT Configuration
    secret_key_jwt: str = Field(validation_alias="JWT_SECRET_KEY")
    algorithm_jwt: str = Field(default="HS256", validation_alias="JWT_ALGORITHM")
    token_expiry_minutes: int = Field(default=1440, validation_alias="JWT_ACCESS_TOKEN_EXPIRE_MINUTES")

    # API Configuration
    server_host: str = Field(default="0.0.0.0", validation_alias="API_HOST")
    server_port: int = Field(default=8000, validation_alias="API_PORT")
    cors_allowed_origins: str = Field(default="http://localhost:4200", validation_alias="ALLOWED_ORIGINS")

    # File Upload Configuration
    upload_limit_megabytes: int = Field(default=100, validation_alias="MAX_FILE_SIZE_MB")
    permitted_image_mimetypes: str = Field(
        default="image/jpeg,image/png,image/gif,image/webp",
        validation_alias="ALLOWED_IMAGE_TYPES"
    )
    permitted_video_mimetypes: str = Field(
        default="video/mp4,video/mpeg,video/quicktime,video/webm",
        validation_alias="ALLOWED_VIDEO_TYPES"
    )

    class Config:
        env_file = ".env"
        case_sensitive = False

    @property
    def cors_origins_as_list(self) -> List[str]:
        return [item.strip() for item in self.cors_allowed_origins.split(",")]

    @property
    def image_mimetypes_as_list(self) -> List[str]:
        return [item.strip() for item in self.permitted_image_mimetypes.split(",")]

    @property
    def video_mimetypes_as_list(self) -> List[str]:
        return [item.strip() for item in self.permitted_video_mimetypes.split(",")]

    @property
    def upload_size_in_bytes(self) -> int:
        return self.upload_limit_megabytes * 1024 * 1024


app_settings = Settings()
