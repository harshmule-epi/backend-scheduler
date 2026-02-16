"""
Application settings and configuration
"""
from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import Optional, List, Union


class Settings(BaseSettings):
    """Application settings"""
    
    # Application
    APP_NAME: str = "Multi-Tenant Scheduling System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    
    # Server Configuration
    HOST: str = "0.0.0.0"
    # HOST: str = "172.16.16.163"
    PORT: int = 8000
    RELOAD: bool = False
    WORKERS: int = 1
    
    # API Configuration
    API_PREFIX: str = "/api/v1"
    DOCS_URL: str = "/api/docs"
    REDOC_URL: str = "/api/redoc"
    OPENAPI_URL: str = "/api/openapi.json"
    
    # CORS Configuration (can be string with comma-separated values or list)
    # For development, explicitly allow localhost origins
    CORS_ORIGINS: Union[str, List[str]] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]  # In production, specify exact origins
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: Union[str, List[str]] = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
    CORS_ALLOW_HEADERS: Union[str, List[str]] = ["Authorization", "Content-Type", "Accept", "Origin", "X-Requested-With"]
    
    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")] if "," in v else [v]
        return v
    
    @field_validator("CORS_ALLOW_METHODS", mode="before")
    @classmethod
    def parse_cors_methods(cls, v):
        if isinstance(v, str):
            return [method.strip() for method in v.split(",")] if "," in v else [v]
        return v
    
    @field_validator("CORS_ALLOW_HEADERS", mode="before")
    @classmethod
    def parse_cors_headers(cls, v):
        if isinstance(v, str):
            return [header.strip() for header in v.split(",")] if "," in v else [v]
        return v
    
    # Database Configuration
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/scheduling_platform"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_PRE_PING: bool = True
    SQL_ECHO: bool = False
    
    # Security
    SECRET_KEY: str = "your-secret-key-change-in-production"
    JWT_SECRET_KEY: str = "your-jwt-secret-key-change-in-production"  # Separate key for JWT signing
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30  # 30 days
    AUTH_PROVIDER: str = "LOCAL"  # Options: LOCAL, COGNITO, HYBRID
    REVOKE_REFRESH_ON_LOGOUT: bool = False  # Whether to revoke all refresh tokens on logout
    
    # Password hashing
    PASSWORD_HASH_ALGORITHM: str = "bcrypt"
    PASSWORD_MIN_LENGTH: int = 8
    BCRYPT_ROUNDS: int = 12  # bcrypt cost factor
    
    # Account security
    MAX_FAILED_LOGIN_ATTEMPTS: int = 5
    ACCOUNT_LOCKOUT_DURATION_MINUTES: int = 15
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 60  # 1 hour
    
    # RSA Encryption (for password transmission)
    # Path to RSA private key PEM file, or use RSA_PRIVATE_KEY_PEM for inline key
    RSA_PRIVATE_KEY_PATH: Optional[str] = None
    # PEM-encoded RSA private key string (alternative to file path)
    # Useful for environment variables or secrets management
    RSA_PRIVATE_KEY_PEM: Optional[str] = None
    
    # Multitenancy
    DEFAULT_TENANT_ID: Optional[str] = None
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

     # Email Configuration
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_USE_TLS: bool = True
    SMTP_FROM_EMAIL: str = "ankita.amate@extrapreneursindia.com"
    SMTP_FROM_NAME: str = "Multi-Tenant Scheduling System"
    FRONTEND_URL: str = "http://localhost:3000"  # Frontend URL for password reset links
    
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        env_file_encoding = "utf-8"


# Global settings instance
settings = Settings()
