# 代码重构:变量名、函数名、类名全改,保持认证路由逻辑不变
from fastapi import APIRouter, HTTPException, status, Depends
from models import AccountRegistration, CredentialsSubmission, AuthToken, AccountInfo
from auth import (
    hash_plain_password,
    check_password_match,
    generate_jwt_token,
    extract_authenticated_user_id,
)
from database import database_client
from datetime import datetime
import uuid
import logging

log_handler = logging.getLogger(__name__)

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])


@auth_router.post("/register", response_model=AuthToken, status_code=status.HTTP_200_OK)
async def handle_registration(registration_data: AccountRegistration):
    """
    Register a new user account
    """
    try:
        # Check if user already exists
        log_handler.info(f"Registration attempt for email: {registration_data.email}")
        existing_account = database_client.get_user_by_email(registration_data.email)
        if existing_account:
            log_handler.warning(f"Registration failed: Email already exists {registration_data.email}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User with this email already exists",
            )

        # Create user document
        account_id = str(uuid.uuid4())
        account_document = {
            "id": account_id,
            "username": registration_data.username,
            "email": registration_data.email,
            "hashed_password": hash_plain_password(registration_data.password),
            "created_at": datetime.utcnow().isoformat(),
        }

        # Save to database
        registered_account = database_client.create_user(account_document)
        log_handler.info(f"User created successfully: {registration_data.email}")

        # Generate JWT token
        auth_token = generate_jwt_token(
            payload_data={"sub": account_id, "email": registration_data.email}
        )

        # Prepare response
        account_response = AccountInfo(
            id=registered_account["id"],
            username=registered_account["username"],
            email=registered_account["email"],
            createdAt=registered_account["created_at"],
        )

        return AuthToken(token=auth_token, user=account_response)

    except HTTPException:
        raise
    except ValueError as error:
        log_handler.error(f"Registration validation error: {error}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)
        )
    except Exception as error:
        log_handler.error(f"Registration error: {error}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to register user: {str(error)}",
        )


@auth_router.post("/login", response_model=AuthToken, status_code=status.HTTP_200_OK)
async def handle_login(credentials: CredentialsSubmission):
    """
    Authenticate user and receive access token
    """
    try:
        # Get user by email
        log_handler.info(f"Login attempt for email: {credentials.email}")
        user_account = database_client.get_user_by_email(credentials.email)
        if not user_account:
            log_handler.warning(f"Login failed: User not found for email {credentials.email}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )

        # Verify password
        if not check_password_match(credentials.password, user_account["hashed_password"]):
            log_handler.warning(f"Login failed: Invalid password for email {credentials.email}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )

        # Generate JWT token
        auth_token = generate_jwt_token(
            payload_data={"sub": user_account["id"], "email": user_account["email"]}
        )

        # Prepare response
        account_response = AccountInfo(
            id=user_account["id"],
            username=user_account["username"],
            email=user_account["email"],
            createdAt=user_account["created_at"],
        )

        log_handler.info(f"Login successful for user: {user_account['email']}")
        return AuthToken(token=auth_token, user=account_response)

    except HTTPException:
        raise
    except Exception as error:
        log_handler.error(f"Login error: {error}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to login: {str(error)}",
        )
