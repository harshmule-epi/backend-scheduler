"""
Cohort-Based Main Scheduling Engine
Orchestrates schedule generation using cohort-driven approach.

This engine implements the client's scheduling rules:
1. Cohort-first scheduling
2. 6+2 model (6 weeks inpatient + 2 weeks outpatient)
3. PGY-specific rules from database
4. Vacation placement rules
5. Mandatory rotations at fixed blocks
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from typing import Dict, Any, List, Optional
import time
from datetime import datetime

from models import ScheduleRun, Resident, Rotation, Block, Preference, CohortRotationSequence
from .context_manager import TenantSchedulingContext
from .cohort_planner import CohortPlanner
from .cohort_constraint_builder import CohortConstraintBuilder
from .optimizer import TenantOptimizer
from .schedule_writer import TenantScheduleWriter
from ..rules.rule_engine import TenantRuleEngine
from scheduling_service.utils.schema import set_tenant_schema_context, get_tenant_schema_name
from .preference_mapper import load_resident_preferences
from .fairness_calculator import calculate_fairness_score

import logging
logger = logging.getLogger(__name__)


class CohortSchedulerEngine:
    """
    Cohort-based scheduling engine.
    
    Key differences from MultiTenantSchedulerEngine:
    1. Uses CohortPlanner to determine rotation sequences
    2. Uses CohortConstraintBuilder for cohort-aware constraints
    3. Loads rules from database dynamically
    4. Supports partial regeneration (block subset)
    """
    
    def __init__(
        self,
        run_id: int,
        db: AsyncSession,
        tenant_id: Optional[int] = None,
        department_id: Optional[int] = None
    ):
        self.run_id = run_id
        self.db = db
        self.tenant_id = tenant_id
        self.department_id = department_id
        
        # Will be initialized
        self.context: TenantSchedulingContext = None
        self.cohort_planner: CohortPlanner = None
        self.optimizer: TenantOptimizer = None
        self.writer: TenantScheduleWriter = None
        self.validator = None
    
    async def execute(self) -> Dict[str, Any]:
        """
        Execute cohort-based schedule generation.
        
        Workflow:
        1. Load run metadata
        2. Initialize context and cohort planner
        3. Load data (residents, rotations, blocks, preferences)
        4. Plan cohort assignments
        5. Build constraint model
        6. Solve optimization
        7. Validate solution
        8. Write results
        9. Return summary
        """
        start_time = time.time()
        
        try:
            # Step 1: Set schema context
            if self.tenant_id:
                await set_tenant_schema_context(self.db, self.tenant_id)
            
            # Step 2: Load run metadata
            run_data = await self._load_run_metadata()
            tenant_id = int(run_data['tenant_id'])
            department_id = int(run_data['department_id'])
            academic_year = run_data['academic_year']
            
            print(f"[COHORT_ENGINE] Starting schedule generation for run {self.run_id}")
            print(f"[COHORT_ENGINE] Tenant: {tenant_id}, Department: {department_id}, Year: {academic_year}")
            print(f"[COHORT_ENGINE] Blocks: {run_data.get('start_block')} - {run_data.get('end_block')}")
            
            # Step 3: Initialize context
            self.context = TenantSchedulingContext(
                str(self.run_id),
                str(tenant_id),
                str(department_id),
                self.db
            )
            await self.context.initialize()
            
            self.optimizer = TenantOptimizer(self.context)
            self.writer = TenantScheduleWriter(self.context)
            
            # Update status to RUNNING
            await self.writer.update_run_status('RUNNING', {})
            
            # Step 4: Load data
            print("[COHORT_ENGINE] Loading data...")
            residents = await self._load_residents(academic_year)
            rotations = await self._load_rotations()
            blocks = await self._load_blocks(run_data)
            
            # Load preferences
            preferences = await load_resident_preferences(
                self.db,
                tenant_id,
                department_id,
                academic_year,
                rotations=rotations,
                blocks=blocks
            )
            
            print(f"[COHORT_ENGINE] Loaded: {len(residents)} residents, {len(rotations)} rotations, {len(blocks)} blocks")
            
            if not residents or not rotations or not blocks:
                raise Exception("Missing required data: residents, rotations, or blocks")
            
            # Step 5: Initialize cohort planner
            print("[COHORT_ENGINE] Initializing cohort planner...")
            self.cohort_planner = CohortPlanner(
                self.db,
                tenant_id,
                department_id,
                academic_year
            )
            await self.cohort_planner.initialize(residents, rotations, blocks)
            
            # Log cohort information
            cohorts = self.cohort_planner.get_cohorts()
            clinic_blocks = self.cohort_planner.get_all_clinic_blocks()
            print(f"[COHORT_ENGINE] Cohorts: {cohorts}")
            print(f"[COHORT_ENGINE] Clinic blocks: {clinic_blocks}")
            
            # Step 6: Initialize validator
            self.validator = TenantRuleEngine(self.context, residents, rotations, blocks)
            
            # Step 7: Build constraint model
            print("[COHORT_ENGINE] Building constraint model...")
            builder = CohortConstraintBuilder(self.context, self.cohort_planner)
            model, assignments, build_metadata = builder.build_model(
                residents, rotations, blocks, preferences
            )
            
            # Step 8: Solve optimization
            print("[COHORT_ENGINE] Solving optimization problem...")
            solution = self.optimizer.solve(model, assignments, build_metadata)
            
            print(f"[COHORT_ENGINE] Solver status: {solution['status']}")
            print(f"[COHORT_ENGINE] Objective value: {solution['objective_value']}")
            print(f"[COHORT_ENGINE] Solve time: {solution['solve_time']:.2f}s")
            
            if solution['status'] not in ['OPTIMAL', 'FEASIBLE']:
                error_msg = self._generate_detailed_error(solution, build_metadata)
                raise Exception(error_msg)
            
            # Step 9: Extract assignments
            print("[COHORT_ENGINE] Extracting assignments...")
            assignments_list = []
            for assignment in solution.get('assignments', []):
                assignments_list.append({
                    'resident_id': int(assignment['resident_id']),
                    'block_id': int(assignment['block_id']),
                    'rotation_id': int(assignment['rotation_id'])
                })
            
            print(f"[COHORT_ENGINE] Generated {len(assignments_list)} assignments")
            
            # Step 10: Validate
            print("[COHORT_ENGINE] Validating assignments...")
            validation_result = await self.validator.validate_schedule(assignments_list)
            violations = validation_result.get('violations', [])
            print(f"[COHORT_ENGINE] Found {len(violations)} violations")
            
            # Step 11: Calculate fairness
            print("[COHORT_ENGINE] Calculating fairness score...")
            fairness_result = calculate_fairness_score(
                objective_value=solution.get('objective_value', 0),
                assignments=assignments_list,
                preferences=preferences,
                residents=residents,
                rotations=rotations,
                blocks=blocks,
                violations=violations
            )
            
            fairness_score = fairness_result['fairness_score']
            preference_pct = fairness_result['preference_satisfaction_pct']
            print(f"[COHORT_ENGINE] Fairness: {fairness_score:.2f}, Preference satisfaction: {preference_pct:.1f}%")
            
            # Step 12: Write to database
            print("[COHORT_ENGINE] Writing results to database...")
            solution_dict = {'assignments': assignments_list}
            await self.writer.write_assignments(solution_dict)
            await self.writer.write_violations(violations)
            
            # Step 13: Update status to COMPLETED
            execution_time = time.time() - start_time
            await self.writer.update_run_status('COMPLETED', {
                'execution_time': execution_time,
                'fairness_score': fairness_score,
                'total_assignments': len(assignments_list),
                'total_violations': len(violations)
            })
            
            print(f"[COHORT_ENGINE] Schedule generation completed in {execution_time:.2f}s")
            
            return {
                'run_id': str(self.run_id),
                'status': 'COMPLETED',
                'fairness_score': fairness_score,
                'preference_satisfaction_pct': preference_pct,
                'total_assignments': len(assignments_list),
                'total_violations': len(violations),
                'execution_time': execution_time,
                'cohorts': cohorts,
                'clinic_blocks': clinic_blocks
            }
            
        except Exception as e:
            error_message = str(e)[:500]
            print(f"[COHORT_ENGINE] Schedule generation failed: {error_message}")
            execution_time = time.time() - start_time
            
            try:
                await self.db.rollback()
            except:
                pass
            
            if self.writer:
                try:
                    await self.writer.update_run_status('FAILED', {
                        'error_message': error_message,
                        'execution_time': execution_time
                    })
                except:
                    pass
            
            return {
                'run_id': str(self.run_id),
                'status': 'FAILED',
                'error_message': error_message,
                'execution_time': execution_time
            }
    
    async def _load_run_metadata(self) -> Dict[str, Any]:
        """Load schedule run metadata."""
        if self.tenant_id:
            schema_name = get_tenant_schema_name(self.tenant_id)
            query = text(f"""
                SELECT id, tenant_id, department_id, academic_year, start_block, end_block, status
                FROM {schema_name}.schedule_runs
                WHERE id = :run_id
            """)
            result = await self.db.execute(query, {"run_id": self.run_id})
            row = result.first()
            
            if not row:
                raise Exception(f"Schedule run {self.run_id} not found")
            
            return {
                'tenant_id': row[1],
                'department_id': row[2],
                'academic_year': row[3],
                'start_block': row[4],
                'end_block': row[5],
                'status': row[6]
            }
        else:
            stmt = select(ScheduleRun).filter(ScheduleRun.id == int(self.run_id))
            result = await self.db.execute(stmt)
            run = result.scalar_one_or_none()
            
            if not run:
                raise Exception(f"Schedule run {self.run_id} not found")
            
            return {
                'tenant_id': run.tenant_id,
                'department_id': run.department_id,
                'academic_year': run.academic_year,
                'start_block': run.start_block,
                'end_block': run.end_block,
                'status': run.status
            }
    
    async def _load_residents(self, academic_year: str) -> List[Dict]:
        """Load active residents for the academic year."""
        stmt = select(Resident).filter(
            Resident.status == 'Active'
        )
        if academic_year:
            stmt = stmt.filter(Resident.academic_year == academic_year)
        stmt = stmt.order_by(Resident.last_name, Resident.first_name)
        
        result = await self.db.execute(stmt)
        residents = result.scalars().all()
        
        return [
            {
                'resident_id': str(r.id),
                'first_name': r.first_name,
                'last_name': r.last_name,
                'email': r.email,
                'pgy_level': r.pgy_level,
                'cohort': r.cohort or 'A',
                'track': r.track or 'CATEGORICAL',
                'academic_year': r.academic_year,
                'status': r.status
            }
            for r in residents
        ]
    
    async def _load_rotations(self) -> List[Dict]:
        """Load active rotations with all cohort-based fields."""
        stmt = select(Rotation).filter(
            Rotation.status == 'Active'
        ).order_by(Rotation.code)
        
        result = await self.db.execute(stmt)
        rotations = result.scalars().all()
        
        return [
            {
                'rotation_id': str(r.id),
                'code': r.code,
                'name': r.name,
                'min_capacity': r.min_capacity or 0,
                'max_capacity': r.max_capacity,
                'is_elective': r.is_elective,
                'eligible_pgy': r.eligible_pgy or [],
                'forbidden_pgy': getattr(r, 'forbidden_pgy', None) or [],
                'rotation_category': getattr(r, 'rotation_category', 'INPATIENT') or 'INPATIENT',
                'shift_type': getattr(r, 'shift_type', 'DAY') or 'DAY',
                'is_clinic': getattr(r, 'is_clinic', False),
                'is_floor': getattr(r, 'is_floor', False),
                'pgy_block_limits': getattr(r, 'pgy_block_limits', None) or {},
                'is_mandatory': getattr(r, 'is_mandatory', False),
                'mandatory_block': getattr(r, 'mandatory_block', None),
                'mandatory_pgy': getattr(r, 'mandatory_pgy', None) or [],
                'requires_pairing': getattr(r, 'requires_pairing', False),
                'pairing_count': getattr(r, 'pairing_count', None),
                'pairing_pgy': getattr(r, 'pairing_pgy', None) or [],
                'track_eligibility': getattr(r, 'track_eligibility', None) or [],
                'requires_weekend_coverage': r.requires_weekend_coverage,
                'exclusive_rule': r.exclusive_rule,
                'duty_hours_per_week': r.duty_hours_per_week
            }
            for r in rotations
        ]
    
    async def _load_blocks(self, run_data: Dict) -> List[Dict]:
        """Load blocks for the schedule run."""
        academic_year = run_data['academic_year']
        start_block = run_data.get('start_block')
        end_block = run_data.get('end_block')
        
        stmt = select(Block).filter(
            Block.academic_year == academic_year
        )
        
        if start_block is not None:
            stmt = stmt.filter(Block.block_number >= start_block)
        if end_block is not None:
            stmt = stmt.filter(Block.block_number <= end_block)
        
        stmt = stmt.order_by(Block.block_number)
        
        result = await self.db.execute(stmt)
        blocks = result.scalars().all()
        
        return [
            {
                'block_id': str(b.id),
                'academic_year': b.academic_year,
                'block_number': b.block_number,
                'start_date': b.start_date.isoformat() if b.start_date else None,
                'end_date': b.end_date.isoformat() if b.end_date else None
            }
            for b in blocks
        ]
    
    def _generate_detailed_error(self, solution: Dict, metadata: Dict) -> str:
        """Generate detailed error message for solver failure."""
        status = solution.get('status', 'UNKNOWN')
        
        parts = [f"Solver status: {status}"]
        
        if metadata:
            hard_rules = metadata.get('active_hard_rules', [])
            if hard_rules:
                parts.append(f"Active rules: {', '.join(hard_rules[:8])}")
        
        error_details = solution.get('error_details', {})
        if error_details:
            suggestions = error_details.get('suggestions', [])
            if suggestions:
                parts.append("Check: " + suggestions[0][:100] if suggestions else "")
        
        return ' | '.join(parts)[:500]


# Factory function to get the appropriate engine
def get_scheduler_engine(
    run_id: int,
    db: AsyncSession,
    tenant_id: int = None,
    department_id: int = None,
    use_cohort_engine: bool = True
):
    """
    Factory function to get the appropriate scheduler engine.
    
    Args:
        use_cohort_engine: If True, use the new CohortSchedulerEngine.
                          If False, use the legacy MultiTenantSchedulerEngine.
    """
    if use_cohort_engine:
        return CohortSchedulerEngine(run_id, db, tenant_id, department_id)
    else:
        from .main_engine import MultiTenantSchedulerEngine
        return MultiTenantSchedulerEngine(run_id, db, tenant_id, department_id)

