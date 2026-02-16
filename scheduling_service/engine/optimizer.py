"""
OR-Tools Optimizer Wrapper
Wraps CP-SAT solver with tenant resource limits and execution monitoring.
"""

from ortools.sat.python import cp_model
from typing import Dict, List, Any, Tuple
from .context_manager import TenantSchedulingContext
import time


class TenantOptimizer:
    """
    OR-Tools CP-SAT solver wrapper with tenant-specific resource limits.
    """
    
    def __init__(self, context: TenantSchedulingContext):
        self.context = context
        self.solver = cp_model.CpSolver()
        
        # Set solver parameters based on tenant tier
        limits = context.resource_limits
        dept_config = context.department_config
        
        # Timeout: can be overridden by configuration
        timeout = dept_config.get('solver_timeout_override') or limits['solver_timeout']
        self.solver.parameters.max_time_in_seconds = timeout
        
        # CPU cores: can be overridden by configuration
        cpu_cores = dept_config.get('solver_cpu_cores_override') or limits['cpu_cores']
        self.solver.parameters.num_search_workers = cpu_cores
        
        self.solver.parameters.log_search_progress = dept_config.get('enable_solver_logging', True)
        
        # Optional solver parameters from configuration
        if dept_config.get('enable_parallel_search', True):
            self.solver.parameters.num_search_workers = max(1, cpu_cores)
        
        # Linearization level (0-2, higher = more aggressive)
        if 'solver_linearization_level' in dept_config:
            self.solver.parameters.linearization_level = dept_config['solver_linearization_level']
        
        # CP model presolve
        if 'solver_presolve' in dept_config:
            self.solver.parameters.cp_model_presolve = dept_config['solver_presolve']
    
    def solve(self, model: cp_model.CpModel, assignments: Dict, metadata: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Solve the constraint model.
        
        Args:
            model: CP-SAT model to solve
            assignments: Dictionary of assignment variables
            metadata: Optional metadata containing rule information for error reporting
        
        Returns: {
            'status': 'OPTIMAL' | 'FEASIBLE' | 'INFEASIBLE' | 'TIMEOUT' | 'UNKNOWN',
            'assignments': list of {'resident_id': x, 'block_id': y, 'rotation_id': z},
            'objective_value': float,
            'solve_time': float (seconds),
            'statistics': dict,
            'error_details': dict (only if status is INFEASIBLE or MODEL_INVALID)
        }
        """
        start_time = time.time()
        
        # Solve the model
        status = self.solver.Solve(model)
        
        solve_time = time.time() - start_time
        
        # Map status codes to strings
        status_map = {
            cp_model.OPTIMAL: 'OPTIMAL',
            cp_model.FEASIBLE: 'FEASIBLE',
            cp_model.INFEASIBLE: 'INFEASIBLE',
            cp_model.MODEL_INVALID: 'MODEL_INVALID',
            cp_model.UNKNOWN: 'UNKNOWN'
        }
        
        status_str = status_map.get(status, 'UNKNOWN')
        
        # Extract solution if found
        solution_assignments = []
        if status in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
            solution_assignments = self._extract_solution(assignments)
        
        # Build result
        result = {
            'status': status_str,
            'assignments': solution_assignments,
            'objective_value': self.solver.ObjectiveValue() if status in [cp_model.OPTIMAL, cp_model.FEASIBLE] else 0,
            'solve_time': solve_time,
            'statistics': {
                'conflicts': self.solver.NumConflicts(),
                'branches': self.solver.NumBranches(),
                'wall_time': self.solver.WallTime()
            }
        }
        
        # Generate detailed error information for failure statuses
        if status in [cp_model.INFEASIBLE, cp_model.MODEL_INVALID, cp_model.UNKNOWN]:
            result['error_details'] = self._generate_infeasibility_error(status_str, metadata)
        
        return result
    
    def _generate_infeasibility_error(self, status: str, metadata: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Generate detailed error information when solver returns INFEASIBLE.
        
        This helps identify which constraints/rules might be causing the infeasibility.
        """
        error_details = {
            'status': status,
            'reason': '',
            'active_hard_rules': [],
            'suggestions': []
        }
        
        if not metadata:
            error_details['reason'] = 'Unable to determine specific cause. Please check constraint parameters.'
            return error_details
        
        active_hard_rules = metadata.get('active_hard_rules', [])
        rule_descriptions = metadata.get('rule_descriptions', {})
        total_residents = metadata.get('total_residents', 0)
        total_rotations = metadata.get('total_rotations', 0)
        total_blocks = metadata.get('total_blocks', 0)
        
        error_details['active_hard_rules'] = active_hard_rules
        
        # Build detailed explanation
        reasons = []
        suggestions = []
        
        reasons.append(f"Solver status: {status}")
        
        # Add status-specific explanation
        if status == 'INFEASIBLE':
            reasons.append("The scheduling constraints cannot all be satisfied simultaneously.")
            reasons.append(f"Problem size: {total_residents} residents, {total_rotations} rotations, {total_blocks} blocks")
        elif status == 'MODEL_INVALID':
            reasons.append("The constraint model is invalid. This may indicate a programming error or corrupted constraint data.")
        elif status == 'UNKNOWN':
            reasons.append("Solver could not determine feasibility. May indicate timeout or solver error.")
        
        reasons.append(f"Active hard rules: {', '.join(active_hard_rules)}")
        
        # Get solver statistics for context
        conflicts = self.solver.NumConflicts()
        branches = self.solver.NumBranches()
        
        if conflicts > 0:
            reasons.append(f"Solver found {conflicts} conflicts during search")
        
        # Provide rule-specific suggestions
        rule_explanations = []
        for rule_code in active_hard_rules:
            description = rule_descriptions.get(rule_code, f'Rule {rule_code}')
            rule_explanations.append(f"  - {rule_code}: {description}")
            
            # Rule-specific suggestions
            if rule_code == 'R007':
                suggestions.append(f"Rule {rule_code} (Rotation Capacity): Check if min_capacity requirements can be met with available residents")
                suggestions.append(f"  → Verify rotation min/max capacity settings match available resident count")
            elif rule_code == 'R008':
                suggestions.append(f"Rule {rule_code} (PGY Eligibility): Verify all rotations have eligible PGY levels")
                suggestions.append(f"  → Check that rotations with eligible_pgy restrictions have matching residents")
            elif rule_code == 'R002':
                suggestions.append(f"Rule {rule_code} (Max ICU Blocks): Verify max_icu_blocks limits are achievable")
                suggestions.append(f"  → Consider increasing max_icu_blocks or reducing ICU rotation assignments")
            elif rule_code == 'R003':
                suggestions.append(f"Rule {rule_code} (Duty Hour Limits): Check ACGME duty hour compliance constraints")
                suggestions.append(f"  → Verify duty_hours_per_week settings are reasonable")
            elif rule_code == 'R010':
                suggestions.append(f"Rule {rule_code} (Jeopardy Coverage): Verify minimum jeopardy coverage requirements")
                suggestions.append(f"  → Check min_pgy1, min_pgy2, min_pgy3 parameters match available residents")
            elif rule_code == 'R001':
                suggestions.append(f"Rule {rule_code} (No Consecutive ICU/Night): Check for conflicts with consecutive block assignments")
                suggestions.append(f"  → Consider adjusting affected rotation codes or allowing some flexibility")
            elif rule_code == 'R004':
                suggestions.append(f"Rule {rule_code} (Vacation Gap): Verify minimum vacation gap requirements")
                suggestions.append(f"  → Check min_gap_weeks parameter is achievable with vacation blocks")
            elif rule_code == 'R009':
                suggestions.append(f"Rule {rule_code} (No Night Around Clinic): Check clinic and night shift assignments")
                suggestions.append(f"  → Ensure clinic rotations are not adjacent to night shifts")
            elif rule_code == 'R106':
                suggestions.append(f"Rule {rule_code} (PGY Exclusivity): Verify PGY-specific rotation restrictions")
                suggestions.append(f"  → Check that rotations requiring specific PGY levels have eligible residents")
        
        if rule_explanations:
            reasons.append("Active hard constraints:")
            reasons.extend(rule_explanations)
        
        # General suggestions
        suggestions.append("General troubleshooting:")
        suggestions.append("  → Review rotation capacity settings (min/max per rotation)")
        suggestions.append("  → Verify PGY eligibility for all rotations")
        suggestions.append("  → Check if there are enough residents to satisfy all requirements")
        suggestions.append("  → Consider relaxing some hard constraints or converting them to soft constraints")
        suggestions.append("  → Verify all blocks have eligible rotations for all residents")
        
        error_details['reason'] = '\n'.join(reasons)
        error_details['suggestions'] = suggestions
        
        return error_details
    
    def _extract_solution(self, assignments: Dict) -> List[Dict]:
        """
        Extract assigned rotations from solution.
        Only returns assignments where the BoolVar is True (value = 1).
        """
        solution = []
        
        for (resident_id, block_id, rotation_id), var in assignments.items():
            if self.solver.Value(var) == 1:
                solution.append({
                    'resident_id': resident_id,
                    'block_id': block_id,
                    'rotation_id': rotation_id
                })
        
        return solution

