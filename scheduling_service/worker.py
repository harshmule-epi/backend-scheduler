"""
Scheduling Worker Process
Runs schedule generation in a separate process to avoid blocking FastAPI.
"""

import asyncio
import logging
from typing import Dict, Any
from datetime import datetime

# Configure logging for worker process
logging.basicConfig(
    level=logging.INFO,
    format='[WORKER] %(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def run_schedule_process(run_id: int, tenant_id: int, department_id: int) -> Dict[str, Any]:
    """
    Synchronous entry point for ProcessPoolExecutor.
    Creates a new event loop and runs async scheduling engine.
    
    This function:
    1. Creates a new event loop (required for async operations in worker process)
    2. Creates isolated DB session
    3. Sets tenant schema context
    4. Executes the scheduling engine
    5. Handles errors and updates status appropriately
    6. Ensures session is properly closed
    
    Args:
        run_id: Schedule run ID
        tenant_id: Tenant ID
        department_id: Department ID
        
    Returns:
        Dict with execution result (for logging/debugging)
    """
    # Create new event loop for this worker process
    # (ProcessPoolExecutor runs in separate process, needs its own loop)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    try:
        logger.info(f"[WORKER] Starting schedule generation for run_id={run_id}, tenant_id={tenant_id}, department_id={department_id}")
        
        # Run async scheduling in this loop
        result = loop.run_until_complete(
            _run_schedule_async(run_id, tenant_id, department_id)
        )
        
        logger.info(f"[WORKER] Schedule generation completed for run_id={run_id}, status={result.get('status')}")
        return result
        
    except Exception as e:
        error_message = str(e)
        logger.error(f"[WORKER] Schedule generation failed for run_id={run_id}: {error_message}")
        
        # Try to update status to FAILED
        try:
            loop.run_until_complete(
                _update_status_to_failed(run_id, tenant_id, error_message)
            )
        except Exception as update_error:
            logger.error(f"[WORKER] Failed to update run status to FAILED: {str(update_error)}")
        
        return {
            'run_id': str(run_id),
            'status': 'FAILED',
            'error_message': error_message[:500]  # Truncate
        }
    
    finally:
        # Clean up event loop
        try:
            # Cancel any remaining tasks
            pending = asyncio.all_tasks(loop)
            for task in pending:
                task.cancel()
            
            # Wait for cancellations
            if pending:
                loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            
            loop.close()
            logger.info(f"[WORKER] Closed event loop for run_id={run_id}")
        except Exception as cleanup_error:
            logger.error(f"[WORKER] Error cleaning up event loop: {str(cleanup_error)}")


async def _run_schedule_async(run_id: int, tenant_id: int, department_id: int) -> Dict[str, Any]:
    """
    Async function that executes schedule generation.
    Called from worker process with new event loop.
    
    IMPORTANT: Creates a fresh async engine and session factory for this worker process
    to avoid "Future attached to a different loop" errors.
    """
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
    from config.settings import settings
    from scheduling_service.engine.cohort_main_engine import CohortSchedulerEngine
    from scheduling_service.utils.schema import set_tenant_schema_context
    
    # Create a FRESH async engine for this worker process's event loop
    # This ensures no async objects are shared across different event loops
    from config.database import DATABASE_URL
    async_database_url = DATABASE_URL.replace('postgresql://', 'postgresql+asyncpg://')
    
    # Create new engine bound to current event loop (worker process's loop)
    worker_engine = create_async_engine(
        async_database_url,
        pool_pre_ping=settings.DB_POOL_PRE_PING,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        echo=settings.SQL_ECHO
    )
    
    # Create new session factory bound to this engine
    session_factory = async_sessionmaker(
        worker_engine,
        class_=AsyncSession,
        expire_on_commit=False
    )
    
    # Create isolated DB session for worker process
    db = session_factory()
    
    try:
        # Set tenant schema context (required for RLS and schema isolation)
        await set_tenant_schema_context(db, tenant_id)
        # Flush to ensure search_path is immediately applied before any queries
        await db.flush()
        
        # Update status to RUNNING (engine will update it, but we do it here for clarity)
        await _update_status_to_running(db, run_id, tenant_id)
        
        # Execute scheduling engine with isolated session
        # Using CohortSchedulerEngine for cohort-driven scheduling
        engine = CohortSchedulerEngine(run_id, db, tenant_id=tenant_id, department_id=department_id)
        result = await engine.execute()
        
        return result
        
    except Exception as e:
        # Re-raise to be handled by sync wrapper
        raise
    finally:
        # Always close the session and engine
        try:
            await db.close()
            logger.info(f"[WORKER] Closed DB session for run_id={run_id}")
        except Exception as close_error:
            logger.error(f"[WORKER] Error closing DB session for run_id={run_id}: {str(close_error)}")
        
        # Close the engine to free resources
        try:
            await worker_engine.dispose()
            logger.info(f"[WORKER] Disposed async engine for run_id={run_id}")
        except Exception as engine_error:
            logger.error(f"[WORKER] Error disposing engine for run_id={run_id}: {str(engine_error)}")


async def _update_status_to_running(db, run_id: int, tenant_id: int) -> None:
    """Update schedule_run status to RUNNING."""
    from models import ScheduleRun
    from sqlalchemy import update
    from scheduling_service.utils.schema import set_tenant_schema_context
    
    try:
        await set_tenant_schema_context(db, tenant_id)
        
        update_stmt = update(ScheduleRun).filter(
            ScheduleRun.id == run_id
        ).values(
            status='RUNNING',
            updated_at=datetime.utcnow()
        )
        await db.execute(update_stmt)
        await db.commit()
        logger.info(f"[WORKER] Updated run_id={run_id} status to RUNNING")
    except Exception as e:
        logger.warning(f"[WORKER] Failed to update status to RUNNING: {str(e)}")
        # Don't fail the whole process if status update fails


async def _update_status_to_failed(run_id: int, tenant_id: int, error_message: str) -> None:
    """Update schedule_run status to FAILED with error message."""
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
    from config.settings import settings
    from models import ScheduleRun
    from sqlalchemy import select, update
    from scheduling_service.utils.schema import set_tenant_schema_context
    
    # Truncate error message to 500 characters
    error_message_truncated = error_message[:500] if len(error_message) > 500 else error_message
    
    # Create a FRESH async engine for this worker process's event loop
    # This ensures no async objects are shared across different event loops
    from config.database import DATABASE_URL
    async_database_url = DATABASE_URL.replace('postgresql://', 'postgresql+asyncpg://')
    
    # Create new engine bound to current event loop (worker process's loop)
    worker_engine = create_async_engine(
        async_database_url,
        pool_pre_ping=settings.DB_POOL_PRE_PING,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        echo=settings.SQL_ECHO
    )
    
    # Create new session factory bound to this engine
    session_factory = async_sessionmaker(
        worker_engine,
        class_=AsyncSession,
        expire_on_commit=False
    )
    
    # Create DB session for status update
    db = session_factory()
    
    try:
        await set_tenant_schema_context(db, tenant_id)
        
        # Load run to get execution time
        stmt = select(ScheduleRun).filter(ScheduleRun.id == run_id)
        result = await db.execute(stmt)
        schedule_run = result.scalar_one_or_none()
        
        if schedule_run:
            execution_time = 0.0
            if schedule_run.created_at:
                execution_time = (datetime.utcnow() - schedule_run.created_at).total_seconds()
            
            # Update status to FAILED
            update_stmt = update(ScheduleRun).filter(
                ScheduleRun.id == run_id
            ).values(
                status='FAILED',
                error_message=error_message_truncated,
                execution_time_seconds=execution_time,
                updated_at=datetime.utcnow()
            )
            await db.execute(update_stmt)
            await db.commit()
            logger.info(f"[WORKER] Updated run_id={run_id} status to FAILED")
        else:
            logger.warning(f"[WORKER] Could not find schedule_run {run_id} to update status")
    except Exception as e:
        logger.error(f"[WORKER] Failed to update run status to FAILED: {str(e)}")
        try:
            await db.rollback()
        except:
            pass
    finally:
        try:
            await db.close()
        except:
            pass
        # Close the engine to free resources
        try:
            await worker_engine.dispose()
        except:
            pass

