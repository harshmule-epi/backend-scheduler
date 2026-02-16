"""
Schedule Writer
Writes solved schedule assignments to database with tenant context.
All writes are tenant/department scoped with RLS enforcement.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import update, and_
from typing import List, Dict, Any
from datetime import datetime, timezone, timedelta
from models import Assignment, Violation, ScheduleRun
from .context_manager import TenantSchedulingContext

# Timezone helper for EST/EDT (America/New_York)
try:
    from zoneinfo import ZoneInfo
    EST_TIMEZONE = ZoneInfo("America/New_York")
except ImportError:
    # Fallback for Python < 3.9
    try:
        import pytz
        EST_TIMEZONE = pytz.timezone("America/New_York")
    except ImportError:
        # If neither is available, use UTC offset (EST is UTC-5, EDT is UTC-4)
        # This is a fallback and won't handle DST automatically
        EST_TIMEZONE = timezone(timedelta(hours=-5))  # EST offset (doesn't handle DST)


def get_est_time() -> datetime:
    """
    Get current time in EST/EDT (America/New_York timezone).
    Automatically handles daylight saving time (EST/EDT).
    Returns naive datetime (without timezone info) for database storage.
    """
    utc_now = datetime.utcnow()
    
    # Convert UTC to EST/EDT
    if hasattr(EST_TIMEZONE, 'localize'):
        # pytz timezone
        est_time = EST_TIMEZONE.fromutc(utc_now.replace(tzinfo=None))
        # Return naive datetime (remove timezone info for database storage)
        return est_time.replace(tzinfo=None)
    else:
        # zoneinfo or timezone offset
        utc_time = utc_now.replace(tzinfo=timezone.utc)
        est_time = utc_time.astimezone(EST_TIMEZONE)
        # Return naive datetime (remove timezone info for database storage)
        return est_time.replace(tzinfo=None)


class TenantScheduleWriter:
    """
    Writes schedule results to database with tenant isolation.
    """
    
    def __init__(self, context: TenantSchedulingContext):
        self.context = context
        self.db = context.db
    
    async def write_assignments(self, solution: Dict[str, Any]):
        """
        Write assignments to assignments table using ORM.
        Bulk insert for performance.
        
        Each assignment includes:
        - tenant_id, department_id (from context)
        - resident_id, rotation_id, block_id (from solution)
        - status='Assigned', source='Auto-generated'
        - schedule_run_id (from context)
        - fairness_score: NULL (overall fairness score is stored in schedule_runs.fairness_score)
        - created_at=now()
        """
        assignments = solution['assignments']
        
        if not assignments:
            return
        
        # Create assignment objects
        assignment_objects = []
        for assignment in assignments:
            assignment_obj = Assignment(
                tenant_id=int(self.context.tenant_id),
                department_id=int(self.context.department_id),
                resident_id=int(assignment['resident_id']),
                rotation_id=int(assignment['rotation_id']),
                block_id=int(assignment['block_id']),
                schedule_run_id=int(self.context.run_id),
                status='Assigned',
                source='Auto-generated',
                fairness_score=None,  # NULL - overall fairness score is in schedule_runs.fairness_score (NUMERIC(5,2) can't hold large objective values)
                validation_status=None,  # Will be updated after validation (NULL initially, then 'Pass', 'Warning', or 'Failed')
                created_at=get_est_time()
            )
            assignment_objects.append(assignment_obj)
        
        # Bulk insert
        try:
            self.db.add_all(assignment_objects)
            await self.db.commit()
        except Exception as e:
            await self.db.rollback()
            raise Exception(f"Failed to write assignments: {str(e)}")
    
    async def write_violations(self, violations: List[Dict]):
        """
        Write rule violations to violations table using ORM.
        
        Each violation includes:
        - tenant_id, department_id
        - assignment_id (if applicable)
        - rule_id (integer) or rule_code (string) - will be converted to rule_id
        - resident_id, block_id
        - message, severity
        - schedule_run_id
        - resolved=false
        """
        if not violations:
            return
        
        # Create a mapping of rule_code to rule_id from context
        rule_code_to_id = {rule['rule_code']: rule['rule_id'] for rule in self.context.rules}
        
        violation_objects = []
        for violation in violations:
            # Convert rule_code (string) to rule_id (integer) if needed
            rule_id = violation.get('rule_id')
            if isinstance(rule_id, str):
                # It's a rule_code, look up the actual rule_id
                rule_id = rule_code_to_id.get(rule_id)
                if rule_id is None:
                    print(f"Warning: Rule code '{violation.get('rule_id')}' not found in active rules, skipping violation")
                    continue
            elif rule_id is None:
                # Try rule_code as fallback
                rule_code = violation.get('rule_code')
                if rule_code:
                    rule_id = rule_code_to_id.get(rule_code)
                    if rule_id is None:
                        print(f"Warning: Rule code '{rule_code}' not found in active rules, skipping violation")
                        continue
                else:
                    print(f"Warning: Violation missing both rule_id and rule_code, skipping violation")
                    continue
            
            # Ensure rule_id is an integer
            rule_id = int(rule_id)
            
            violation_obj = Violation(
                tenant_id=int(self.context.tenant_id),
                department_id=int(self.context.department_id),
                assignment_id=int(violation['assignment_id']) if violation.get('assignment_id') else None,
                rule_id=rule_id,
                resident_id=int(violation['resident_id']) if violation.get('resident_id') else None,
                block_id=int(violation['block_id']) if violation.get('block_id') else None,
                schedule_run_id=int(self.context.run_id),
                message=violation.get('message'),
                severity=violation.get('severity', 'Major'),
                resolved=False,
                created_at=get_est_time()
            )
            violation_objects.append(violation_obj)
        
        try:
            self.db.add_all(violation_objects)
            await self.db.commit()
        except Exception as e:
            await self.db.rollback()
            raise Exception(f"Failed to write violations: {str(e)}")
    
    async def update_run_status(self, status: str, metadata: Dict[str, Any]):
        """
        Update schedule_runs table with final status and metadata using ORM.
        Using filter pattern similar to examples.
        
        This method handles aborted transactions by rolling back first.
        """
        # Rollback any aborted transaction before attempting update
        # This prevents "current transaction is aborted" errors from PostgreSQL
        try:
            await self.db.rollback()
        except Exception:
            # Ignore rollback errors (transaction might not be aborted)
            pass
        
        stmt = update(ScheduleRun).filter(
            ScheduleRun.id == int(self.context.run_id),
            ScheduleRun.tenant_id == int(self.context.tenant_id),
            ScheduleRun.department_id == int(self.context.department_id)
        ).values(
            status=status,
            execution_time_seconds=metadata.get('execution_time', 0),
            fairness_score=metadata.get('fairness_score', 0),
            total_assignments=metadata.get('total_assignments', 0),
            total_violations=metadata.get('total_violations', 0),
            critical_violations=metadata.get('critical_violations', 0),
            completed_at=get_est_time() if status in ['COMPLETED', 'FAILED'] else None,
            error_message=(metadata.get('error_message') or '')[:500] if metadata.get('error_message') else None
        )
        
        try:
            await self.db.execute(stmt)
            await self.db.commit()
        except Exception as e:
            # Rollback again on error, then re-raise
            try:
                await self.db.rollback()
            except Exception:
                pass
            raise Exception(f"Failed to update run status: {str(e)}")

