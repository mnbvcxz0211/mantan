# 代码重构:变量名、函数名全改,保持应用程序逻辑不变
import logging
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse

from config import app_settings
from database import database_client
from routes_auth import auth_router
from routes_media import media_router
from storage import file_storage

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
log_handler = logging.getLogger(__name__)


@asynccontextmanager
async def application_lifecycle(api_app: FastAPI):
    """
    Lifespan context manager for startup and shutdown events
    """
    # Startup
    log_handler.info("Starting up Cloud Media Platform API...")
    try:
        database_client.initialize()
        file_storage.initialize()
        log_handler.info("Azure services initialized successfully")
    except Exception as error:
        log_handler.error(f"Failed to initialize Azure services: {error}")
        raise

    yield

    # Shutdown
    log_handler.info("Shutting down Cloud Media Platform API...")


# Create FastAPI application
api_app = FastAPI(
    title="Cloud Media Platform API",
    description="REST API for cloud-based media storage and management",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=application_lifecycle,
)

# Configure CORS
api_app.add_middleware(
    CORSMiddleware,
    allow_origins=app_settings.cors_origins_as_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Exception handlers
@api_app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, error: RequestValidationError):
    """Handle validation errors"""
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Invalid request data",
                "details": str(error),
            }
        },
    )


@api_app.exception_handler(Exception)
async def handle_general_error(request: Request, error: Exception):
    """Handle general exceptions"""
    log_handler.error(f"Unhandled exception: {error}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected error occurred",
                "details": str(error) if app_settings.server_host == "0.0.0.0" else None,
            }
        },
    )


# Health check endpoint
@api_app.get("/api/health", tags=["Health"])
async def perform_health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Cloud Media Platform API",
        "version": "1.0.0",
    }


# Include routers
api_app.include_router(auth_router, prefix="/api")
api_app.include_router(media_router, prefix="/api")

# Static files configuration
frontend_static_dir = Path(__file__).parent / "static"
if frontend_static_dir.exists():
    # Serve index.html for root path
    @api_app.get("/", tags=["Frontend"])
    async def deliver_frontend_root():
        """Serve Angular frontend"""
        return FileResponse(frontend_static_dir / "index.html")

    # Catch-all route for Angular routing and static files (must be last)
    @api_app.get("/{full_path:path}", tags=["Frontend"])
    async def deliver_spa_routes(full_path: str):
        """Serve Angular frontend for all non-API routes"""
        # Check if it's an API route
        if full_path.startswith("api/"):
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": {"code": "NOT_FOUND", "message": "Endpoint not found"}}
            )

        # Check if file exists in static directory
        static_file_path = frontend_static_dir / full_path
        if static_file_path.is_file():
            return FileResponse(static_file_path)

        # Otherwise return index.html for Angular routing
        return FileResponse(frontend_static_dir / "index.html")
else:
    # Fallback root endpoint if static files don't exist
    @api_app.get("/", tags=["Root"])
    async def deliver_root_info():
        """Root endpoint"""
        return {
            "message": "Cloud Media Platform API",
            "version": "1.0.0",
            "docs": "/api/docs",
        }


if __name__ == "__main__":
    uvicorn.run(
        "app:api_app",
        host=app_settings.server_host,
        port=app_settings.server_port,
        reload=True,
        log_level="info",
    )
