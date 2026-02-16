"""
Alternative password hashing using bcrypt directly (bypasses passlib issues)
Use this if passlib has compatibility issues
"""
import bcrypt
from config.settings import settings


def hash_password_direct(password: str) -> str:
    """
    Hash password using bcrypt directly (bypasses passlib).
    
    Args:
        password: Plain text password to hash
        
    Returns:
        Hashed password string
    """
    if not isinstance(password, str):
        raise ValueError("Password must be a string")
    
    # Bcrypt has a 72-byte limit
    password_bytes = password.encode('utf-8')
    if len(password_bytes) > 72:
        password_bytes = password_bytes[:72]
    
    # Generate salt and hash
    salt = bcrypt.gensalt(rounds=settings.BCRYPT_ROUNDS)
    hashed = bcrypt.hashpw(password_bytes, salt)
    
    return hashed.decode('utf-8')


def verify_password_direct(plain_password: str, hashed_password: str) -> bool:
    """
    Verify password using bcrypt directly.
    
    Args:
        plain_password: Plain text password
        hashed_password: Bcrypt hashed password
        
    Returns:
        True if password matches
    """
    try:
        password_bytes = plain_password.encode('utf-8')
        if len(password_bytes) > 72:
            password_bytes = password_bytes[:72]
        
        hashed_bytes = hashed_password.encode('utf-8')
        return bcrypt.checkpw(password_bytes, hashed_bytes)
    except Exception:
        return False

