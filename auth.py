# 代码重构：变量名和函数名修改，保持认证逻辑不变
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from config import app_settings

# Password hashing
password_hasher = CryptContext(schemes=["bcrypt"], deprecated="auto")

# HTTP Bearer token
auth_bearer = HTTPBearer()


def check_password_match(plain_text: str, hashed_value: str) -> bool:
    """Verify a password against its hash"""
    return password_hasher.verify(plain_text, hashed_value)


def hash_plain_password(plain_text: str) -> str:
    """Hash a password"""
    return password_hasher.hash(plain_text)


def generate_jwt_token(payload_data: dict, expiration_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token"""
    encoded_payload = payload_data.copy()
    if expiration_delta:
        expiry_time = datetime.utcnow() + expiration_delta
    else:
        expiry_time = datetime.utcnow() + timedelta(
            minutes=app_settings.token_expiry_minutes
        )
    encoded_payload.update({"exp": expiry_time})
    jwt_string = jwt.encode(
        encoded_payload, app_settings.secret_key_jwt, algorithm=app_settings.algorithm_jwt
    )
    return jwt_string


def parse_jwt_token(jwt_string: str) -> dict:
    """Decode and verify a JWT token"""
    try:
        decoded_data = jwt.decode(
            jwt_string, app_settings.secret_key_jwt, algorithms=[app_settings.algorithm_jwt]
        )
        return decoded_data
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def extract_authenticated_user_id(
    auth_credentials: HTTPAuthorizationCredentials = Depends(auth_bearer),
) -> str:
    """
    Dependency to get the current authenticated user ID from JWT token
    """
    token_str = auth_credentials.credentials
    token_payload = parse_jwt_token(token_str)
    account_id: str = token_payload.get("sub")
    if account_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return account_id
