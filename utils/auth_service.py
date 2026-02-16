"""
Authentication service with encryption and MD5 password hashing
"""
import os
import base64
import hashlib
from cryptography.fernet import Fernet


class AuthService:
    """
    Authentication service for password encryption/decryption and hashing.
    
    WARNING: MD5 is not secure for password storage. This is for compatibility with existing system.
    Consider migrating to bcrypt in the future.
    """
    
    def __init__(self):
        """
        Initialize AuthService with encryption key
        
        In production, store ENCRYPTION_KEY in environment variables or secure vault
        """
        # Get encryption key from environment variable or generate one
        encryption_key = os.getenv('ENCRYPTION_KEY')
        if not encryption_key:
            # For development only - in production, this should be set in environment
            encryption_key = base64.urlsafe_b64encode(b'your-32-byte-secret-key-here!' + b'pad')[:44]
        
        if isinstance(encryption_key, str):
            encryption_key = encryption_key.encode()
            
        self.cipher_suite = Fernet(encryption_key)
    
    @staticmethod
    def generate_encryption_key() -> str:
        """
        Generate a new Fernet encryption key
        
        Run this once and store the key securely in your environment variables
        """
        key = Fernet.generate_key()
        return key.decode()
    
    def decrypt_password(self, encrypted_password: str) -> str:
        """
        Decrypt the password received from frontend using Fernet symmetric encryption
        
        Args:
            encrypted_password: Base64 encoded encrypted password from frontend
            
        Returns:
            Decrypted plain text password
        """
        try:
            # Remove any whitespace
            encrypted_password = encrypted_password.strip()
            
            # Decrypt the password
            decrypted = self.cipher_suite.decrypt(encrypted_password.encode())
            return decrypted.decode('utf-8')
            
        except Exception as e:
            # If decryption fails with Fernet, try base64 decode as fallback
            try:
                decoded = base64.b64decode(encrypted_password).decode('utf-8')
                return decoded
            except:
                # Return original if all decryption methods fail
                raise ValueError(f"Failed to decrypt password: {str(e)}")
    
    def encrypt_password(self, plain_password: str) -> str:
        """
        Encrypt password for transmission (used by frontend)
        
        Args:
            plain_password: Plain text password
            
        Returns:
            Base64 encoded encrypted password
        """
        try:
            encrypted = self.cipher_suite.encrypt(plain_password.encode())
            return encrypted.decode('utf-8')
        except Exception as e:
            raise ValueError(f"Failed to encrypt password: {str(e)}")
    
    @staticmethod
    def hash_password_md5(plain_password: str) -> str:
        """
        Hash password using MD5 for database storage
        
        WARNING: MD5 is not secure. This is for compatibility with existing system.
        Consider migrating to bcrypt in the future.
        
        Args:
            plain_password: Plain text password
            
        Returns:
            MD5 hashed password (32 character hex string)
        """
        return hashlib.md5(plain_password.encode('utf-8')).hexdigest()
    
    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """
        Verify password against stored MD5 hash
        
        Args:
            plain_password: Plain text password to verify
            hashed_password: Stored MD5 hashed password
            
        Returns:
            True if password matches, False otherwise
        """
        try:
            # Generate MD5 hash of plain password
            password_hash = hashlib.md5(plain_password.encode('utf-8')).hexdigest()
            
            # Compare with stored hash
            return password_hash.lower() == hashed_password.lower()
                
        except Exception as e:
            print(f"Password verification error: {str(e)}")
            return False

