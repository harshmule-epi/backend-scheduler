"""
Provider Factory
Selects appropriate authentication provider based on configuration
"""
from typing import Type
from sqlalchemy.orm import Session

from config.settings import settings
from models.user import User
from authentication_service.providers.base import AuthProvider
from authentication_service.providers.local_jwt import LocalJWTProvider
from authentication_service.providers.cognito import CognitoProvider


def get_auth_provider(db: Session, user_id: int = None) -> AuthProvider:
    """
    Get authentication provider based on configuration.
    
    Args:
        db: Database session
        user_id: Optional user ID for HYBRID mode (only used for USER type from mst_users)
        
    Returns:
        AuthProvider instance (LocalJWTProvider or CognitoProvider)
    """
    auth_provider_config = settings.AUTH_PROVIDER.upper()
    
    if auth_provider_config == "LOCAL":
        return LocalJWTProvider(db)
    
    elif auth_provider_config == "COGNITO":
        return CognitoProvider(db)
    
    elif auth_provider_config == "HYBRID":
        # In HYBRID mode, check user's auth_provider field
        # Only query mst_users if user_id is provided (for USER type)
        # Skip query for Chief Residents and Residents (they're not in mst_users)
        if user_id:
            try:
                user = db.query(User).filter(User.id == user_id).first()
                if user and user.auth_provider == "AWS_COGNITO":
                    return CognitoProvider(db)
            except Exception:
                # If user not found in mst_users (e.g., Chief Resident or Resident),
                # default to LOCAL provider
                pass
        
        # Default to LOCAL for new users, Chief Residents, Residents, or if user not found
        return LocalJWTProvider(db)
    
    else:
        # Default to LOCAL
        return LocalJWTProvider(db)

