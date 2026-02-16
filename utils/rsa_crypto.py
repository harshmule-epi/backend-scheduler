"""
RSA Encryption/Decryption Utilities
Handles RSA decryption for password transmission security
"""
import base64
import logging
import os
from typing import Optional
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.backends import default_backend

logger = logging.getLogger(__name__)


class RSACryptoError(Exception):
    """Custom exception for RSA crypto operations"""
    pass


class RSADecryptor:
    """
    RSA decryption utility for decrypting passwords encrypted with RSA public key.
    
    Uses PKCS#1 v1.5 padding (as used by JSEncrypt on frontend).
    """
    
    def __init__(self, private_key_path: Optional[str] = None, private_key_pem: Optional[str] = None):
        """
        Initialize RSA decryptor with private key.
        
        Args:
            private_key_path: Path to PEM file containing RSA private key
            private_key_pem: PEM-encoded RSA private key string (alternative to file path)
            
        Raises:
            RSACryptoError: If key cannot be loaded
        """
        if not private_key_path and not private_key_pem:
            raise RSACryptoError("Either private_key_path or private_key_pem must be provided")
        
        try:
            if private_key_pem:
                # Load from PEM string
                self._private_key = serialization.load_pem_private_key(
                    private_key_pem.encode('utf-8'),
                    password=None,  # No password protection for now
                    backend=default_backend()
                )
            else:
                # Load from file
                with open(private_key_path, 'rb') as key_file:
                    self._private_key = serialization.load_pem_private_key(
                        key_file.read(),
                        password=None,  # No password protection for now
                        backend=default_backend()
                    )
        except FileNotFoundError:
            raise RSACryptoError(f"Private key file not found: {private_key_path}")
        except Exception as e:
            raise RSACryptoError(f"Failed to load RSA private key: {str(e)}")
    
    def decrypt_password(self, encrypted_password: str) -> str:
        """
        Decrypt RSA-encrypted password.
        
        Process:
        1. Base64 decode the encrypted password
        2. Decrypt using RSA private key with PKCS#1 v1.5 padding
        3. Convert decrypted bytes to UTF-8 string
        
        Args:
            encrypted_password: Base64-encoded RSA-encrypted password
            
        Returns:
            Decrypted plain text password as UTF-8 string
            
        Raises:
            RSACryptoError: If decryption fails (generic error for security)
        """
        try:
            # Step 1: Base64 decode
            try:
                encrypted_bytes = base64.b64decode(encrypted_password)
            except Exception:
                # Generic error - don't expose details
                logger.warning("Failed to decode encrypted password")
                raise RSACryptoError("Decryption failed")
            
            # Step 2: RSA decrypt with PKCS#1 v1.5 padding
            try:
                decrypted_bytes = self._private_key.decrypt(
                    encrypted_bytes,
                    padding.PKCS1v15()  # PKCS#1 v1.5 padding (as used by JSEncrypt)
                )
            except Exception:
                # Generic error - don't expose decryption details
                logger.warning("RSA decryption failed")
                raise RSACryptoError("Decryption failed")
            
            # Step 3: Convert to UTF-8 string
            try:
                plain_password = decrypted_bytes.decode('utf-8')
            except UnicodeDecodeError:
                # Generic error - don't expose encoding details
                logger.warning("Failed to decode decrypted data")
                raise RSACryptoError("Decryption failed")
            
            return plain_password
            
        except RSACryptoError:
            # Re-raise our custom errors
            raise
        except Exception:
            # Catch any other unexpected errors and return generic error
            # Don't log exception details to avoid information leakage
            logger.warning("Unexpected error during RSA decryption")
            raise RSACryptoError("Decryption failed")
    
    @staticmethod
    def load_from_settings() -> 'RSADecryptor':
        """
        Create RSADecryptor instance from application settings.
        
        Checks for RSA_PRIVATE_KEY_PATH or RSA_PRIVATE_KEY_PEM in settings.
        
        Returns:
            RSADecryptor instance
            
        Raises:
            RSACryptoError: If key cannot be loaded from settings
        """
        from config.settings import settings
        
        # Try PEM string first (for environment variables)
        if hasattr(settings, 'RSA_PRIVATE_KEY_PEM') and settings.RSA_PRIVATE_KEY_PEM:
            return RSADecryptor(private_key_pem=settings.RSA_PRIVATE_KEY_PEM)
        
        # Try file path
        if hasattr(settings, 'RSA_PRIVATE_KEY_PATH') and settings.RSA_PRIVATE_KEY_PATH:
            return RSADecryptor(private_key_path=settings.RSA_PRIVATE_KEY_PATH)
        
        # Try environment variable as fallback
        env_key_path = os.getenv('RSA_PRIVATE_KEY_PATH')
        if env_key_path:
            return RSADecryptor(private_key_path=env_key_path)
        
        env_key_pem = os.getenv('RSA_PRIVATE_KEY_PEM')
        if env_key_pem:
            return RSADecryptor(private_key_pem=env_key_pem)
        
        raise RSACryptoError(
            "RSA private key not configured. Set RSA_PRIVATE_KEY_PATH or RSA_PRIVATE_KEY_PEM in settings or environment."
        )


def decrypt_password(encrypted_password: str) -> str:
    """
    Convenience function to decrypt RSA-encrypted password using settings.
    
    Args:
        encrypted_password: Base64-encoded RSA-encrypted password
        
    Returns:
        Decrypted plain text password
        
    Raises:
        RSACryptoError: If decryption fails
    """
    decryptor = RSADecryptor.load_from_settings()
    return decryptor.decrypt_password(encrypted_password)

