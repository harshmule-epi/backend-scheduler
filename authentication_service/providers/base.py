"""
Base authentication provider interface
All authentication providers must implement this interface
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional


class AuthProvider(ABC):
    """
    Abstract base class for authentication providers.
    All providers (LOCAL, Cognito, etc.) must implement these methods.
    """
    
    @abstractmethod
    def login(self, username: str, password: str, tenant_id: int) -> Dict[str, Any]:
        """
        Authenticate user and return tokens.
        
        Args:
            username: User email or username
            password: Plain text password
            tenant_id: Tenant ID for multi-tenant isolation
            (login_type removed) The provider will auto-detect the correct user table.
            
        Returns:
            Dictionary containing:
                - access_token: JWT access token
                - refresh_token: JWT refresh token
                - expires_in: Token expiration in seconds
                - user: User information
                
        Raises:
            AuthenticationError: If credentials are invalid
        """
        pass
    
    @abstractmethod
    def register(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Register a new user.
        
        Args:
            user_data: Dictionary containing user registration data
                - email: User email
                - password: Plain text password
                - tenant_id: Tenant ID
                - first_name: First name
                - last_name: Last name
                - role_id: Role ID
                - department_id: Optional department ID
                
        Returns:
            Dictionary containing:
                - user_id: New user ID
                - email: User email
                - message: Success message
                
        Raises:
            ValidationError: If registration data is invalid
            DuplicateUserError: If user already exists
        """
        pass
    
    @abstractmethod
    def validate_token(self, token: str) -> Dict[str, Any]:
        """
        Validate and decode JWT token.
        
        Args:
            token: JWT token string
            
        Returns:
            Dictionary containing decoded token claims
            
        Raises:
            InvalidTokenError: If token is invalid or expired
        """
        pass
    
    @abstractmethod
    def refresh_token(self, refresh_token: str, user_id: int, tenant_id: int) -> Dict[str, Any]:
        """
        Generate new access token from refresh token.
        
        Args:
            refresh_token: JWT refresh token
            user_id: User ID
            tenant_id: Tenant ID
            
        Returns:
            Dictionary containing:
                - access_token: New JWT access token
                - expires_in: Token expiration in seconds
                
        Raises:
            InvalidTokenError: If refresh token is invalid or expired
        """
        pass
    
    @abstractmethod
    def reset_password(
        self, 
        email: str, 
        tenant_id: int, 
        user_id: Optional[int] = None,
        user_type: Optional[str] = None,
        username: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Initiate password reset process.
        
        Args:
            email: User email
            tenant_id: Tenant ID
            user_id: Optional user ID (for non-USER types like CHIEF_RESIDENT, RESIDENT)
            user_type: Optional user type (USER, CHIEF_RESIDENT, RESIDENT)
            username: Optional username for email personalization
            
        Returns:
            Dictionary containing:
                - success: True
                - message: Generic success message (for security)
                
        Note: Always returns success to prevent email enumeration
        """
        pass
    
    @abstractmethod
    def verify_reset_token(self, token: str) -> Dict[str, Any]:
        """
        Verify password reset token validity.
        
        Args:
            token: Plain text reset token
            
        Returns:
            Dictionary containing:
                - success: True
                - valid: True if token is valid, False otherwise
                - message: Status message
                
        Checks:
            - Token hash matches
            - Token not expired
            - Token not used
        """
        pass
    
    @abstractmethod
    def change_password(self, user_id: int, old_password: Optional[str], new_password: str, tenant_id: int, password_change_type: str = "change") -> Dict[str, Any]:
        """
        Change user password.
        
        Args:
            user_id: User ID
            old_password: Current password (required for 'change' type, None for 'reset' type)
            new_password: New password
            tenant_id: Tenant ID
            password_change_type: Type of password change - 'change' for logged-in user, 'reset' for forgot password flow
            
        Returns:
            Dictionary containing:
                - success: True
                - message: Success message
                
        Raises:
            AuthenticationError: If old password is incorrect (only for 'change' type)
            ValidationError: If new password doesn't meet requirements
        """
        pass
    
    @abstractmethod
    def revoke_token(self, token_id: str, user_id: int, tenant_id: int, reason: str = "LOGOUT") -> bool:
        """
        Revoke/blacklist a token.
        
        Args:
            token_id: JWT token ID (jti claim)
            user_id: User ID
            tenant_id: Tenant ID
            reason: Revocation reason (LOGOUT, PASSWORD_CHANGED, etc.)
            
        Returns:
            True if token was revoked successfully
        """
        pass

