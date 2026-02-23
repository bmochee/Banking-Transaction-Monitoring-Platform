"""Authentication and Authorization Module for API.

This module implements JWT-based authentication and integrates with
AccessControlManager for role-based authorization.

Requirements: 13.1
"""

from datetime import datetime, timedelta
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel
import os

# Import access control
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from security.access_control import AccessControlManager, Permission, Role


# JWT Configuration
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "your-secret-key-change-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# HTTP Bearer token scheme
security = HTTPBearer()


# Pydantic models
class Token(BaseModel):
    """Token response model."""
    access_token: str
    token_type: str


class TokenData(BaseModel):
    """Token payload data."""
    username: Optional[str] = None
    roles: list[str] = []


class User(BaseModel):
    """User model."""
    username: str
    roles: list[str] = []
    disabled: bool = False


class UserInDB(User):
    """User model with hashed password."""
    hashed_password: str


# Mock user database (in production, use real database)
# Store plain passwords here - they will be hashed on first use
_fake_users_plain = {
    "admin": {
        "username": "admin",
        "password": "admin123",
        "roles": ["admin"],
        "disabled": False,
    },
    "analyst": {
        "username": "analyst",
        "password": "analyst123",
        "roles": ["analyst"],
        "disabled": False,
    },
    "engineer": {
        "username": "engineer",
        "password": "engineer123",
        "roles": ["data_engineer"],
        "disabled": False,
    },
    "auditor": {
        "username": "auditor",
        "password": "auditor123",
        "roles": ["auditor"],
        "disabled": False,
    },
}

# Cache for hashed passwords (lazy initialization)
_password_cache = {}


def _get_hashed_password(username: str) -> str:
    """Get or create hashed password for user."""
    if username not in _password_cache:
        if username in _fake_users_plain:
            # Hash password on first access
            plain_pwd = _fake_users_plain[username]["password"]
            _password_cache[username] = pwd_context.hash(plain_pwd)
    return _password_cache.get(username)


# Fake users database with lazy password hashing
fake_users_db = {
    "admin": {
        "username": "admin",
        "hashed_password": None,  # Will be set on first access
        "roles": ["admin"],
        "disabled": False,
    },
    "analyst": {
        "username": "analyst",
        "hashed_password": None,
        "roles": ["analyst"],
        "disabled": False,
    },
    "engineer": {
        "username": "engineer",
        "hashed_password": None,
        "roles": ["data_engineer"],
        "disabled": False,
    },
    "auditor": {
        "username": "auditor",
        "hashed_password": None,
        "roles": ["auditor"],
        "disabled": False,
    },
}


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hash a password."""
    return pwd_context.hash(password)


def get_user(username: str) -> Optional[UserInDB]:
    """Get user from database."""
    if username in fake_users_db:
        user_dict = fake_users_db[username].copy()
        # Lazy load hashed password
        if user_dict["hashed_password"] is None:
            user_dict["hashed_password"] = _get_hashed_password(username)
        return UserInDB(**user_dict)
    return None


def authenticate_user(username: str, password: str) -> Optional[UserInDB]:
    """Authenticate a user with username and password."""
    user = get_user(username)
    if not user:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> User:
    """Get current user from JWT token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        roles: list = payload.get("roles", [])
        
        if username is None:
            raise credentials_exception
        
        token_data = TokenData(username=username, roles=roles)
    except JWTError:
        raise credentials_exception
    
    user = get_user(username=token_data.username)
    if user is None:
        raise credentials_exception
    
    return User(username=user.username, roles=user.roles, disabled=user.disabled)


async def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    """Get current active user (not disabled)."""
    if current_user.disabled:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


class PermissionChecker:
    """Dependency class to check user permissions."""
    
    def __init__(self, required_permission: Permission):
        """Initialize with required permission."""
        self.required_permission = required_permission
    
    async def __call__(self, current_user: User = Depends(get_current_active_user)) -> User:
        """Check if user has required permission."""
        # Initialize access control manager
        acm = AccessControlManager()
        
        # Grant user's roles
        for role_name in current_user.roles:
            try:
                role = Role(role_name)
                acm.grant_role(current_user.username, role)
            except ValueError:
                # Invalid role, skip
                continue
        
        # Check permission
        if not acm.check_permission(current_user.username, self.required_permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"User does not have required permission: {self.required_permission.value}"
            )
        
        return current_user


def require_permission(permission: Permission):
    """Decorator to require specific permission for endpoint."""
    return PermissionChecker(permission)


def require_any_permission(*permissions: Permission):
    """Check if user has any of the specified permissions."""
    async def checker(current_user: User = Depends(get_current_active_user)) -> User:
        acm = AccessControlManager()
        
        # Grant user's roles
        for role_name in current_user.roles:
            try:
                role = Role(role_name)
                acm.grant_role(current_user.username, role)
            except ValueError:
                continue
        
        # Check if user has any of the permissions
        has_permission = any(
            acm.check_permission(current_user.username, perm)
            for perm in permissions
        )
        
        if not has_permission:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User does not have required permissions"
            )
        
        return current_user
    
    return Depends(checker)
