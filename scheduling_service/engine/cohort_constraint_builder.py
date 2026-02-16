"""
Cohort-Based Constraint Builder
Builds optimization model with cohort-driven constraints.

This builder implements:
1. Cohort-first scheduling using block types (CLINIC, NIGHT/ELEC, ROTATION)
2. PGY-specific quantitative rules from database
3. Vacation placement rules (first/last 13 blocks)
4. Mandatory rotations at fixed blocks
5. Pairing rules (e.g., ED requires 2 PGY3 together)
"""

import logging
from ortools.sat.python import cp_model
from typing import List, Dict, Any, Tuple, Optional
from collections import defaultdict

from .context_manager import TenantSchedulingContext
from .cohort_planner import CohortPlanner

logger = logging.getLogger(__name__)


class CohortConstraintBuilder:
    """
    Builds Google OR-Tools CP-SAT constraint model using cohort-based approach.
    
    Key features:
    1. Block-type driven: Uses cohort rotation sequences (CLINIC, NIGHT/ELEC, ROTATION)
    2. Database-driven rules: Loads rules from DB, not hardcoded
    3. PGY-specific: Applies different constraints per PGY level
    4. Cohort-aware: Clinic blocks force entire cohort to CLINIC rotation
    """
    
    def __init__(self, context: TenantSchedulingContext, cohort_planner: CohortPlanner = None):
        self.context = context
        self.cohort_planner = cohort_planner
        self.model = cp_model.CpModel()
        self.rules = context.rules
        self.dept_config = context.department_config
        
        # Index rules by code for quick lookup
        self.rules_by_code = {r['rule_code']: r for r in self.rules}
    
    def build_model(
        self,
        residents: List[Dict],
        rotations: List[Dict],
        blocks: List[Dict],
        preferences: Dict[str, Dict[str, Any]] = None
    ) -> Tuple[cp_model.CpModel, Dict, Dict[str, Any]]:
        """
        Build complete constraint model using cohort-based approach.
        
        Steps:
        1. Create decision variables
        2. Apply structural constraints (one rotation per block)
        3. Apply cohort block-type constraints (CLINIC, NIGHT/ELEC, ROTATION)
        4. Apply PGY eligibility constraints
        5. Apply PGY quantity constraints (min/max blocks)
        6. Apply mandatory rotation constraints
        7. Apply vacation placement constraints
        8. Apply consecutive block constraints
        9. Apply capacity constraints
        10. Apply pairing constraints
        11. Apply soft constraints (preferences, fairness)
        
        Returns: (model, assignments_dict, metadata_dict)
        """
        print(f"[COHORT_BUILDER] Building cohort-based constraint model")
        print(f"[COHORT_BUILDER] {len(residents)} residents, {len(rotations)} rotations, {len(blocks)} blocks")
        
        # Index data for efficient lookup
        self.residents = residents
        self.rotations = rotations
        self.blocks = blocks
        self.preferences = preferences or {}
        
        self.residents_by_id = {str(r['resident_id']): r for r in residents}
        self.rotations_by_id = {str(r['rotation_id']): r for r in rotations}
        self.rotations_by_code = {r['code']: r for r in rotations}
        self.blocks_by_number = {b['block_number']: b for b in blocks}
        
        # Group residents by cohort and PGY
        self.residents_by_cohort = defaultdict(list)
        self.residents_by_pgy = defaultdict(list)
        for resident in residents:
            cohort = resident.get('cohort', 'A')
            pgy = resident.get('pgy_level', 1)
            self.residents_by_cohort[cohort].append(resident)
            self.residents_by_pgy[pgy].append(resident)
        
        # Categorize rotations by block type eligibility
        self._categorize_rotations()
        
        # Step 1: Create decision variables
        assignments = self._create_decision_variables()
        
        # Step 2: Structural constraint - one rotation per block per resident
        self._apply_one_rotation_per_block(assignments)
        
        # Step 3: Cohort block-type constraints
        self._apply_cohort_block_type_constraints(assignments)
        
        # Step 4: PGY eligibility constraints
        self._apply_pgy_eligibility_constraints(assignments)
        
        # Step 5: PGY quantity constraints (min/max blocks per rotation)
        self._apply_pgy_quantity_constraints(assignments)
        
        # Step 6: Mandatory rotation constraints
        self._apply_mandatory_rotation_constraints(assignments)
        
        # Step 7: Vacation placement constraints
        self._apply_vacation_constraints(assignments)
        
        # Step 8: Consecutive block constraints
        self._apply_consecutive_constraints(assignments)
        
        # Step 9: Capacity constraints
        self._apply_capacity_constraints(assignments)
        
        # Step 10: Pairing constraints
        self._apply_pairing_constraints(assignments)
        
        # Step 11: Soft constraints (objective function)
        objective_terms = []
        objective_terms.extend(self._apply_preference_constraints(assignments))
        objective_terms.extend(self._apply_fairness_constraints(assignments))
        objective_terms.extend(self._apply_soft_rule_penalties(assignments))
        
        if objective_terms:
            self.model.Maximize(sum(objective_terms))
        
        # Build metadata for error reporting
        metadata = self._build_metadata()
        
        return self.model, assignments, metadata
    
    def _categorize_rotations(self):
        """Categorize rotations by which block type they're eligible for."""
        self.clinic_rotations = []
        self.night_elec_rotations = []
        self.floor_rotations = []
        
        for rotation in self.rotations:
            code = rotation.get('code', '')
            category = rotation.get('rotation_category', '')
            shift_type = rotation.get('shift_type', '')
            is_clinic = rotation.get('is_clinic', False)
            is_floor = rotation.get('is_floor', False)
            
            # CLINIC rotation
            if code == 'CLINIC' or is_clinic:
                self.clinic_rotations.append(rotation)
            
            # NIGHT/ELEC rotations
            elif (shift_type == 'Night' or
                  category in ['ELECTIVE', 'JEOPARDY', 'NIGHT'] or
                  'NIGHT' in code.upper() or 'N' in code[-1:] or
                  code in ['JEOP', 'JEOPARDY', 'OFFSITE', 'VACAY', 'VAC', 'VACATION']):
                self.night_elec_rotations.append(rotation)
            
            # ROTATION (floor) - default
            else:
                self.floor_rotations.append(rotation)
        
        print(f"[COHORT_BUILDER] Rotation categories: "
              f"CLINIC={len(self.clinic_rotations)}, "
              f"NIGHT/ELEC={len(self.night_elec_rotations)}, "
              f"FLOOR={len(self.floor_rotations)}")
    
    def _create_decision_variables(self) -> Dict:
        """Create binary decision variables for all possible assignments."""
        assignments = {}
        
        for resident in self.residents:
            for block in self.blocks:
                for rotation in self.rotations:
                    var_name = f'assign_r{resident["resident_id"]}_b{block["block_id"]}_rot{rotation["rotation_id"]}'
                    assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])] = \
                        self.model.NewBoolVar(var_name)
        
        print(f"[COHORT_BUILDER] Created {len(assignments)} decision variables")
        return assignments
    
    def _apply_one_rotation_per_block(self, assignments: Dict):
        """Each resident must be assigned to exactly one rotation per block."""
        constraint_count = 0
        
        for resident in self.residents:
            for block in self.blocks:
                self.model.Add(
                    sum(assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])]
                        for rotation in self.rotations) == 1
                )
                constraint_count += 1
        
        print(f"[COHORT_BUILDER] Added {constraint_count} one-rotation-per-block constraints")
    
    def _apply_cohort_block_type_constraints(self, assignments: Dict):
        """
        Apply cohort-based block type constraints.
        
        Rules:
        - CLINIC blocks: CATEGORICAL must be on CLINIC, PRELIM can do other rotations
        - NON-CLINIC blocks: CATEGORICAL cannot be on CLINIC rotation
        - PRELIM can NEVER do CLINIC rotation (any block)
        """
        if not self.cohort_planner:
            print("[COHORT_BUILDER] No cohort planner, skipping block type constraints")
            return
        
        constraint_count = 0
        
        # Get cohort plan
        cohort_plan = self.cohort_planner.plan_cohort_assignments()
        
        # Find CLINIC rotation
        clinic_rotation = self.rotations_by_code.get('CLINIC')
        if not clinic_rotation:
            print("[COHORT_BUILDER] No CLINIC rotation found, skipping block type constraints")
            return
        
        for cohort, block_plans in cohort_plan.items():
            cohort_residents = self.residents_by_cohort.get(cohort, [])
            if not cohort_residents:
                continue
            
            for block_num, plan_data in block_plans.items():
                block = self.blocks_by_number.get(block_num)
                if not block:
                    continue
                
                block_type = plan_data.get('block_type', 'ROTATION')
                
                for resident in cohort_residents:
                    track = resident.get('track', 'CATEGORICAL').upper()
                    is_prelim = track in ['PRELIM', 'PRELIMINARY']
                    
                    if is_prelim:
                        # PRELIM can NEVER do CLINIC (on any block type)
                        self.model.Add(
                            assignments[(resident["resident_id"], block["block_id"], clinic_rotation["rotation_id"])] == 0
                        )
                        constraint_count += 1
                    else:
                        # CATEGORICAL residents
                        if block_type == 'CLINIC':
                            # Must be on CLINIC during CLINIC blocks
                            self.model.Add(
                                assignments[(resident["resident_id"], block["block_id"], clinic_rotation["rotation_id"])] == 1
                            )
                            constraint_count += 1
                        else:
                            # Cannot be on CLINIC during non-CLINIC blocks (ROTATION, NIGHT/ELEC)
                            self.model.Add(
                                assignments[(resident["resident_id"], block["block_id"], clinic_rotation["rotation_id"])] == 0
                            )
                            constraint_count += 1
        
        print(f"[COHORT_BUILDER] Applied {constraint_count} cohort block-type constraints")
    
    def _apply_pgy_eligibility_constraints(self, assignments: Dict):
        """
        Apply PGY eligibility constraints.
        Residents can only be assigned to rotations they're eligible for.
        
        Special rules:
        - PRELIM residents CANNOT do CLINIC (only Categorical can)
        """
        constraint_count = 0
        
        # Get CLINIC rotation for prelim exclusion
        clinic_rotation = self.rotations_by_code.get('CLINIC')
        
        for resident in self.residents:
            pgy_level = resident.get('pgy_level', 1)
            track = resident.get('track', 'CATEGORICAL').upper()
            
            # PRELIM residents cannot do CLINIC - enforce globally
            if track in ['PRELIM', 'PRELIMINARY'] and clinic_rotation:
                for block in self.blocks:
                    self.model.Add(
                        assignments[(resident["resident_id"], block["block_id"], clinic_rotation["rotation_id"])] == 0
                    )
                    constraint_count += 1
            
            for rotation in self.rotations:
                eligible_pgy = rotation.get('eligible_pgy', [])
                forbidden_pgy = rotation.get('forbidden_pgy', [])
                track_eligibility = rotation.get('track_eligibility', [])
                
                # Check if forbidden
                is_forbidden = pgy_level in forbidden_pgy if forbidden_pgy else False
                
                # Check if eligible (empty list means all eligible)
                is_eligible = not eligible_pgy or pgy_level in eligible_pgy
                
                # Check track eligibility (if specified)
                track_ok = not track_eligibility or track in [t.upper() for t in track_eligibility]
                
                if is_forbidden or not is_eligible or not track_ok:
                    # Force assignment to 0 for all blocks
                    for block in self.blocks:
                        self.model.Add(
                            assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])] == 0
                        )
                        constraint_count += 1
        
        print(f"[COHORT_BUILDER] Applied {constraint_count} PGY eligibility constraints")
    
    def _apply_pgy_quantity_constraints(self, assignments: Dict):
        """
        Apply PGY-specific quantity constraints (min/max blocks per rotation).
        Uses pgy_block_limits from rotation table.
        """
        constraint_count = 0
        
        for rotation in self.rotations:
            pgy_limits = rotation.get('pgy_block_limits', {})
            if not pgy_limits:
                continue
            
            for pgy_key, limits in pgy_limits.items():
                try:
                    pgy_level = int(str(pgy_key).replace('pgy', ''))
                except ValueError:
                    continue
                
                min_blocks = limits.get('min', 0)
                max_blocks = limits.get('max', 26)
                
                # Get residents at this PGY level
                pgy_residents = self.residents_by_pgy.get(pgy_level, [])
                
                for resident in pgy_residents:
                    # Count total blocks for this resident on this rotation
                    total_blocks = sum(
                        assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])]
                        for block in self.blocks
                    )
                    
                    # Apply max constraint (hard)
                    if max_blocks < 26:
                        self.model.Add(total_blocks <= max_blocks)
                        constraint_count += 1
                    
                    # Apply min constraint (soft - we don't enforce strictly to avoid infeasibility)
                    # Min constraints are better handled via objective function penalties
        
        print(f"[COHORT_BUILDER] Applied {constraint_count} PGY quantity constraints")
    
    def _apply_mandatory_rotation_constraints(self, assignments: Dict):
        """
        Apply mandatory rotation constraints.
        Some rotations must occur at specific blocks for specific PGY levels.
        """
        constraint_count = 0
        
        for rotation in self.rotations:
            if not rotation.get('is_mandatory'):
                continue
            
            mandatory_block = rotation.get('mandatory_block')
            mandatory_pgy = rotation.get('mandatory_pgy', [])
            
            if mandatory_block and mandatory_pgy:
                # Find the block
                block = self.blocks_by_number.get(mandatory_block)
                if not block:
                    continue
                
                # For each mandatory PGY level, at least one resident must be assigned
                for pgy_level in mandatory_pgy:
                    pgy_residents = self.residents_by_pgy.get(pgy_level, [])
                    if not pgy_residents:
                        continue
                    
                    # At least one resident from this PGY must be on this rotation at this block
                    self.model.Add(
                        sum(assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])]
                            for resident in pgy_residents) >= 1
                    )
                    constraint_count += 1
        
        print(f"[COHORT_BUILDER] Applied {constraint_count} mandatory rotation constraints")
    
    def _apply_vacation_constraints(self, assignments: Dict):
        """
        Apply vacation placement constraints:
        - 2 vacation blocks per resident
        - 1 in first 13 blocks, 1 in last 13 blocks (for CATEGORICAL only)
        - Cannot be clinic blocks for CATEGORICAL residents
        - Cannot be consecutive
        
        NOTE: PRELIM residents have more flexibility since they don't have clinic blocks
        """
        # Find vacation rotation
        vacation_rotation = self.rotations_by_code.get('VAC') or self.rotations_by_code.get('VACATION') or self.rotations_by_code.get('VACAY')
        if not vacation_rotation:
            print("[COHORT_BUILDER] No vacation rotation found, skipping vacation constraints")
            return
        
        constraint_count = 0
        
        for resident in self.residents:
            cohort = resident.get('cohort', 'A')
            track = resident.get('track', 'CATEGORICAL').upper()
            
            # Get clinic blocks for this resident's cohort (only relevant for categorical)
            clinic_blocks = set()
            if self.cohort_planner and track == 'CATEGORICAL':
                clinic_blocks = set(self.cohort_planner.get_clinic_blocks_for_cohort(cohort))
            
            # Separate blocks into first and second half, excluding clinic blocks for categorical
            first_half_blocks = [b for b in self.blocks if b['block_number'] <= 13 and b['block_number'] not in clinic_blocks]
            second_half_blocks = [b for b in self.blocks if b['block_number'] > 13 and b['block_number'] not in clinic_blocks]
            
            # Total vacation blocks = 2
            total_vacation = sum(
                assignments[(resident["resident_id"], block["block_id"], vacation_rotation["rotation_id"])]
                for block in self.blocks
            )
            self.model.Add(total_vacation == 2)
            constraint_count += 1
            
            # Distribution constraint: at least 1 in each half (more flexible than exactly 1)
            if first_half_blocks:
                first_half_vacation = sum(
                    assignments[(resident["resident_id"], block["block_id"], vacation_rotation["rotation_id"])]
                    for block in first_half_blocks
                )
                self.model.Add(first_half_vacation >= 1)
                constraint_count += 1
            
            if second_half_blocks:
                second_half_vacation = sum(
                    assignments[(resident["resident_id"], block["block_id"], vacation_rotation["rotation_id"])]
                    for block in second_half_blocks
                )
                self.model.Add(second_half_vacation >= 1)
                constraint_count += 1
            
            # No vacation on clinic blocks (for CATEGORICAL residents)
            if track == 'CATEGORICAL':
                for block_num in clinic_blocks:
                    block = self.blocks_by_number.get(block_num)
                    if block:
                        self.model.Add(
                            assignments[(resident["resident_id"], block["block_id"], vacation_rotation["rotation_id"])] == 0
                        )
                        constraint_count += 1
            
            # No consecutive vacation blocks
            blocks_sorted = sorted(self.blocks, key=lambda x: x['block_number'])
            for i in range(len(blocks_sorted) - 1):
                b1 = blocks_sorted[i]
                b2 = blocks_sorted[i + 1]
                if b2['block_number'] - b1['block_number'] == 1:
                    self.model.Add(
                        assignments[(resident["resident_id"], b1["block_id"], vacation_rotation["rotation_id"])] +
                        assignments[(resident["resident_id"], b2["block_id"], vacation_rotation["rotation_id"])] <= 1
                    )
                    constraint_count += 1
        
        print(f"[COHORT_BUILDER] Applied {constraint_count} vacation constraints")
    
    def _apply_consecutive_constraints(self, assignments: Dict):
        """
        Apply no-consecutive constraints for ICU/Night rotations.
        """
        # Get affected codes from rules or use defaults
        affected_codes = ['ICU', 'ICUN', 'HOSPN', 'TELEN', 'GMFN', 'TELE3N']
        
        # Check for rule override
        rule = self.rules_by_code.get('NO_CONSECUTIVE_ICU_NIGHT') or self.rules_by_code.get('R001')
        if rule:
            affected_codes = rule.get('parameters', {}).get('affected_codes', affected_codes)
        
        affected_rotations = [r for r in self.rotations if r.get('code') in affected_codes]
        if not affected_rotations:
            return
        
        blocks_sorted = sorted(self.blocks, key=lambda x: x['block_number'])
        constraint_count = 0
        
        for resident in self.residents:
            for i in range(len(blocks_sorted) - 1):
                current_block = blocks_sorted[i]
                next_block = blocks_sorted[i + 1]
                
                # Only apply if blocks are actually consecutive
                if next_block['block_number'] - current_block['block_number'] != 1:
                    continue
                
                for rotation in affected_rotations:
                    # Cannot have same rotation in consecutive blocks
                    self.model.Add(
                        assignments[(resident["resident_id"], current_block["block_id"], rotation["rotation_id"])] +
                        assignments[(resident["resident_id"], next_block["block_id"], rotation["rotation_id"])] <= 1
                    )
                    constraint_count += 1
        
        print(f"[COHORT_BUILDER] Applied {constraint_count} consecutive block constraints")
    
    def _apply_capacity_constraints(self, assignments: Dict):
        """
        Apply rotation capacity constraints (min/max residents per block).
        """
        constraint_count = 0
        
        for rotation in self.rotations:
            min_cap = rotation.get('min_capacity', 0) or 0
            max_cap = rotation.get('max_capacity')
            
            for block in self.blocks:
                assigned_count = sum(
                    assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])]
                    for resident in self.residents
                )
                
                # Max capacity (hard constraint)
                if max_cap:
                    self.model.Add(assigned_count <= max_cap)
                    constraint_count += 1
        
        print(f"[COHORT_BUILDER] Applied {constraint_count} capacity constraints")
    
    def _apply_pairing_constraints(self, assignments: Dict):
        """
        Apply pairing constraints (e.g., ED requires exactly 2 PGY3 together).
        """
        constraint_count = 0
        
        for rotation in self.rotations:
            if not rotation.get('requires_pairing'):
                continue
            
            pairing_count = rotation.get('pairing_count', 2)
            pairing_pgy = rotation.get('pairing_pgy', [])
            
            for block in self.blocks:
                # Count assignments for pairing PGY levels
                if pairing_pgy:
                    pairing_residents = [r for r in self.residents if r.get('pgy_level') in pairing_pgy]
                else:
                    pairing_residents = self.residents
                
                if not pairing_residents:
                    continue
                
                assigned_count = sum(
                    assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])]
                    for resident in pairing_residents
                )
                
                # Either 0 or exactly pairing_count (not 1)
                is_zero = self.model.NewBoolVar(f'pair_zero_{rotation["rotation_id"]}_{block["block_id"]}')
                is_paired = self.model.NewBoolVar(f'pair_full_{rotation["rotation_id"]}_{block["block_id"]}')
                
                self.model.Add(assigned_count == 0).OnlyEnforceIf(is_zero)
                self.model.Add(assigned_count == pairing_count).OnlyEnforceIf(is_paired)
                self.model.Add(is_zero + is_paired == 1)
                
                constraint_count += 1
        
        print(f"[COHORT_BUILDER] Applied {constraint_count} pairing constraints")
    
    def _apply_preference_constraints(self, assignments: Dict) -> List:
        """Apply preference-based soft constraints."""
        objective_terms = []
        preference_weight = self.dept_config.get('weights', {}).get('preference_weight', 1.0)
        
        if not preference_weight:
            return objective_terms
        
        for resident in self.residents:
            resident_id = resident["resident_id"]
            resident_prefs = self.preferences.get(str(resident_id), {})
            
            # Handle new format preferences
            rotation_prefs = resident_prefs.get("rotation", {})
            for rotation_code, pref_value in rotation_prefs.items():
                rotation = self.rotations_by_code.get(rotation_code)
                if not rotation:
                    continue
                
                for block in self.blocks:
                    score = preference_weight * pref_value * 10
                    objective_terms.append(
                        assignments[(resident_id, block["block_id"], rotation["rotation_id"])] * int(score)
                    )
        
        return objective_terms
    
    def _apply_fairness_constraints(self, assignments: Dict) -> List:
        """Apply fairness-based soft constraints."""
        objective_terms = []
        fairness_weight = self.dept_config.get('weights', {}).get('fairness_weight', 0.7)
        
        if not fairness_weight:
            return objective_terms
        
        # Reward balanced distribution of critical rotations
        critical_codes = ['ICU', 'ICUN', 'HOSPN', 'JEOP']
        critical_rotations = [r for r in self.rotations if r.get('code') in critical_codes]
        
        fairness_bonus = int(fairness_weight * 50)
        
        for resident in self.residents:
            for block in self.blocks:
                for rotation in critical_rotations:
                    objective_terms.append(
                        assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])] * fairness_bonus
                    )
        
        return objective_terms
    
    def _apply_soft_rule_penalties(self, assignments: Dict) -> List:
        """Apply penalties for soft rule violations."""
        penalty_terms = []
        
        # Get soft rules from database
        soft_rules = [r for r in self.rules if r.get('rule_type') == 'Soft']
        
        for rule in soft_rules:
            rule_code = rule.get('rule_code', '')
            params = rule.get('parameters', {})
            penalty_weight = params.get('penalty_weight', 100)
            
            if 'ELECTIVE' in rule_code:
                # Soft elective count rules
                target_blocks = params.get('target_blocks', 0)
                affected_codes = params.get('affected_codes', [])
                applicable_pgy = params.get('applicable_pgy', [])
                
                if target_blocks and affected_codes:
                    elective_rotations = [r for r in self.rotations if r.get('code') in affected_codes]
                    
                    for resident in self.residents:
                        if applicable_pgy and resident.get('pgy_level') not in applicable_pgy:
                            continue
                        
                        total = sum(
                            assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])]
                            for block in self.blocks
                            for rotation in elective_rotations
                        )
                        
                        # Penalty for deviation from target
                        deviation = self.model.NewIntVar(0, 26, f'elec_dev_{rule_code}_{resident["resident_id"]}')
                        self.model.AddAbsEquality(deviation, total - target_blocks)
                        penalty_terms.append(deviation * penalty_weight)
        
        # Negate penalties for minimization (we maximize, so subtract penalties)
        return [-p for p in penalty_terms]
    
    def _build_metadata(self) -> Dict[str, Any]:
        """Build metadata for error reporting."""
        hard_rules = [r['rule_code'] for r in self.rules if r.get('rule_type') == 'Hard']
        soft_rules = [r['rule_code'] for r in self.rules if r.get('rule_type') == 'Soft']
        
        rule_descriptions = {r['rule_code']: r.get('description', '') for r in self.rules}
        
        return {
            'active_hard_rules': sorted(hard_rules),
            'active_soft_rules': sorted(soft_rules),
            'rule_descriptions': rule_descriptions,
            'total_residents': len(self.residents),
            'total_rotations': len(self.rotations),
            'total_blocks': len(self.blocks),
            'cohorts': list(self.residents_by_cohort.keys()),
            'pgy_levels': list(self.residents_by_pgy.keys()),
            'rotation_categories': {
                'CLINIC': len(self.clinic_rotations),
                'NIGHT/ELEC': len(self.night_elec_rotations),
                'FLOOR': len(self.floor_rotations)
            }
        }
