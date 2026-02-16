"""
Main Scheduling Engine
Orchestrates the complete schedule generation process.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text, and_
from typing import Dict, Any, List, Optional
import time
from datetime import datetime

from models import ScheduleRun, Resident, Rotation, Block, Preference
from .context_manager import TenantSchedulingContext
from .constraint_builder import TenantConstraintBuilder
from .optimizer import TenantOptimizer
from .schedule_writer import TenantScheduleWriter
from ..rules.rule_engine import TenantRuleEngine
from scheduling_service.utils.schema import set_tenant_schema_context, get_tenant_schema_name
from .preference_mapper import load_resident_preferences
from .fairness_calculator import calculate_fairness_score


class MultiTenantSchedulerEngine:
    """
    Multi-tenant scheduling engine using Google OR-Tools CP-SAT.
    Generates schedules for a specific tenant and department.
    """
    
    def __init__(self, run_id: int, db: AsyncSession, tenant_id: Optional[int] = None, department_id: Optional[int] = None):
        """
        Initialize the scheduling engine.
        
        Args:
            run_id: Schedule run ID
            db: Async database session
            tenant_id: Optional tenant ID (if provided, schema context will be set before loading metadata)
            department_id: Optional department ID (for initialization)
        """
        self.run_id = run_id
        self.db = db
        self.tenant_id = tenant_id
        self.department_id = department_id
        self.context: TenantSchedulingContext = None
        self.optimizer: TenantOptimizer = None
        self.writer: TenantScheduleWriter = None
        self.validator = None
    
    async def execute(self) -> Dict[str, Any]:
        """
        Execute complete schedule generation workflow.
        
        Steps:
        1. Load run metadata (tenant_id, department_id, academic_year, blocks)
        2. Initialize context (load dept config, rules, resource limits)
        3. Update status to RUNNING
        4. Load department data (residents, rotations, blocks, preferences)
        5. Build constraint model (hard + soft constraints)
        6. Solve optimization problem
        7. Validate solution against rules
        8. Write assignments and violations to database
        9. Update run status to COMPLETED or FAILED
        
        Returns: {
            'run_id': str,
            'status': 'COMPLETED' | 'FAILED',
            'fairness_score': float,
            'total_assignments': int,
            'total_violations': int,
            'execution_time': float
        }
        """
        start_time = time.time()
        
        try:
            # Step 1: Set schema context if tenant_id is available (from constructor)
            if self.tenant_id:
                await set_tenant_schema_context(self.db, self.tenant_id)
            
            # Step 2: Load run metadata (schema context should be set by now)
            run_data = await self.load_run_metadata()
            tenant_id = str(run_data['tenant_id'])  # Convert to string for context (RLS uses strings)
            department_id = str(run_data['department_id'])  # Convert to string for context (RLS uses strings)
            
            # Step 3: Initialize context (re-set schema context to ensure it's correct)
            self.context = TenantSchedulingContext(str(self.run_id), tenant_id, department_id, self.db)
            await self.context.initialize()
            
            self.optimizer = TenantOptimizer(self.context)
            self.writer = TenantScheduleWriter(self.context)
            
            # Step 3: Update status to RUNNING (matches DB check constraint: INITIATED, RUNNING, COMPLETED, FAILED, CANCELLED)
            await self.writer.update_run_status('RUNNING', {})
            
            # Step 4: Load department data (RLS automatically filters)
            print(f"Loading data for tenant {tenant_id}, department {department_id}...")
            print(f"Schedule range: blocks {run_data.get('start_block')}-{run_data.get('end_block')} for academic year {run_data.get('academic_year')}")
            residents = await self.load_residents(run_data.get('academic_year'))
            rotations = await self.load_rotations()
            blocks = await self.load_blocks()
            
            # Load preferences using mapper to convert to engine format
            # This maps existing preferences table (rank/weight) to engine format (preference_value)
            mapped_preferences = await load_resident_preferences(
                self.db,
                self.context.tenant_id_int,
                int(self.context.department_id),
                run_data.get('academic_year'),
                rotations=rotations,
                blocks=blocks
            )
            
            # Also load old format preferences for backward compatibility
            old_preferences = await self.load_preferences(run_data.get('academic_year'))
            
            # Merge: new mapped format takes precedence, fall back to old format
            preferences = old_preferences.copy()
            for resident_id, pref_data in mapped_preferences.items():
                if resident_id in preferences:
                    # Merge: new format takes precedence
                    preferences[resident_id] = {**preferences[resident_id], **pref_data}
                else:
                    preferences[resident_id] = pref_data
            
            total_pref_entries = sum(
                len(v.get("rotation", {})) + len(v.get("vacation", {})) + len(v.get("block", {}))
                if isinstance(v, dict) and any(k in v for k in ["rotation", "vacation", "block"])
                else len(v) if isinstance(v, dict) else 1
                for v in preferences.values()
            )
            print(f"Loaded {len(residents)} residents, {len(rotations)} rotations, {len(blocks)} blocks, {total_pref_entries} preference entries")
            
            if not residents or not rotations or not blocks:
                raise Exception("Missing required data: residents, rotations, or blocks")
            
            # Initialize rule engine validator
            self.validator = TenantRuleEngine(self.context, residents, rotations, blocks)
            
            # Step 5: Build constraint model
            print("Building constraint model...")
            builder = TenantConstraintBuilder(self.context)
            model, assignments, build_metadata = builder.build_model(residents, rotations, blocks, preferences)
            
            # Step 6: Solve optimization
            print("Solving optimization problem...")
            solution = self.optimizer.solve(model, assignments, build_metadata)
            
            print(f"Solver status: {solution['status']}")
            print(f"Objective value: {solution['objective_value']}")
            print(f"Solve time: {solution['solve_time']:.2f}s")
            
            if solution['status'] not in ['OPTIMAL', 'FEASIBLE']:
                # Generate detailed error message with rule information
                error_msg = self._generate_detailed_solver_error(solution, build_metadata)
                raise Exception(error_msg)
            
            # Step 7: Extract assignments from solution
            print("Extracting assignments from solution...")
            # The optimizer already extracts assignments, just convert IDs to integers
            assignments_list = []
            for assignment in solution.get('assignments', []):
                assignments_list.append({
                    'resident_id': int(assignment['resident_id']),
                    'block_id': int(assignment['block_id']),
                    'rotation_id': int(assignment['rotation_id'])
                })
            
            print(f"Generated {len(assignments_list)} assignments")
            
            # Step 8: Validate assignments against rules
            print("Validating assignments against rules...")
            validation_result = await self.validator.validate_schedule(assignments_list)
            violations = validation_result.get('violations', [])
            print(f"Found {len(violations)} violations")
            
            # Step 9: Calculate fairness score including preference satisfaction
            print("Calculating fairness score...")
            fairness_result = calculate_fairness_score(
                objective_value=solution.get('objective_value', 0),
                assignments=assignments_list,
                preferences=preferences,
                residents=residents,
                rotations=rotations,
                blocks=blocks,
                violations=violations
            )
            final_fairness_score = fairness_result['fairness_score']
            preference_satisfaction_pct = fairness_result['preference_satisfaction_pct']
            print(f"Fairness score: {final_fairness_score:.2f} (preference satisfaction: {preference_satisfaction_pct:.1f}%)")
            
            # Step 10: Write to database
            print("Writing assignments and violations to database...")
            # write_assignments expects a solution dict with 'assignments' key
            solution_dict = {'assignments': assignments_list}
            await self.writer.write_assignments(solution_dict)
            await self.writer.write_violations(violations)
            
            # Step 11: Update status to COMPLETED
            execution_time = time.time() - start_time
            await self.writer.update_run_status('COMPLETED', {
                'execution_time': execution_time,
                'fairness_score': final_fairness_score,
                'total_assignments': len(assignments_list),
                'total_violations': len(violations)
            })
            
            return {
                'run_id': str(self.run_id),
                'status': 'COMPLETED',
                'fairness_score': final_fairness_score,
                'preference_satisfaction_pct': preference_satisfaction_pct,
                'total_assignments': len(assignments_list),
                'total_violations': len(violations),
                'execution_time': execution_time
            }
            
        except Exception as e:
            error_message = str(e)
            # Truncate error message to 500 characters to fit database column (VARCHAR(500))
            error_message_truncated = error_message[:500] if len(error_message) > 500 else error_message
            print(f"Schedule generation failed: {error_message}")
            execution_time = time.time() - start_time
            
            # Rollback any aborted transaction before updating status
            try:
                await self.db.rollback()
            except Exception as rollback_error:
                print(f"Error rolling back transaction (non-fatal): {str(rollback_error)}")
            
            # Try to update status, but use a separate try-except to avoid masking the original error
            if self.writer:
                try:
                    await self.writer.update_run_status('FAILED', {
                        'error_message': error_message_truncated,
                        'execution_time': execution_time
                    })
                except Exception as status_update_error:
                    # If status update fails (e.g., transaction still aborted), log it but don't raise
                    print(f"Warning: Failed to update run status to FAILED: {str(status_update_error)}")
                    # Try one more rollback and commit to clear the transaction state
                    try:
                        await self.db.rollback()
                    except:
                        pass
            
            return {
                'run_id': str(self.run_id),
                'status': 'FAILED',
                'error_message': error_message_truncated,
                'execution_time': execution_time
            }
    
    def _generate_detailed_solver_error(self, solution: Dict[str, Any], metadata: Dict[str, Any] = None) -> str:
        """
        Generate detailed error message when solver fails.
        Includes information about which rules might be causing the issue.
        Optimized to fit within 500 character database limit while providing maximum useful information.
        """
        status = solution.get('status', 'UNKNOWN')
        error_details = solution.get('error_details', {})
        
        # Build error message parts (prioritized by importance)
        message_parts = []
        
        # 1. Status (most important)
        message_parts.append(f"Solver status: {status}")
        
        if error_details:
            active_hard_rules = error_details.get('active_hard_rules', [])
            if active_hard_rules:
                # 2. Rule codes that may be causing the issue (critical)
                message_parts.append(f"Active hard rules: {', '.join(active_hard_rules[:8])}")  # Limit to 8 rules
            
            # 3. Key issue description
            suggestions = error_details.get('suggestions', [])
            if suggestions:
                # Prioritize rule-specific suggestions
                rule_suggestions = {}
                for suggestion in suggestions:
                    # Extract rule code from suggestion
                    for rule_code in active_hard_rules:
                        if f"Rule {rule_code}" in suggestion or f"R{rule_code}" in suggestion:
                            if rule_code not in rule_suggestions:
                                # Extract key part of suggestion (first actionable item)
                                key_part = suggestion.split(':')[-1].strip()[:80] if ':' in suggestion else suggestion[:80]
                                rule_suggestions[rule_code] = key_part
                                break
                
                # Add top 3 most critical rule issues
                if rule_suggestions:
                    message_parts.append("Key issues:")
                    for rule_code in list(rule_suggestions.keys())[:3]:
                        msg = f"R{rule_code}: {rule_suggestions[rule_code]}"
                        if len(' | '.join(message_parts) + ' | ' + msg) <= 400:  # Leave room for stats
                            message_parts.append(msg)
                        else:
                            break
        else:
            # Fallback
            message_parts.append("Constraints cannot be satisfied simultaneously.")
            if metadata:
                active_rules = metadata.get('active_hard_rules', [])
                if active_rules:
                    message_parts.append(f"Rules: {', '.join(active_rules[:6])}")
        
        # Add solver statistics (if space allows)
        stats = solution.get('statistics', {})
        if stats:
            conflicts = stats.get('conflicts', 0)
            if conflicts > 0:
                stats_msg = f"Conflicts: {conflicts}"
                if len(' | '.join(message_parts) + ' | ' + stats_msg) <= 500:
                    message_parts.append(stats_msg)
        
        # Join with readable separator
        full_message = ' | '.join(message_parts)
        
        # Final truncation if needed (with ellipsis)
        if len(full_message) > 500:
            # Keep the most important parts (status + rules)
            essential = message_parts[0]  # Status
            if len(message_parts) > 1:
                essential += ' | ' + message_parts[1]  # Rules
            # Truncate with ellipsis
            full_message = essential[:497] + "..."
        
        return full_message
    
    async def load_run_metadata(self) -> Dict[str, Any]:
        """
        Load schedule run metadata from schedule_runs table using ORM.
        Using filter pattern similar to examples.
        
        IMPORTANT: Schema context MUST be set before calling this method.
        It should be set in execute() before calling this.
        """
        # Use explicit schema qualification if tenant_id is available
        # This ensures the query works even if search_path is not properly set
        if self.tenant_id:
            schema_name = get_tenant_schema_name(self.tenant_id)
            # Use raw SQL with explicit schema to ensure it works
            query = text(f"""
                SELECT id, tenant_id, department_id, academic_year, start_block, end_block, status
                FROM {schema_name}.schedule_runs
                WHERE id = :run_id
            """)
            result = await self.db.execute(query, {"run_id": self.run_id})
            row = result.first()
            
            if not row:
                raise Exception(f"Schedule run {self.run_id} not found in schema {schema_name}")
            
            return {
                'tenant_id': row[1],  # tenant_id
                'department_id': row[2],  # department_id
                'academic_year': row[3],  # academic_year
                'start_block': row[4],  # start_block
                'end_block': row[5],  # end_block
                'status': row[6]  # status
            }
        else:
            # Fallback: use ORM (requires search_path to be set)
            stmt = select(ScheduleRun).filter(ScheduleRun.id == int(self.run_id))
            result = await self.db.execute(stmt)
            schedule_run = result.scalar_one_or_none()
            
            if not schedule_run:
                raise Exception(f"Schedule run {self.run_id} not found. Ensure schema context is set correctly.")
            
            return {
                'tenant_id': schedule_run.tenant_id,
                'department_id': schedule_run.department_id,
                'academic_year': schedule_run.academic_year,
                'start_block': schedule_run.start_block,
                'end_block': schedule_run.end_block,
                'status': schedule_run.status
            }
    
    async def load_residents(self, academic_year: Optional[str] = None) -> List[Dict]:
        """
        Load residents for current department using ORM.
        RLS automatically filters by tenant_id and department_id.
        Using filter pattern similar to examples.
        
        Args:
            academic_year: Optional academic year filter (e.g., "2025-2026")
        """
        stmt = select(Resident).filter(
            Resident.status == 'Active'
        )
        # Filter by academic_year if provided
        if academic_year:
            stmt = stmt.filter(Resident.academic_year == academic_year)
        stmt = stmt.order_by(Resident.last_name, Resident.first_name)
        
        result = await self.db.execute(stmt)
        residents = result.scalars().all()
        
        return [
            {
                'resident_id': str(r.id),  # Keep key as resident_id for compatibility
                'first_name': r.first_name,
                'last_name': r.last_name,
                'email': r.email,
                'pgy_level': r.pgy_level,
                'cohort': r.cohort,
                'track': r.track,
                'academic_year': r.academic_year,
                'status': r.status
            }
            for r in residents
        ]
    
    async def load_rotations(self) -> List[Dict]:
        """
        Load rotations for current department using ORM.
        RLS automatically filters by tenant_id and department_id.
        Using filter pattern similar to examples.
        """
        stmt = select(Rotation).filter(
            Rotation.status == 'Active'
        ).order_by(Rotation.code)
        
        result = await self.db.execute(stmt)
        rotations = result.scalars().all()
        
        rotation_list = []
        for rot in rotations:
            rotation_dict = {
                'rotation_id': str(rot.id),  # Keep key as rotation_id for compatibility
                'code': rot.code,
                'name': rot.name,
                'min_capacity': rot.min_capacity,
                'max_capacity': rot.max_capacity,
                'duration_weeks': rot.duration_weeks,
                'is_elective': rot.is_elective,
                'eligible_pgy': rot.eligible_pgy or [],
                'requires_weekend_coverage': rot.requires_weekend_coverage,
                'exclusive_rule': rot.exclusive_rule,
                'rules': rot.rules,
                'status': rot.status,
                'duty_hours_per_week': rot.duty_hours_per_week
            }
            rotation_list.append(rotation_dict)
        
        return rotation_list
    
    async def load_blocks(self) -> List[Dict]:
        """
        Load blocks for current academic year and department using ORM.
        Filters blocks by the start_block and end_block range specified in the schedule run.
        RLS automatically filters by tenant_id and department_id.
        Using filter pattern similar to examples.
        """
        # Get academic year, start_block, and end_block from run metadata
        run_data = await self.load_run_metadata()
        academic_year = run_data['academic_year']
        start_block = run_data.get('start_block')
        end_block = run_data.get('end_block')
        
        # Build query with academic year filter
        stmt = select(Block).filter(
            Block.academic_year == academic_year
        )
        
        # Filter by start_block and end_block range if specified
        if start_block is not None:
            stmt = stmt.filter(Block.block_number >= start_block)
        if end_block is not None:
            stmt = stmt.filter(Block.block_number <= end_block)
        
        # Order by block_number to ensure proper sequence
        stmt = stmt.order_by(Block.block_number)
        
        result = await self.db.execute(stmt)
        blocks = result.scalars().all()
        
        return [
            {
                'block_id': str(b.id),  # Keep key as block_id for compatibility
                'academic_year': b.academic_year,
                'block_number': b.block_number,
                'start_date': b.start_date.isoformat() if b.start_date else None,
                'end_date': b.end_date.isoformat() if b.end_date else None
            }
            for b in blocks
        ]
    
    async def load_preferences(self, academic_year: Optional[str] = None) -> Dict[str, Dict[str, Any]]:
        """
        Load preferences for all residents for the academic year.
        Returns a nested dict: preferences[resident_id][rotation_id] = {'rank': int, 'weight': float}
        """
        # Set tenant schema context
        await set_tenant_schema_context(self.db, self.context.tenant_id_int)
        
        # Build base query
        stmt = select(Preference).filter(
            Preference.tenant_id == self.context.tenant_id_int,
            Preference.department_id == int(self.context.department_id)
        )
        
        # Filter by academic_year if provided
        if academic_year:
            stmt = stmt.filter(Preference.academic_year == academic_year)
        
        result = await self.db.execute(stmt)
        preferences_list = result.scalars().all()
        
        # Build nested dictionary: preferences[resident_id][rotation_id] = {'rank': rank, 'weight': weight}
        preferences_dict = {}
        for pref in preferences_list:
            if pref.resident_id and pref.rotation_id:
                resident_id = str(pref.resident_id)
                rotation_id = str(pref.rotation_id)
                
                if resident_id not in preferences_dict:
                    preferences_dict[resident_id] = {}
                
                preferences_dict[resident_id][rotation_id] = {
                    'rank': pref.rank if pref.rank else None,
                    'weight': float(pref.weight) if pref.weight else 1.0
                }
        
        return preferences_dict
