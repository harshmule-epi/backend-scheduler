"""
Common Utilities for Report Service
Helper functions for data loading and processing.
"""
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, text

from models.resident import Resident
from models.block import Block
from models.rotation import Rotation
from models.assignment import Assignment
from models.schedule_run import ScheduleRun


def get_tenant_schema_name(tenant_id: int) -> str:
    """Get tenant schema name from tenant ID"""
    return f"tenant_{tenant_id}"


def set_tenant_schema_context_sync(db: Session, tenant_id: int) -> None:
    """
    Set PostgreSQL search_path to tenant schema for synchronous session.
    
    Args:
        db: Synchronous database session
        tenant_id: Tenant ID (Integer)
    """
    schema_name = get_tenant_schema_name(tenant_id)
    db.execute(text(f"SET search_path TO {schema_name}, core, public"))


class ReportCommonUtils:
    """Common utilities for report generation"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_residents(self, tenant_id: int, department_id: int, academic_year: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get all active residents for a tenant and department.
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            academic_year: Optional academic year filter (e.g., "2025-2026")
            
        Returns:
            List of resident dictionaries
        """
        query = self.db.query(Resident).filter(
            Resident.tenant_id == tenant_id,
            Resident.department_id == department_id,
            Resident.status == "Active"
        )
        
        # Filter by academic_year if provided
        if academic_year:
            query = query.filter(Resident.academic_year == academic_year)
        
        residents = query.all()
        
        return [
            {
                "id": r.id,
                "first_name": r.first_name,
                "last_name": r.last_name,
                "pgy_level": r.pgy_level,
                "track": r.track,
                "cohort": r.cohort,
                "academic_year": r.academic_year,
                "status": r.status
            }
            for r in residents
        ]
    
    def get_blocks(self, tenant_id: int, department_id: int, academic_year: str) -> List[Dict[str, Any]]:
        """
        Get all blocks for a tenant, department, and academic year.
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            academic_year: Academic year
            
        Returns:
            List of block dictionaries
        """
        blocks = self.db.query(Block).filter(
            Block.tenant_id == tenant_id,
            Block.department_id == department_id,
            Block.academic_year == academic_year,
            Block.is_active == True
        ).order_by(Block.block_number.asc()).all()
        
        return [
            {
                "id": b.id,
                "block_number": b.block_number,
                "start_date": b.start_date.isoformat() if b.start_date else None,
                "end_date": b.end_date.isoformat() if b.end_date else None,
                "academic_year": b.academic_year
            }
            for b in blocks
        ]
    
    def get_rotations(self, tenant_id: int, department_id: int) -> List[Dict[str, Any]]:
        """
        Get all active rotations for a tenant and department.
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            
        Returns:
            List of rotation dictionaries
        """
        rotations = self.db.query(Rotation).filter(
            Rotation.tenant_id == tenant_id,
            Rotation.department_id == department_id,
            Rotation.status == "Active"
        ).all()
        
        return [
            {
                "id": r.id,
                "name": r.name,
                "code": r.code,
                "min_capacity": r.min_capacity,
                "max_capacity": r.max_capacity,
                "display_order": getattr(r, "display_order", None),
                "rotation_category": getattr(r, "rotation_category", None) or "INPATIENT",
                "is_floor": getattr(r, "is_floor", False) or False,
                "shift_type": getattr(r, "shift_type", None) or "DAY",
            }
            for r in rotations
        ]
    
    def get_assignments(
        self,
        tenant_id: int,
        department_id: int,
        academic_year: str
    ) -> List[Dict[str, Any]]:
        """
        Get all assignments for a tenant, department, and academic year.
        Uses published schedules if available, otherwise falls back to the latest completed schedule.
        
        Args:
            tenant_id: Tenant ID
            department_id: Department ID
            academic_year: Academic year
            
        Returns:
            List of assignment dictionaries
        """
        # Get block IDs for the academic year
        block_ids = self.db.query(Block.id).filter(
            Block.tenant_id == tenant_id,
            Block.department_id == department_id,
            Block.academic_year == academic_year
        ).subquery()
        
        # First, check if there are any published schedules
        published_schedules = self.db.query(ScheduleRun.id).filter(
            ScheduleRun.tenant_id == tenant_id,
            ScheduleRun.department_id == department_id,
            ScheduleRun.academic_year == academic_year,
            ScheduleRun.published == True
        ).all()
        
        if published_schedules:
            # Use published schedules
            schedule_run_ids = [s.id for s in published_schedules]
            assignments = self.db.query(Assignment).join(
                Block, Assignment.block_id == Block.id
            ).join(
                ScheduleRun, Assignment.schedule_run_id == ScheduleRun.id
            ).filter(
                Assignment.tenant_id == tenant_id,
                Assignment.department_id == department_id,
                Assignment.block_id.in_(self.db.query(block_ids.c.id)),
                ScheduleRun.id.in_(schedule_run_ids),
                ScheduleRun.tenant_id == tenant_id,
                ScheduleRun.department_id == department_id,
                ScheduleRun.academic_year == academic_year
            ).all()
        else:
            # Fall back to latest completed schedule
            latest_completed = self.db.query(ScheduleRun).filter(
                ScheduleRun.tenant_id == tenant_id,
                ScheduleRun.department_id == department_id,
                ScheduleRun.academic_year == academic_year,
                ScheduleRun.status == 'COMPLETED'
            ).order_by(
                ScheduleRun.completed_at.desc().nulls_last(),
                ScheduleRun.created_at.desc()
            ).first()
            
            if latest_completed:
                # Use assignments from the latest completed schedule
                assignments = self.db.query(Assignment).join(
                    Block, Assignment.block_id == Block.id
                ).filter(
                    Assignment.tenant_id == tenant_id,
                    Assignment.department_id == department_id,
                    Assignment.block_id.in_(self.db.query(block_ids.c.id)),
                    Assignment.schedule_run_id == latest_completed.id
                ).all()
            else:
                # No published or completed schedules found
                assignments = []
        
        return [
            {
                "id": a.id,
                "resident_id": a.resident_id,
                "rotation_id": a.rotation_id,
                "block_id": a.block_id,
                "status": a.status,
                "fairness_score": float(a.fairness_score) if a.fairness_score else None
            }
            for a in assignments
        ]
    
    def _rotation_category(self, rotation_code: Optional[str]) -> str:
        """Map rotation code to category"""
        if not rotation_code:
            return "Other"
        code_upper = rotation_code.upper()
        if code_upper in ["ICU", "ICUN"]:
            return "ICU"
        if code_upper in ["NF", "NIGHT", "NIGHT FLOAT", "NIGHTFLOAT"]:
            return "Night Float"
        if code_upper in ["WARD", "WARDS", "GMED", "GM"]:
            return "Wards"
        if code_upper in ["CLINIC", "AMB", "OPD"]:
            return "Clinic"
        if code_upper in ["VAC", "VACATION"]:
            return "Vacation"
        if code_upper in ["RES", "RESEARCH"]:
            return "Research"
        if code_upper in ["ELEC", "ELECTIVE"]:
            return "Elective"
        return "Required"

