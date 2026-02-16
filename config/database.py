"""
Database configuration and session management with multitenancy support
"""
from sqlalchemy import create_engine, event, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from typing import Generator, AsyncGenerator

from config.settings import settings

# Database configuration from settings
DATABASE_URL = settings.DATABASE_URL

# ============================================================================
# SYNC DATABASE (for sync routes)
# ============================================================================

# Create engine with connection pooling using settings
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=settings.DB_POOL_PRE_PING,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    echo=settings.SQL_ECHO
)

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()

def get_db() -> Generator[Session, None, None]:
    """
    Dependency function to get database session (sync).
    Yields a database session and ensures it's closed after use.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ============================================================================
# ASYNC DATABASE (for async routes)
# ============================================================================

# Global async engine and session factory
_async_engine = None
_async_session_factory = None


def get_async_engine():
    """Get or create async database engine"""
    global _async_engine
    if _async_engine is None:
        # Convert sync URL to async URL
        async_database_url = DATABASE_URL.replace('postgresql://', 'postgresql+asyncpg://')
        if async_database_url == DATABASE_URL:
            # If already async URL, use as-is
            async_database_url = DATABASE_URL
        
        _async_engine = create_async_engine(
            async_database_url,
            pool_pre_ping=settings.DB_POOL_PRE_PING,
            pool_size=settings.DB_POOL_SIZE,
            max_overflow=settings.DB_MAX_OVERFLOW,
            echo=settings.SQL_ECHO
        )
    return _async_engine


def get_async_session_factory():
    """Get or create async session factory"""
    global _async_session_factory
    if _async_session_factory is None:
        engine = get_async_engine()
        _async_session_factory = async_sessionmaker(
            engine,
            class_=AsyncSession,
            expire_on_commit=False
        )
    return _async_session_factory


async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency function to get async database session.
    Yields an async database session and ensures it's closed after use.
    """
    session_factory = get_async_session_factory()
    async with session_factory() as session:
        try:
            yield session
        finally:
            await session.close()

