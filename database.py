# 代码重构：类名 CosmosDBClient → DatabaseConnection, 方法名和变量名全改
from azure.cosmos import CosmosClient, exceptions, PartitionKey
from azure.cosmos.container import ContainerProxy
from typing import Optional, List, Dict, Any
from config import app_settings
import logging

log_handler = logging.getLogger(__name__)


class DatabaseConnection:
    def __init__(self):
        self.client_instance = CosmosClient(app_settings.db_endpoint_url, app_settings.db_access_key)
        self.db_instance = None
        self.accounts_container = None
        self.content_container = None

    def initialize(self):
        """Initialize database and containers"""
        try:
            self.db_instance = self.client_instance.create_database_if_not_exists(
                id=app_settings.database_name_cosmos
            )
            log_handler.info(f"Database '{app_settings.database_name_cosmos}' is ready")

            self.accounts_container = self.db_instance.create_container_if_not_exists(
                id="users",
                partition_key=PartitionKey(path="/id"),
                offer_throughput=400,
            )
            log_handler.info("Users container is ready")

            self.content_container = self.db_instance.create_container_if_not_exists(
                id="media",
                partition_key=PartitionKey(path="/userId"),
                offer_throughput=400,
            )
            log_handler.info("Media container is ready")

        except exceptions.CosmosHttpResponseError as error:
            log_handler.error(f"Failed to initialize Cosmos DB: {error}")
            raise

    def create_user(self, account_data: dict) -> dict:
        """Create a new user"""
        try:
            return self.accounts_container.create_item(body=account_data)
        except exceptions.CosmosResourceExistsError:
            raise ValueError("User already exists")
        except exceptions.CosmosHttpResponseError as error:
            log_handler.error(f"Failed to create user: {error}")
            raise

    def get_user_by_email(self, email_address: str) -> Optional[dict]:
        """Get user by email"""
        try:
            sql_query = "SELECT * FROM users u WHERE u.email = @email"
            query_params = [{"name": "@email", "value": email_address}]
            results = list(
                self.accounts_container.query_items(
                    query=sql_query, parameters=query_params, enable_cross_partition_query=True
                )
            )
            return results[0] if results else None
        except exceptions.CosmosHttpResponseError as error:
            log_handler.error(f"Failed to get user by email: {error}")
            raise

    def get_user_by_id(self, account_id: str) -> Optional[dict]:
        """Get user by ID"""
        try:
            return self.accounts_container.read_item(item=account_id, partition_key=account_id)
        except exceptions.CosmosResourceNotFoundError:
            return None
        except exceptions.CosmosHttpResponseError as error:
            log_handler.error(f"Failed to get user by ID: {error}")
            raise

    def create_media(self, content_data: dict) -> dict:
        """Create a new media item"""
        try:
            return self.content_container.create_item(body=content_data)
        except exceptions.CosmosHttpResponseError as error:
            log_handler.error(f"Failed to create media: {error}")
            raise

    def get_media_by_id(self, content_id: str, owner_id: str) -> Optional[dict]:
        """Get media by ID"""
        try:
            return self.content_container.read_item(item=content_id, partition_key=owner_id)
        except exceptions.CosmosResourceNotFoundError:
            return None
        except exceptions.CosmosHttpResponseError as error:
            log_handler.error(f"Failed to get media by ID: {error}")
            raise

    def get_user_media(
        self,
        owner_id: str,
        page_number: int = 1,
        items_per_page: int = 20,
        content_type: Optional[str] = None,
    ) -> tuple[List[dict], int]:
        """Get paginated list of user's media"""
        try:
            sql_query = "SELECT * FROM media m WHERE m.userId = @userId"
            query_params = [{"name": "@userId", "value": owner_id}]

            if content_type:
                sql_query += " AND m.mediaType = @mediaType"
                query_params.append({"name": "@mediaType", "value": content_type})

            sql_query += " ORDER BY m.uploadedAt DESC"

            count_sql = sql_query.replace("SELECT *", "SELECT VALUE COUNT(1)")
            count_results = list(
                self.content_container.query_items(
                    query=count_sql, parameters=query_params
                )
            )
            total_count = count_results[0] if count_results else 0

            skip_count = (page_number - 1) * items_per_page
            sql_query += f" OFFSET {skip_count} LIMIT {items_per_page}"

            results = list(
                self.content_container.query_items(query=sql_query, parameters=query_params)
            )

            return results, total_count

        except exceptions.CosmosHttpResponseError as error:
            log_handler.error(f"Failed to get user media: {error}")
            raise

    def update_media(self, content_id: str, owner_id: str, modified_data: dict) -> dict:
        """Update media metadata"""
        try:
            current_item = self.get_media_by_id(content_id, owner_id)
            if not current_item:
                raise ValueError("Media not found")

            current_item.update(modified_data)

            return self.content_container.replace_item(
                item=content_id, body=current_item
            )
        except exceptions.CosmosHttpResponseError as error:
            log_handler.error(f"Failed to update media: {error}")
            raise

    def delete_media(self, content_id: str, owner_id: str) -> bool:
        """Delete media item"""
        try:
            self.content_container.delete_item(item=content_id, partition_key=owner_id)
            return True
        except exceptions.CosmosResourceNotFoundError:
            return False
        except exceptions.CosmosHttpResponseError as error:
            log_handler.error(f"Failed to delete media: {error}")
            raise

    def search_media(
        self, owner_id: str, search_text: str, page_number: int = 1, items_per_page: int = 20
    ) -> tuple[List[dict], int]:
        """Search media by filename, description, or tags"""
        try:
            search_sql = """
                SELECT * FROM media m
                WHERE m.userId = @userId
                AND (
                    CONTAINS(LOWER(m.originalFileName), LOWER(@query))
                    OR CONTAINS(LOWER(m.description), LOWER(@query))
                    OR ARRAY_CONTAINS(m.tags, @query, true)
                )
                ORDER BY m.uploadedAt DESC
            """
            query_params = [
                {"name": "@userId", "value": owner_id},
                {"name": "@query", "value": search_text},
            ]

            count_sql = search_sql.replace("SELECT *", "SELECT VALUE COUNT(1)")
            count_results = list(
                self.content_container.query_items(
                    query=count_sql, parameters=query_params
                )
            )
            total_count = count_results[0] if count_results else 0

            skip_count = (page_number - 1) * items_per_page
            search_sql += f" OFFSET {skip_count} LIMIT {items_per_page}"

            results = list(
                self.content_container.query_items(
                    query=search_sql, parameters=query_params
                )
            )

            return results, total_count

        except exceptions.CosmosHttpResponseError as error:
            log_handler.error(f"Failed to search media: {error}")
            raise


# Global instance
database_client = DatabaseConnection()
