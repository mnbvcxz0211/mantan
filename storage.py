# 代码重构：类名 BlobStorageClient → CloudFileStore, 方法名和变量名全改
from azure.storage.blob import BlobServiceClient, generate_blob_sas, BlobSasPermissions, ContentSettings
from datetime import datetime, timedelta
from typing import Optional, BinaryIO
from config import app_settings
import logging
import os
import uuid

log_handler = logging.getLogger(__name__)


class CloudFileStore:
    def __init__(self):
        self.service_client = BlobServiceClient.from_connection_string(
            app_settings.storage_connection_str
        )
        self.container_id = app_settings.storage_container_id
        self.container_accessor = None

    def initialize(self):
        """Initialize blob container"""
        try:
            self.container_accessor = (
                self.service_client.get_container_client(self.container_id)
            )
            if not self.container_accessor.exists():
                self.container_accessor.create_container()
                log_handler.info(f"Container '{self.container_id}' created")
            else:
                log_handler.info(f"Container '{self.container_id}' already exists")
        except Exception as error:
            log_handler.error(f"Failed to initialize blob storage: {error}")
            raise

    def upload_file(
        self, file_data: BinaryIO, owner_id: str, source_filename: str, mime_type: str
    ) -> tuple[str, str]:
        """
        Upload file to blob storage
        Returns: (blob_name, blob_url)
        """
        try:
            file_ext = os.path.splitext(source_filename)[1]
            timestamp_str = datetime.utcnow().strftime("%Y%m%d%H%M%S")
            random_id = str(uuid.uuid4())[:8]
            storage_name = f"{owner_id}/{timestamp_str}_{random_id}{file_ext}"

            blob_accessor = self.service_client.get_blob_client(
                container=self.container_id, blob=storage_name
            )

            blob_accessor.upload_blob(
                file_data,
                content_settings=ContentSettings(content_type=mime_type),
                overwrite=True,
            )

            secure_url = self._construct_sas_url(storage_name)

            log_handler.info(f"File uploaded successfully: {storage_name}")
            return storage_name, secure_url

        except Exception as error:
            log_handler.error(f"Failed to upload file: {error}")
            raise

    def delete_file(self, storage_name: str) -> bool:
        """Delete file from blob storage"""
        try:
            blob_accessor = self.service_client.get_blob_client(
                container=self.container_id, blob=storage_name
            )
            blob_accessor.delete_blob()
            log_handler.info(f"File deleted successfully: {storage_name}")
            return True
        except Exception as error:
            log_handler.error(f"Failed to delete file: {error}")
            return False

    def _construct_sas_url(
        self, storage_name: str, valid_hours: int = 24 * 365
    ) -> str:
        """Generate blob URL with SAS token"""
        try:
            conn_parts = {
                segment.split("=", 1)[0]: segment.split("=", 1)[1]
                for segment in app_settings.storage_connection_str.split(";")
                if "=" in segment
            }
            account_id = conn_parts.get("AccountName")
            access_key = conn_parts.get("AccountKey")

            sas_token = generate_blob_sas(
                account_name=account_id,
                account_key=access_key,
                container_name=self.container_id,
                blob_name=storage_name,
                permission=BlobSasPermissions(read=True),
                expiry=datetime.utcnow() + timedelta(hours=valid_hours),
            )

            full_url = f"https://{account_id}.blob.core.windows.net/{self.container_id}/{storage_name}?{sas_token}"
            return full_url

        except Exception as error:
            log_handler.error(f"Failed to generate SAS URL: {error}")
            return f"https://{account_id}.blob.core.windows.net/{self.container_id}/{storage_name}"

    def get_blob_url(self, storage_name: str) -> str:
        """Get blob URL with SAS token"""
        return self._construct_sas_url(storage_name)


# Global instance
file_storage = CloudFileStore()
