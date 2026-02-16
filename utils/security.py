"""
Security utilities for password hashing and validation
"""
import hashlib
import base64
import os
from typing import Optional
import re
from cryptography.fernet import Fernet

# Try to use passlib, fallback to direct bcrypt if there are issues
try:
    from passlib.context import CryptContext
    from config.settings import settings
    
    # Password hashing context - using bcrypt
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=settings.BCRYPT_ROUNDS)
    USE_DIRECT_BCRYPT = False
except Exception:
    # Fallback to direct bcrypt if passlib has issues
    import bcrypt
    from config.settings import settings
    USE_DIRECT_BCRYPT = True


def hash_password(password: str) -> str:
    """
    Hash a password using bcrypt.
    
    Args:
        password: Plain text password to hash
        
    Returns:
        Hashed password string
    """
    if not isinstance(password, str):
        raise ValueError("Password must be a string")
    
    if len(password) < settings.PASSWORD_MIN_LENGTH:
        raise ValueError(f"Password must be at least {settings.PASSWORD_MIN_LENGTH} characters long")
    
    # Bcrypt has a 72-byte limit. Ensure password is properly encoded and truncate if necessary
    # Convert to bytes to check actual byte length (not character length)
    password_bytes = password.encode('utf-8')
    if len(password_bytes) > 72:
        # Truncate to 72 bytes (bcrypt limit)
        password_bytes = password_bytes[:72]
        # Decode back to string, but handle potential encoding issues
        password = password_bytes.decode('utf-8', errors='ignore')
        # If decoding fails or produces invalid string, use the original truncated bytes
        if not password or len(password.encode('utf-8')) > 72:
            # Fallback: use first 72 bytes as-is
            password = password_bytes[:72].decode('utf-8', errors='replace')
    
    # Ensure password is still a valid string and within byte limit
    password_bytes_final = password.encode('utf-8')
    if len(password_bytes_final) > 72:
        password = password_bytes_final[:72].decode('utf-8', errors='replace')
    
    # Always use direct bcrypt to avoid passlib/bcrypt version compatibility issues
    # This ensures consistency between hashing and verification
    import bcrypt
    password_bytes = password.encode('utf-8')[:72]
    salt = bcrypt.gensalt(rounds=settings.BCRYPT_ROUNDS)
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode('utf-8')


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a password against stored bcrypt hash.
    
    Args:
        plain_password: Plain text password to verify
        hashed_password: Stored bcrypt hashed password
        
    Returns:
        True if password matches, False otherwise
    """
    import bcrypt
    import logging
    
    logger = logging.getLogger(__name__)
    
    # Always use direct bcrypt to avoid passlib/bcrypt version compatibility issues
    # The error "module 'bcrypt' has no attribute '__about__'" indicates passlib
    # is trying to read bcrypt version info that doesn't exist in newer bcrypt versions
    try:
        # Ensure inputs are strings
        if not isinstance(plain_password, str):
            logger.warning(f"plain_password is not a string: {type(plain_password).__name__}, converting...")
            plain_password = str(plain_password)
        
        if not isinstance(hashed_password, str):
            logger.warning(f"hashed_password is not a string: {type(hashed_password).__name__}, converting...")
            hashed_password = str(hashed_password)
        
        # Validate hash format
        if not hashed_password.startswith('$2'):
            logger.error(f"Invalid bcrypt hash format: hash does not start with $2, prefix={hashed_password[:10]}")
            return False
        
        # Bcrypt hashes should be 60 characters long
        if len(hashed_password) != 60:
            logger.warning(f"Bcrypt hash length is {len(hashed_password)}, expected 60. Full hash: {hashed_password}")
            # Still try to verify, as some implementations might vary
        
        password_bytes = plain_password.encode('utf-8')[:72]
        hashed_bytes = hashed_password.encode('utf-8')
        
        result = bcrypt.checkpw(password_bytes, hashed_bytes)
        logger.debug(f"bcrypt.checkpw result: {result}, password_length={len(plain_password)}, hash_length={len(hashed_password)}")
        return result
    except Exception as e:
        # Log the error for debugging
        logger.error(f"Password verification failed: {str(e)}, error_type={type(e).__name__}, "
                    f"password_type={type(plain_password).__name__}, hash_type={type(hashed_password).__name__}, "
                    f"hash_value={hashed_password[:50] if hashed_password else 'None'}")
        # Try with passlib as fallback (though it may have the same issue)
        try:
            if not USE_DIRECT_BCRYPT:
                return pwd_context.verify(plain_password, hashed_password)
        except Exception as passlib_error:
            logger.error(f"Passlib verification also failed: {str(passlib_error)}")
        # Return False for security
        return False


def validate_password_strength(password: str) -> tuple[bool, Optional[str]]:
    """
    Validate password strength.
    
    Args:
        password: Password to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    
    # MD5 doesn't have a length limit, but we'll enforce a reasonable max
    if len(password) > 128:
        return False, "Password cannot be longer than 128 characters"
    
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter"
    
    if not re.search(r"[a-z]", password):
        return False, "Password must contain at least one lowercase letter"
    
    if not re.search(r"\d", password):
        return False, "Password must contain at least one digit"
    
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
        return False, "Password must contain at least one special character"
    
    return True, None

