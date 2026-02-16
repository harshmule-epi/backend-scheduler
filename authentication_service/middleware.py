"""
JWT Authentication Middleware
Extracts and validates JWT tokens from requests
"""
from fastapi import HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from jose import jwt, JWTError

from config.database import get_db
from config.settings import settings
from models.user import User
from models.token_blacklist import TokenBlacklist
from authentication_service.exceptions import InvalidTokenError, AuthenticationError
from rbac.constants.permissions import decompress_permissions


# HTTP Bearer token security scheme
security = HTTPBearer()


def get_current_user_id(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> int:
    """
    Extract and validate JWT token, return user ID.
    
    This is a FastAPI dependency that can be used in route handlers.
    
    Args:
        credentials: HTTP Bearer token credentials
        db: Database session
        
    Returns:
        User ID from token
        
    Raises:
        HTTPException: If token is invalid or expired
    """
    token = credentials.credentials
    
    try:
        # Decode and validate token
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={
                "verify_signature": True,
                "verify_exp": True,
                "verify_iat": True
            }
        )
        
        # Verify token type
        if payload.get("token_type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type"
            )
        
        # Check blacklist
        token_id = payload.get("jti")
        if token_id:
            blacklisted = db.query(TokenBlacklist).filter(
                TokenBlacklist.token_id == token_id
            ).first()
            if blacklisted:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token has been revoked"
                )
        
        # Verify user exists and is active
        user_id = int(payload.get("sub"))
        user_type = payload.get("user_type") or "USER"
        
        # Handle different user types
        if user_type == "USER":
            # Tenant Admin - verify in mst_users table
            user = db.query(User).filter(User.id == user_id).first()
            
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="User not found"
                )
            
            if user.status != "ACTIVE":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Account disabled"
                )
        elif user_type == "CHIEF_RESIDENT":
            # Chief Resident - verify in mst_chief_resident table (tenant schema)
            from sqlalchemy import text
            tenant_id = payload.get("tenant_id")
            if tenant_id:
                schema_name = f"tenant_{tenant_id}"
                result = db.execute(
                    text(f"SELECT id, status FROM {schema_name}.mst_chief_resident WHERE id = :chief_resident_id"),
                    {"chief_resident_id": user_id}
                ).first()
                
                if not result:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Chief Resident not found"
                    )
                
                if result.status != "ACTIVE":
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Account disabled"
                    )
        elif user_type == "RESIDENT":
            # Resident - verify in residents table (tenant schema)
            from sqlalchemy import text
            tenant_id = payload.get("tenant_id")
            if tenant_id:
                schema_name = f"tenant_{tenant_id}"
                result = db.execute(
                    text(f"SELECT id, status FROM {schema_name}.residents WHERE id = :resident_id"),
                    {"resident_id": user_id}
                ).first()
                
                if not result:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Resident not found"
                    )
                
                if result.status != "Active":  # Residents use "Active" not "ACTIVE"
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Account disabled"
                    )
        
        return user_id
        
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired"
        )
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}"
        )


def get_current_user_context(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> dict:
    """
    Extract and validate JWT token, return full user context.
    
    Args:
        credentials: HTTP Bearer token credentials
        db: Database session
        
    Returns:
        Dictionary containing user context from token claims
        
    Raises:
        HTTPException: If token is invalid or expired
    """
    token = credentials.credentials
    
    try:
        # Decode and validate token
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={
                "verify_signature": True,
                "verify_exp": True,
                "verify_iat": True
            }
        )
        
        # Verify token type
        if payload.get("token_type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type"
            )
        
        # Check blacklist
        token_id = payload.get("jti")
        if token_id:
            blacklisted = db.query(TokenBlacklist).filter(
                TokenBlacklist.token_id == token_id
            ).first()
            if blacklisted:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token has been revoked"
                )
        
        # Verify user exists and is active
        user_id = int(payload.get("sub"))
        user_type = payload.get("user_type") or "USER"
        
        # Handle different user types for verification
        if user_type == "USER":
            # Tenant Admin - verify in mst_users table
            user = db.query(User).filter(User.id == user_id).first()
            
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="User not found"
                )
            
            if user.status != "ACTIVE":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Account disabled"
                )
        elif user_type == "CHIEF_RESIDENT":
            # Chief Resident - verify in mst_chief_resident table (tenant schema)
            from sqlalchemy import text
            tenant_id = payload.get("tenant_id")
            if tenant_id:
                schema_name = f"tenant_{tenant_id}"
                result = db.execute(
                    text(f"SELECT id, status FROM {schema_name}.mst_chief_resident WHERE id = :chief_resident_id"),
                    {"chief_resident_id": user_id}
                ).first()
                
                if not result:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Chief Resident not found"
                    )
                
                if result.status != "ACTIVE":
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Account disabled"
                    )
        elif user_type == "RESIDENT":
            # Resident - verify in residents table (tenant schema)
            from sqlalchemy import text
            tenant_id = payload.get("tenant_id")
            if tenant_id:
                schema_name = f"tenant_{tenant_id}"
                result = db.execute(
                    text(f"SELECT id, status FROM {schema_name}.residents WHERE id = :resident_id"),
                    {"resident_id": user_id}
                ).first()
                
                if not result:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Resident not found"
                    )
                
                if result.status != "Active":  # Residents use "Active" not "ACTIVE"
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Account disabled"
                    )
        
        return {
            "user_id": user_id,
            "email": payload.get("email"),
            "username": payload.get("username"),
            "tenant_id": payload.get("tenant_id"),
            "tenant_name": payload.get("tenant_name"),
            "department_id": payload.get("department_id"),
            "department_name": payload.get("department_name"),
            "role": payload.get("role"),
            "permissions": decompress_permissions(
                payload.get("permissions_compact") or payload.get("permissions")
            ),
            "auth_provider": payload.get("auth_provider", "LOCAL"),
            "user_type": user_type
        }
        
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired"
        )
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}"
        )

