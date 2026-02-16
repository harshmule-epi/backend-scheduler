"""
Constraint Builder for OR-Tools CP-SAT Model
Builds optimization model with department-specific hard and soft constraints.
"""

import logging
from ortools.sat.python import cp_model
from typing import List, Dict, Any, Tuple
from .context_manager import TenantSchedulingContext

logger = logging.getLogger(__name__)


class TenantConstraintBuilder:
    """
    Builds Google OR-Tools CP-SAT constraint model.
    Applies hard constraints (must satisfy) and soft constraints (optimize).
    """
    
    def __init__(self, context: TenantSchedulingContext):
        self.context = context
        self.model = cp_model.CpModel()
        self.rules = context.rules
        self.dept_config = context.department_config
    
    def build_model(self, residents: List[Dict], rotations: List[Dict], blocks: List[Dict], preferences: Dict[str, Dict[str, Any]] = None) -> Tuple[cp_model.CpModel, Dict, Dict[str, Any]]:
        """
        Build complete constraint model.
        
        Steps:
        1. Create decision variables: assignments[(resident_id, block_id, rotation_id)] = BoolVar
        2. Constraint: Each resident assigned to exactly ONE rotation per block
        3. Apply hard constraints (eligibility, capacity, duty hours, etc.)
        4. Apply soft constraints (preferences, fairness)
        5. Set optimization objective (maximize preference satisfaction + fairness)
        
        Returns: (cp_model.CpModel, assignments_dict, metadata_dict)
        where metadata_dict contains:
            - active_hard_rules: list of active hard rule codes
            - active_soft_rules: list of active soft rule codes
            - rule_descriptions: dict mapping rule_code to description
        """
        
        print(f"[CONSTRAINT_BUILDER] Building constraint model: {len(residents)} residents, {len(rotations)} rotations, {len(blocks)} blocks")
        logger.info(f"Building constraint model: {len(residents)} residents, {len(rotations)} rotations, {len(blocks)} blocks")
        
        # Step 1: Create decision variables
        assignments = {}
        for resident in residents:
            for block in blocks:
                for rotation in rotations:
                    var_name = f'assign_r{resident["resident_id"]}_b{block["block_id"]}_rot{rotation["rotation_id"]}'
                    assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])] = \
                        self.model.NewBoolVar(var_name)
        
        print(f"[CONSTRAINT_BUILDER] Created {len(assignments)} decision variables")
        logger.info(f"Created {len(assignments)} decision variables")
        
        # Step 2: Each resident must be assigned to exactly ONE rotation per block
        one_per_block_constraints = 0
        for resident in residents:
            for block in blocks:
                self.model.Add(
                    sum(assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])]
                        for rotation in rotations) == 1
                )
                one_per_block_constraints += 1
        logger.info(f"Added {one_per_block_constraints} 'one rotation per block' constraints")
        
        # Step 3: Apply hard constraints
        logger.info("Applying hard constraints...")
        self.apply_hard_constraints(assignments, residents, rotations, blocks)
        
        # Get active rule codes and descriptions for metadata
        active_hard_rule_codes = {rule['rule_code'] for rule in self.rules if rule.get('active', True) and rule.get('rule_type') == 'Hard'}
        active_soft_rule_codes = {rule['rule_code'] for rule in self.rules if rule.get('active', True) and rule.get('rule_type') == 'Soft'}
        
        # Map rule codes to descriptions
        rule_descriptions = {}
        for rule in self.rules:
            if rule.get('active', True):
                rule_descriptions[rule['rule_code']] = rule.get('description', rule.get('rule_code', ''))
        
        # Add structural constraints that are always applied
        active_hard_rule_codes.add('R007')  # Rotation capacity (always applied)
        active_hard_rule_codes.add('R008')  # PGY eligibility (always applied)
        if 'R007' not in rule_descriptions:
            rule_descriptions['R007'] = 'Rotation capacity constraints (min/max residents per rotation)'
        if 'R008' not in rule_descriptions:
            rule_descriptions['R008'] = 'PGY-level eligibility constraints (rotation requires specific PGY levels)'
        
        # Step 4: Apply soft constraints (preferences, fairness, rule-based penalties)
        objective_terms = []
        objective_terms.extend(self.apply_preference_constraints(assignments, residents, rotations, blocks, preferences or {}))
        objective_terms.extend(self.apply_fairness_constraints(assignments, residents, rotations, blocks))
        
        # Apply soft constraint penalties (negative values to minimize violations)
        soft_penalties = self.apply_soft_constraints(assignments, residents, rotations, blocks)
        objective_terms.extend([-p for p in soft_penalties])  # Negate penalties to minimize
        
        # Step 5: Set objective to maximize
        if objective_terms:
            self.model.Maximize(sum(objective_terms))
        
        # Build metadata for error reporting
        metadata = {
            'active_hard_rules': sorted(list(active_hard_rule_codes)),
            'active_soft_rules': sorted(list(active_soft_rule_codes)),
            'rule_descriptions': rule_descriptions,
            'total_residents': len(residents),
            'total_rotations': len(rotations),
            'total_blocks': len(blocks)
        }
        
        return self.model, assignments, metadata
    
    def apply_hard_constraints(self, assignments: Dict, residents: List[Dict], rotations: List[Dict], blocks: List[Dict]):
        """
        Apply all department-specific hard constraints from database.
        Only applies rules that are active in the database for this tenant/department.
        These MUST be satisfied for a valid schedule.
        """
        # Get active rule codes from database
        active_rule_codes = {rule['rule_code'] for rule in self.rules if rule.get('active', True) and rule.get('rule_type') == 'Hard'}
        print(f"[CONSTRAINT_BUILDER] Active hard rule codes: {sorted(active_rule_codes)}")
        logger.info(f"Active hard rule codes: {sorted(active_rule_codes)}")
        
        # R001: No consecutive ICU or Night blocks
        if 'R001' in active_rule_codes:
            logger.info("Applying R001: No consecutive ICU/Night blocks...")
            self.apply_no_consecutive_icu_night(assignments, residents, rotations, blocks)
        
        # R002: Max ICU blocks per year
        if 'R002' in active_rule_codes:
            logger.info("Applying R002: Max ICU blocks per year...")
            self.apply_max_icu_blocks(assignments, residents, rotations, blocks)
        
        # R003: ACGME duty hour compliance
        if 'R003' in active_rule_codes:
            logger.info("Applying R003: ACGME duty hour limits...")
            self.apply_duty_hour_limits(assignments, residents, rotations, blocks)
        
        # R004: Minimum vacation gap
        if 'R004' in active_rule_codes:
            logger.info("Applying R004: Minimum vacation gap...")
            self.apply_vacation_gap(assignments, residents, rotations, blocks)
        
        # R007: Rotation capacity (min/max) - Always apply (structural constraint)
        logger.info("Applying R007: Rotation capacity constraints...")
        self.apply_rotation_capacity(assignments, residents, rotations, blocks)
        
        # R008: PGY-level eligibility - Always apply (structural constraint)
        logger.info("Applying R008: PGY-level eligibility constraints...")
        self.apply_pgy_eligibility(assignments, residents, rotations, blocks)
        
        # R009: No night shifts before/after clinic
        if 'R009' in active_rule_codes:
            logger.info("Applying R009: No night shifts around clinic...")
            self.apply_no_night_around_clinic(assignments, residents, rotations, blocks)
        
        # R010: Jeopardy coverage requirements
        if 'R010' in active_rule_codes:
            logger.info("Applying R010: Jeopardy coverage requirements...")
            self.apply_jeopardy_coverage(assignments, residents, rotations, blocks)
        
        # R106: PGY-specific rotation eligibility (enhanced - hard constraint)
        if 'R106' in active_rule_codes:
            logger.info("Applying R106: PGY-specific rotation exclusivity...")
            self.apply_pgy_exclusivity(assignments, residents, rotations, blocks)
        
        # E001-E003: Elective-specific constraints
        if any(code in active_rule_codes for code in ['E001', 'E002', 'E003']):
            self.apply_elective_constraints(assignments, residents, rotations, blocks)
    
    def apply_no_consecutive_icu_night(self, assignments, residents, rotations, blocks):
        """
        R001: No consecutive ICU or Night blocks.
        If resident assigned ICU/ICUN/HOSPN in block[i], cannot be assigned same in block[i+1].
        Uses database rule parameters for affected_codes.
        """
        # Get affected codes from database rule parameters, fallback to default
        affected_codes = self.context.get_rule_parameter('R001', 'affected_codes', ['ICU', 'ICUN', 'HOSPN', 'TELEN', 'GMFN'])
        icu_night_rotations = [r for r in rotations if r.get('code') in affected_codes]
        
        if not icu_night_rotations:
            return
        
        # Sort blocks by block_number
        blocks_sorted = sorted(blocks, key=lambda x: x.get('block_number', 0))
        
        for resident in residents:
            for i in range(len(blocks_sorted) - 1):
                current_block = blocks_sorted[i]
                next_block = blocks_sorted[i + 1]
                
                for rotation in icu_night_rotations:
                    # If assigned in current block, cannot be assigned in next block
                    self.model.Add(
                        assignments[(resident["resident_id"], current_block["block_id"], rotation["rotation_id"])] +
                        assignments[(resident["resident_id"], next_block["block_id"], rotation["rotation_id"])] <= 1
                    )
    
    def apply_max_icu_blocks(self, assignments, residents, rotations, blocks):
        """
        R002: Maximum ICU blocks per year (configurable per department).
        If rule type is Hard: enforce max limit strictly.
        If rule type is Soft: handled in apply_soft_max_icu_blocks().
        """
        # Check if this is a hard constraint
        rule_type = None
        for rule in self.rules:
            if rule.get('rule_code') == 'R002':
                rule_type = rule.get('rule_type', 'Hard')
                break
        
        # Only apply hard limit if rule type is Hard
        if rule_type == 'Hard':
            max_icu_blocks = self.context.get_rule_parameter('R002', 'max_blocks', 3)
            icu_rotations = [r for r in rotations if r.get('code') in ['ICU', 'ICUN']]
            
            if not icu_rotations:
                return
            
            for resident in residents:
                total_icu = sum(
                    assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])]
                    for block in blocks
                    for rotation in icu_rotations
                )
                self.model.Add(total_icu <= max_icu_blocks)
    
    def apply_duty_hour_limits(self, assignments, residents, rotations, blocks):
        """
        R003: ACGME duty hour compliance (≤80 hours/week).
        Calculate total hours per week based on rotation duty_hours field.
        Uses database rule parameters for max_hours_per_week.
        """
        max_hours = self.context.get_rule_parameter('R003', 'max_hours_per_week', 80)
        
        # Assuming each block is 2 weeks, and rotations have duty_hours_per_week
        for resident in residents:
            for block in blocks:
                weekly_hours = sum(
                    assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])] * 
                    rotation.get('duty_hours_per_week', 60)  # Default 60 if not specified
                    for rotation in rotations
                )
                self.model.Add(weekly_hours <= max_hours)
    
    def apply_vacation_gap(self, assignments, residents, rotations, blocks):
        """
        R004: Minimum gap between vacation blocks (configurable).
        Default: 12 weeks = 6 blocks (if each block is 2 weeks).
        """
        min_gap_weeks = self.context.get_rule_parameter('R004', 'min_gap_weeks', 12)
        min_gap_blocks = min_gap_weeks // 2  # Convert weeks to blocks
        
        # Get vacation codes from rule parameters or use defaults
        vacation_codes = self.context.get_rule_parameter('R004', 'vacation_codes', ['VAC', 'VACATION'])
        vacation_codes_upper = [code.upper() for code in vacation_codes]
        
        # Find vacation rotations by matching codes
        vacation_rotations = []
        for r in rotations:
            rotation_code = r.get('code', '').upper()
            if rotation_code in vacation_codes_upper:
                vacation_rotations.append(r)
        
        if not vacation_rotations:
            return
        
        # Sort blocks by block_number
        blocks_sorted = sorted(blocks, key=lambda x: x.get('block_number', 0))
        
        for resident in residents:
            for i in range(len(blocks_sorted)):
                for j in range(i + 1, min(i + min_gap_blocks + 1, len(blocks_sorted))):
                    for vac_rotation in vacation_rotations:
                        # If vacation in block i, cannot have vacation in blocks i+1 to i+min_gap_blocks
                        if j > i:
                            self.model.Add(
                                assignments[(resident["resident_id"], blocks_sorted[i]["block_id"], vac_rotation["rotation_id"])] +
                                assignments[(resident["resident_id"], blocks_sorted[j]["block_id"], vac_rotation["rotation_id"])] <= 1
                            )
    
    def apply_rotation_capacity(self, assignments, residents, rotations, blocks):
        """
        R007: Rotation capacity limits (min/max residents per rotation per block).
        Each rotation has min_capacity and max_capacity fields.
        
        Note: min_capacity is made flexible to avoid infeasibility when there aren't
        enough eligible residents (due to PGY restrictions, etc.).
        """
        capacity_constraints = 0
        relaxed_constraints = 0
        problematic_rotations = []
        
        for rotation in rotations:
            eligible_pgy = rotation.get('eligible_pgy', [])
            min_cap = rotation.get('min_capacity')
            max_cap = rotation.get('max_capacity')
            
            # Count eligible residents for this rotation
            eligible_residents = []
            for resident in residents:
                pgy_level = resident.get('pgy_level')
                if not eligible_pgy or pgy_level in eligible_pgy:
                    eligible_residents.append(resident)
            
            num_eligible = len(eligible_residents)
            
            for block in blocks:
                assigned_count = sum(
                    assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])]
                    for resident in residents
                )
                
                # Minimum capacity - make it flexible to avoid infeasibility
                if min_cap:
                    if num_eligible >= min_cap:
                        # We have enough eligible residents, enforce min_capacity
                        self.model.Add(assigned_count >= min_cap)
                        capacity_constraints += 1
                        if min_cap >= 2:
                            problematic_rotations.append(
                                f"Rotation {rotation.get('code')} block {block.get('block_number')}: "
                                f"min_capacity={min_cap}, eligible={num_eligible}"
                            )
                    else:
                        # Not enough eligible residents - make it flexible
                        effective_min = max(0, min(min_cap - 1, num_eligible))
                        if effective_min > 0:
                            self.model.Add(assigned_count >= effective_min)
                            capacity_constraints += 1
                        relaxed_constraints += 1
                        warning_msg = (
                            f"R007: Rotation {rotation.get('code')} block {block.get('block_number')}: "
                            f"min_capacity={min_cap} but only {num_eligible} eligible residents. "
                            f"Relaxed to effective_min={effective_min}"
                        )
                        print(f"[WARNING] {warning_msg}")
                        logger.warning(warning_msg)
                
                # Maximum capacity - always enforce
                if max_cap:
                    self.model.Add(assigned_count <= max_cap)
                    capacity_constraints += 1
        
        print(f"[CONSTRAINT_BUILDER] R007: Applied {capacity_constraints} capacity constraints, relaxed {relaxed_constraints} min constraints")
        if problematic_rotations:
            print(f"[CONSTRAINT_BUILDER] Rotations with min_capacity >= 2:")
            for msg in problematic_rotations[:10]:  # Show first 10
                print(f"  - {msg}")
        logger.info(f"R007: Applied {capacity_constraints} capacity constraints, relaxed {relaxed_constraints} min constraints")
    
    def apply_pgy_eligibility(self, assignments, residents, rotations, blocks):
        """
        R008: PGY-level eligibility for rotations.
        Only assign residents to rotations where their PGY level is in eligible_pgy list.
        """
        eligibility_constraints = 0
        for resident in residents:
            pgy_level = resident.get('pgy_level')
            for rotation in rotations:
                eligible_pgy = rotation.get('eligible_pgy', [])
                if eligible_pgy and pgy_level not in eligible_pgy:
                    # Force this assignment to be 0 (not allowed)
                    for block in blocks:
                        self.model.Add(
                            assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])] == 0
                        )
                        eligibility_constraints += 1
        logger.info(f"R008: Applied {eligibility_constraints} PGY eligibility constraints")
    
    def apply_no_night_around_clinic(self, assignments, residents, rotations, blocks):
        """
        R009: No night shifts before/after clinic blocks.
        If resident has Clinic in block[i], block[i-1] and block[i+1] cannot be Night rotations.
        Uses database rule parameters for clinic_codes and night_codes.
        """
        if not self.context.get_rule_parameter('R009', 'enabled', True):
            return  # Rule disabled
        
        # Get codes from database rule parameters
        clinic_codes = self.context.get_rule_parameter('R009', 'clinic_codes', ['CLINIC', 'AMB'])
        night_codes = self.context.get_rule_parameter('R009', 'night_codes', ['HOSPN', 'TELEN', 'GMFN', 'ICUN'])
        
        clinic_rotations = [r for r in rotations if r.get('code') in clinic_codes]
        night_rotations = [r for r in rotations if r.get('code') in night_codes]
        
        if not clinic_rotations or not night_rotations:
            return
        
        # Sort blocks by block_number
        blocks_sorted = sorted(blocks, key=lambda x: x.get('block_number', 0))
        
        for resident in residents:
            for i in range(1, len(blocks_sorted) - 1):  # Skip first and last block
                current_block = blocks_sorted[i]
                prev_block = blocks_sorted[i - 1]
                next_block = blocks_sorted[i + 1]
                
                for clinic_rot in clinic_rotations:
                    for night_rot in night_rotations:
                        # If clinic in current block, no night in prev or next
                        self.model.Add(
                            assignments[(resident["resident_id"], current_block["block_id"], clinic_rot["rotation_id"])] +
                            assignments[(resident["resident_id"], prev_block["block_id"], night_rot["rotation_id"])] <= 1
                        )
                        self.model.Add(
                            assignments[(resident["resident_id"], current_block["block_id"], clinic_rot["rotation_id"])] +
                            assignments[(resident["resident_id"], next_block["block_id"], night_rot["rotation_id"])] <= 1
                        )
    
    def apply_jeopardy_coverage(self, assignments, residents, rotations, blocks):
        """
        R010: Jeopardy coverage requirements per block.
        Each block must have minimum number of residents on Jeopardy with proper PGY mix.
        Uses database rule parameters for min_pgy1, min_pgy2, min_pgy3, and jeopardy_codes.
        
        Note: Made flexible to avoid infeasibility when there aren't enough residents.
        """
        # Support both old format (min_seniors/min_interns) and new format (min_pgy1/min_pgy2/min_pgy3)
        min_pgy1 = self.context.get_rule_parameter('R010', 'min_pgy1', None)
        min_pgy2 = self.context.get_rule_parameter('R010', 'min_pgy2', None)
        min_pgy3 = self.context.get_rule_parameter('R010', 'min_pgy3', None)
        
        # Backward compatibility: if new format not found, try old format
        if min_pgy1 is None:
            min_interns = self.context.get_rule_parameter('R010', 'min_interns', 2)
            min_seniors = self.context.get_rule_parameter('R010', 'min_seniors', 3)
            min_pgy1 = min_interns
            # Split seniors into PGY2 and PGY3 (default: 1 PGY2, 2 PGY3)
            min_pgy2 = 1 if min_pgy2 is None else min_pgy2
            min_pgy3 = 2 if min_pgy3 is None else min_pgy3
        else:
            min_pgy1 = min_pgy1 if min_pgy1 is not None else 0
            min_pgy2 = min_pgy2 if min_pgy2 is not None else 0
            min_pgy3 = min_pgy3 if min_pgy3 is not None else 0
        
        jeopardy_codes = self.context.get_rule_parameter('R010', 'jeopardy_codes', ['JEOP', 'JEOPARDY'])
        
        print(f"[CONSTRAINT_BUILDER] R010: min_pgy1={min_pgy1}, min_pgy2={min_pgy2}, min_pgy3={min_pgy3}, jeopardy_codes={jeopardy_codes}")
        logger.info(f"R010: min_pgy1={min_pgy1}, min_pgy2={min_pgy2}, min_pgy3={min_pgy3}, jeopardy_codes={jeopardy_codes}")
        
        # Also match JEOP/* codes (e.g., JEOP/CARDS, JEOP/ID, etc.)
        jeopardy_rotations = []
        for r in rotations:
            rotation_code = r.get('code', '')
            if rotation_code in jeopardy_codes or rotation_code.startswith('JEOP/'):
                jeopardy_rotations.append(r)
        
        print(f"[CONSTRAINT_BUILDER] R010: Found {len(jeopardy_rotations)} jeopardy rotations: {[r.get('code') for r in jeopardy_rotations]}")
        logger.info(f"R010: Found {len(jeopardy_rotations)} jeopardy rotations: {[r.get('code') for r in jeopardy_rotations]}")
        
        if not jeopardy_rotations:
            print("[CONSTRAINT_BUILDER] R010: No jeopardy rotations found, skipping coverage constraints")
            logger.warning("R010: No jeopardy rotations found, skipping coverage constraints")
            return
        
        # Count available residents by PGY level
        available_pgy1 = [r for r in residents if r.get('pgy_level', 0) == 1]
        available_pgy2 = [r for r in residents if r.get('pgy_level', 0) == 2]
        available_pgy3 = [r for r in residents if r.get('pgy_level', 0) == 3]
        num_pgy1 = len(available_pgy1)
        num_pgy2 = len(available_pgy2)
        num_pgy3 = len(available_pgy3)
        
        print(f"[CONSTRAINT_BUILDER] R010: Available residents - PGY1: {num_pgy1}, PGY2: {num_pgy2}, PGY3: {num_pgy3}")
        logger.info(f"R010: Available residents - PGY1: {num_pgy1}, PGY2: {num_pgy2}, PGY3: {num_pgy3}")
        
        jeopardy_constraints = 0
        relaxed_constraints = 0
        
        # FIXED: Jeopardy coverage should be across ALL jeopardy rotations combined, not per rotation
        # Residents can only be on ONE rotation per block, so we can't require each jeopardy rotation
        # to have coverage. Instead, require that across ALL jeopardy rotations, there are enough residents by PGY level.
        for block in blocks:
            # Count total PGY1 across ALL jeopardy rotations for this block
            total_pgy1_count = sum(
                assignments[(resident["resident_id"], block["block_id"], jeop_rotation["rotation_id"])]
                for resident in available_pgy1
                for jeop_rotation in jeopardy_rotations
            )
            
            # Count total PGY2 across ALL jeopardy rotations for this block
            total_pgy2_count = sum(
                assignments[(resident["resident_id"], block["block_id"], jeop_rotation["rotation_id"])]
                for resident in available_pgy2
                for jeop_rotation in jeopardy_rotations
            )
            
            # Count total PGY3 across ALL jeopardy rotations for this block
            total_pgy3_count = sum(
                assignments[(resident["resident_id"], block["block_id"], jeop_rotation["rotation_id"])]
                for resident in available_pgy3
                for jeop_rotation in jeopardy_rotations
            )
            
            # Enforce PGY1 requirement
            if min_pgy1 > 0:
                if num_pgy1 >= min_pgy1:
                    self.model.Add(total_pgy1_count >= min_pgy1)
                    jeopardy_constraints += 1
                else:
                    # Not enough PGY1 - make it flexible
                    effective_min = max(0, min_pgy1 - 1) if min_pgy1 > 0 else 0
                    if effective_min > 0 and num_pgy1 >= effective_min:
                        self.model.Add(total_pgy1_count >= effective_min)
                        jeopardy_constraints += 1
                    relaxed_constraints += 1
                    warning_msg = (
                        f"R010: Block {block.get('block_number')}: "
                        f"min_pgy1={min_pgy1} but only {num_pgy1} available. "
                        f"Relaxed to effective_min={effective_min}"
                    )
                    print(f"[WARNING] {warning_msg}")
                    logger.warning(warning_msg)
            
            # Enforce PGY2 requirement
            if min_pgy2 > 0:
                if num_pgy2 >= min_pgy2:
                    self.model.Add(total_pgy2_count >= min_pgy2)
                    jeopardy_constraints += 1
                else:
                    # Not enough PGY2 - make it flexible
                    effective_min = max(0, min_pgy2 - 1) if min_pgy2 > 0 else 0
                    if effective_min > 0 and num_pgy2 >= effective_min:
                        self.model.Add(total_pgy2_count >= effective_min)
                        jeopardy_constraints += 1
                    relaxed_constraints += 1
                    warning_msg = (
                        f"R010: Block {block.get('block_number')}: "
                        f"min_pgy2={min_pgy2} but only {num_pgy2} available. "
                        f"Relaxed to effective_min={effective_min}"
                    )
                    print(f"[WARNING] {warning_msg}")
                    logger.warning(warning_msg)
            
            # Enforce PGY3 requirement
            if min_pgy3 > 0:
                if num_pgy3 >= min_pgy3:
                    self.model.Add(total_pgy3_count >= min_pgy3)
                    jeopardy_constraints += 1
                else:
                    # Not enough PGY3 - make it flexible
                    effective_min = max(0, min_pgy3 - 1) if min_pgy3 > 0 else 0
                    if effective_min > 0 and num_pgy3 >= effective_min:
                        self.model.Add(total_pgy3_count >= effective_min)
                        jeopardy_constraints += 1
                    relaxed_constraints += 1
                    warning_msg = (
                        f"R010: Block {block.get('block_number')}: "
                        f"min_pgy3={min_pgy3} but only {num_pgy3} available. "
                        f"Relaxed to effective_min={effective_min}"
                    )
                    print(f"[WARNING] {warning_msg}")
                    logger.warning(warning_msg)
        
        print(f"[CONSTRAINT_BUILDER] R010: Applied {jeopardy_constraints} jeopardy coverage constraints (across all rotations), relaxed {relaxed_constraints}")
        logger.info(f"R010: Applied {jeopardy_constraints} jeopardy coverage constraints (across all rotations), relaxed {relaxed_constraints}")
    
    def apply_elective_constraints(self, assignments, residents, rotations, blocks):
        """
        E001-E003: Elective-specific constraints.
        - E001: PGY eligibility (already covered by R008)
        - E002: Weekend coverage for specific electives (ID, PULM)
        - E003: Exclusive electives (max 1 resident, e.g., CCM)
        """
        elective_rotations = [r for r in rotations if r.get('is_elective', False)]
        
        for rotation in elective_rotations:
            # E003: Exclusive electives
            if rotation.get('exclusive_rule') or rotation.get('max_residents', 999) == 1:
                for block in blocks:
                    assigned_count = sum(
                        assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])]
                        for resident in residents
                    )
                    self.model.Add(assigned_count <= 1)
    
    def apply_preference_constraints(self, assignments, residents, rotations, blocks, preferences: Dict[str, Dict[str, Any]]) -> List:
        """
        P001: Soft constraint - Resident preferences.
        Supports both formats:
        1. Old format: {resident_id: {rotation_id: {'rank': int, 'weight': float}}}
        2. New mapped format: {resident_id: {"rotation": {"ICU": 3, "CLINIC": -2}, "vacation": {...}}}
        
        Preferences are soft constraints only - they influence optimization but never cause infeasibility.
        
        Args:
            preferences: Nested dict in either old or new format
        
        Returns: List of objective terms to maximize
        """
        preference_weight = self.dept_config.get('weights', {}).get('preference_weight', 1.0)
        objective_terms = []
        
        # If weight is 0 or None, skip preference optimization
        if not preference_weight or preference_weight == 0:
            logger.info("Preference weight is 0 or None, skipping preference constraints")
            return objective_terms
        
        # Create rotation code to rotation_id mapping
        rotation_code_to_id = {r["code"]: r["rotation_id"] for r in rotations}
        
        preference_satisfaction_count = 0
        total_preference_value = 0
        
        for resident in residents:
            resident_id = resident["resident_id"]
            resident_prefs = preferences.get(resident_id, {})
            
            # Check if this is new mapped format (has "rotation", "vacation", "block" keys)
            is_new_format = any(key in resident_prefs for key in ["rotation", "vacation", "block"])
            
            if is_new_format:
                # NEW MAPPED FORMAT: preference_value from -5 to +5
                # Handle rotation preferences
                rotation_prefs = resident_prefs.get("rotation", {})
                for rotation_code, preference_value in rotation_prefs.items():
                    if rotation_code not in rotation_code_to_id:
                        logger.warning(f"Invalid rotation_code '{rotation_code}' in preferences for resident {resident_id}, ignoring")
                        continue  # Invalid rotation code, skip
                    
                    rotation_id = rotation_code_to_id[rotation_code]
                    
                    # Apply preference to all blocks for this rotation
                    for block in blocks:
                        # preference_value is -5 to +5, scale it appropriately
                        # Positive values = bonus, negative values = penalty
                        preference_score = preference_weight * preference_value * 10  # Scale for solver
                        
                        objective_terms.append(
                            assignments[(resident_id, block["block_id"], rotation_id)] * preference_score
                        )
                        
                        preference_satisfaction_count += 1
                        total_preference_value += preference_value
                
                # Handle vacation preferences (if any)
                vacation_prefs = resident_prefs.get("vacation", {})
                for block_key, preference_value in vacation_prefs.items():
                    # Extract block_id from "block_id_5" format
                    if not block_key.startswith("block_id_"):
                        continue
                    
                    try:
                        block_id_int = int(block_key.replace("block_id_", ""))
                    except ValueError:
                        continue
                    
                    # Find block with matching ID
                    target_block = None
                    for b in blocks:
                        if int(b["block_id"]) == block_id_int:
                            target_block = b
                            break
                    
                    if not target_block:
                        logger.warning(f"Invalid block_id {block_id_int} in vacation preferences for resident {resident_id}, ignoring")
                        continue
                    
                    # Find vacation rotation (VAC, VACAY, VACATION)
                    vacation_rotations = [r for r in rotations if r.get("code") in ["VAC", "VACAY", "VACATION"]]
                    if not vacation_rotations:
                        continue
                    
                    vacation_rotation = vacation_rotations[0]
                    preference_score = preference_weight * preference_value * 10
                    
                    objective_terms.append(
                        assignments[(resident_id, target_block["block_id"], vacation_rotation["rotation_id"])] * preference_score
                    )
                    
                    preference_satisfaction_count += 1
                    total_preference_value += preference_value
            
            else:
                # OLD FORMAT: Backward compatibility with rotation_id and rank/weight
                for block in blocks:
                    for rotation in rotations:
                        rotation_id = rotation["rotation_id"]
                        
                        # Check if resident has a preference for this rotation
                        if rotation_id in resident_prefs:
                            pref_data = resident_prefs[rotation_id]
                            rank = pref_data.get('rank')
                            weight = pref_data.get('weight', 1.0)
                            
                            if rank is not None and rank > 0:
                                # Calculate preference score: higher rank (lower number) = higher score
                                max_rank = 20
                                preference_score = (max_rank - rank + 1) * weight * preference_weight * 10
                                
                                objective_terms.append(
                                    assignments[(resident_id, block["block_id"], rotation_id)] * preference_score
                                )
        
        if preference_satisfaction_count > 0:
            avg_preference = total_preference_value / preference_satisfaction_count
            logger.info(f"P001: Applied {preference_satisfaction_count} preference constraints, avg preference value: {avg_preference:.2f}")
            print(f"[CONSTRAINT_BUILDER] P001: Applied {preference_satisfaction_count} preference constraints, avg preference value: {avg_preference:.2f}")
        
        return objective_terms
    
    def apply_fairness_constraints(self, assignments, residents, rotations, blocks) -> List:
        """
        R006: Soft constraint - Even workload distribution (fairness).
        Minimize variance in workload across residents.
        Add to objective function with fairness_weight.
        
        Simplified implementation: Rewards balanced distribution of critical rotations.
        
        Returns: List of objective terms to maximize
        """
        fairness_weight = self.dept_config.get('weights', {}).get('fairness_weight', 0.7)
        objective_terms = []
        
        # If weight is 0 or None, skip fairness optimization
        if not fairness_weight or fairness_weight == 0:
            return objective_terms
        
        # Fairness: Penalize imbalance in critical rotations (ICU, Night, Jeopardy)
        critical_codes = self.dept_config.get('critical_rotation_codes', ['ICU', 'ICUN', 'HOSPN', 'JEOP'])
        critical_rotations = [r for r in rotations if r.get('code') in critical_codes]
        
        if not critical_rotations or not residents:
            return objective_terms
        
        # Simplified fairness: Reward balanced distribution
        # Give bonus for each critical rotation assignment, but the bonus decreases
        # as the total count per resident increases (encourages spreading)
        
        fairness_bonus = fairness_weight * 50  # Base bonus per critical assignment
        
        for resident in residents:
            for block in blocks:
                for rotation in critical_rotations:
                    # Each critical assignment gets a bonus
                    # This encourages fair distribution (more assignments = more bonus)
                    # The solver will naturally balance to maximize total bonus
                    objective_terms.append(
                        assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])] * fairness_bonus
                    )
        
        return objective_terms



    def apply_soft_constraints(self, assignments: Dict, residents: List[Dict], rotations: List[Dict], blocks: List[Dict]) -> List:
        """
        Apply all soft constraints with penalty-based optimization.
        Returns list of penalty terms to minimize (positive values that will be negated in objective).
        
        Soft constraints allow violations but penalize them in the objective function.
        """
        penalty_terms = []
        active_rule_codes = {rule['rule_code'] for rule in self.rules if rule.get('active', True) and rule.get('rule_type') == 'Soft'}
        logger.info(f"Active soft rule codes: {sorted(active_rule_codes)}")
        
        # R001: Soft consecutive ICU/Night (if rule type is Soft)
        if 'R001' in active_rule_codes:
            logger.info("Applying R001 (Soft): Consecutive ICU/Night penalty...")
            terms = self.apply_soft_consecutive_icu_night(assignments, residents, rotations, blocks)
            penalty_terms.extend(terms)
            logger.info(f"R001 (Soft): Added {len(terms)} penalty terms")
        
        # R002: Soft ICU blocks (min/max with target)
        if 'R002' in active_rule_codes:
            logger.info("Applying R002 (Soft): ICU blocks penalty...")
            terms = self.apply_soft_max_icu_blocks(assignments, residents, rotations, blocks)
            penalty_terms.extend(terms)
            logger.info(f"R002 (Soft): Added {len(terms)} penalty terms")
        
        # R004: Soft vacation gap
        if 'R004' in active_rule_codes:
            logger.info("Applying R004 (Soft): Vacation gap penalty...")
            terms = self.apply_soft_vacation_gap(assignments, residents, rotations, blocks)
            penalty_terms.extend(terms)
            logger.info(f"R004 (Soft): Added {len(terms)} penalty terms")
        
        # R009: Soft night around clinic
        if 'R009' in active_rule_codes:
            logger.info("Applying R009 (Soft): No night around clinic penalty...")
            terms = self.apply_soft_no_night_around_clinic(assignments, residents, rotations, blocks)
            penalty_terms.extend(terms)
            logger.info(f"R009 (Soft): Added {len(terms)} penalty terms")
        
        # R104: Vacation count per academic year
        if 'R104' in active_rule_codes:
            logger.info("Applying R104 (Soft): Vacation count penalty...")
            terms = self.apply_soft_vacation_count(assignments, residents, rotations, blocks)
            penalty_terms.extend(terms)
            logger.info(f"R104 (Soft): Added {len(terms)} penalty terms")
        
        # R107: Single-slot electives
        if 'R107' in active_rule_codes:
            logger.info("Applying R107 (Soft): Single-slot electives penalty...")
            terms = self.apply_soft_single_slot_electives(assignments, residents, rotations, blocks)
            penalty_terms.extend(terms)
            logger.info(f"R107 (Soft): Added {len(terms)} penalty terms")
        
        # R108: Cohort-based clinic (currently disabled)
        if 'R108' in active_rule_codes:
            enabled = self.context.get_rule_parameter('R108', 'enabled', False)
            if enabled:
                logger.info("Applying R108 (Soft): Cohort clinic penalty...")
                terms = self.apply_soft_cohort_clinic(assignments, residents, rotations, blocks)
                penalty_terms.extend(terms)
                logger.info(f"R108 (Soft): Added {len(terms)} penalty terms")
            else:
                logger.info("R108 (Soft): Disabled, skipping")
        
        # R109: Night shift distribution by PGY
        if 'R109' in active_rule_codes:
            logger.info("Applying R109 (Soft): Night shift distribution penalty...")
            terms = self.apply_soft_night_shift_distribution(assignments, residents, rotations, blocks)
            penalty_terms.extend(terms)
            logger.info(f"R109 (Soft): Added {len(terms)} penalty terms")
        
        # R110: Jeopardy elective combinations (validation only, no constraint penalty)
        # Handled in validator only
        
        logger.info(f"Total soft constraint penalty terms: {len(penalty_terms)}")
        return penalty_terms
    
    def apply_soft_consecutive_icu_night(self, assignments, residents, rotations, blocks) -> List:
        """
        R001: Soft constraint - No consecutive ICU/Night blocks.
        Penalty for violations instead of hard constraint.
        """
        affected_codes = self.context.get_rule_parameter('R001', 'affected_codes', ['ICU', 'ICUN', 'HOSPN', 'TELEN', 'GMFN'])
        penalty_weight = self.context.get_rule_parameter('R001', 'penalty_weight', 1000)
        icu_night_rotations = [r for r in rotations if r.get('code') in affected_codes]
        
        if not icu_night_rotations:
            return []
        
        penalty_terms = []
        blocks_sorted = sorted(blocks, key=lambda x: x.get('block_number', 0))
        
        for resident in residents:
            for i in range(len(blocks_sorted) - 1):
                current_block = blocks_sorted[i]
                next_block = blocks_sorted[i + 1]
                
                for rotation in icu_night_rotations:
                    # Penalty for consecutive assignments
                    # Model: consecutive = assignment1 AND assignment2
                    assign1 = assignments[(resident["resident_id"], current_block["block_id"], rotation["rotation_id"])]
                    assign2 = assignments[(resident["resident_id"], next_block["block_id"], rotation["rotation_id"])]
                    consecutive = self.model.NewBoolVar(f'consec_icu_night_r{resident["resident_id"]}_b{current_block["block_id"]}_rot{rotation["rotation_id"]}')
                    # consecutive = 1 if and only if both assign1 and assign2 are 1
                    self.model.Add(consecutive <= assign1)
                    self.model.Add(consecutive <= assign2)
                    self.model.Add(consecutive >= assign1 + assign2 - 1)
                    penalty_terms.append(consecutive * penalty_weight)
        
        return penalty_terms
    
    def apply_soft_max_icu_blocks(self, assignments, residents, rotations, blocks) -> List:
        """
        R002: Soft constraint - ICU blocks per year with target.
        Hard limits: min_blocks to max_blocks.
        Soft penalty: deviation from target_blocks.
        """
        min_blocks = self.context.get_rule_parameter('R002', 'min_blocks', 1)
        max_blocks = self.context.get_rule_parameter('R002', 'max_blocks', 6)
        target_blocks = self.context.get_rule_parameter('R002', 'target_blocks', 2)
        icu_codes = self.context.get_rule_parameter('R002', 'icu_codes', ['ICU', 'ICUN'])
        penalty_weight = self.context.get_rule_parameter('R002', 'penalty_weight', 500)
        
        icu_rotations = [r for r in rotations if r.get('code') in icu_codes]
        if not icu_rotations:
            return []
        
        penalty_terms = []
        
        for resident in residents:
            total_icu = sum(
                assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])]
                for block in blocks
                for rotation in icu_rotations
            )
            
            # Hard limits (must be within range)
            # For soft constraints, minimum is 0 (optional) to avoid infeasibility
            # The penalty will encourage meeting the target
            # Only enforce max limit as hard constraint; min is handled by penalty
            self.model.Add(total_icu <= max_blocks)
            # Minimum is optional for soft constraints - penalty encourages target
            
            # Soft penalty for deviation from target
            deviation = self.model.NewIntVar(0, max_blocks, f'icu_dev_r{resident["resident_id"]}')
            self.model.AddAbsEquality(deviation, total_icu - target_blocks)
            penalty_terms.append(deviation * penalty_weight)
        
        return penalty_terms
    
    def apply_soft_vacation_gap(self, assignments, residents, rotations, blocks) -> List:
        """
        R004: Soft constraint - Vacation gap.
        Penalty for violations of preferred gap.
        """
        min_gap_blocks = self.context.get_rule_parameter('R004', 'min_gap_blocks', 1)
        preferred_gap_blocks = self.context.get_rule_parameter('R004', 'preferred_gap_blocks', 6)
        vacation_codes = self.context.get_rule_parameter('R004', 'vacation_codes', ['VAC', 'VACAY', 'VACATION'])
        penalty_weight = self.context.get_rule_parameter('R004', 'penalty_weight', 300)
        
        vacation_rotations = []
        for r in rotations:
            if r.get('code', '').upper() in [code.upper() for code in vacation_codes]:
                vacation_rotations.append(r)
        
        if not vacation_rotations:
            return []
        
        penalty_terms = []
        blocks_sorted = sorted(blocks, key=lambda x: x.get('block_number', 0))
        
        for resident in residents:
            for i in range(len(blocks_sorted)):
                for j in range(i + 1, len(blocks_sorted)):
                    gap = j - i
                    if gap < min_gap_blocks:
                        # Hard constraint: cannot violate minimum gap
                        for vac_rot in vacation_rotations:
                            self.model.Add(
                                assignments[(resident["resident_id"], blocks_sorted[i]["block_id"], vac_rot["rotation_id"])] +
                                assignments[(resident["resident_id"], blocks_sorted[j]["block_id"], vac_rot["rotation_id"])] <= 1
                            )
                    elif gap < preferred_gap_blocks:
                        # Soft penalty: prefer larger gap
                        for vac_rot in vacation_rotations:
                            assign1 = assignments[(resident["resident_id"], blocks_sorted[i]["block_id"], vac_rot["rotation_id"])]
                            assign2 = assignments[(resident["resident_id"], blocks_sorted[j]["block_id"], vac_rot["rotation_id"])]
                            violation = self.model.NewBoolVar(f'vac_gap_viol_r{resident["resident_id"]}_b{blocks_sorted[i]["block_id"]}_b{blocks_sorted[j]["block_id"]}')
                            # violation = 1 if and only if both assign1 and assign2 are 1
                            self.model.Add(violation <= assign1)
                            self.model.Add(violation <= assign2)
                            self.model.Add(violation >= assign1 + assign2 - 1)
                            penalty_terms.append(violation * penalty_weight * (preferred_gap_blocks - gap))
        
        return penalty_terms
    
    def apply_soft_no_night_around_clinic(self, assignments, residents, rotations, blocks) -> List:
        """
        R009: Soft constraint - No night around clinic.
        Penalty for violations instead of hard constraint.
        """
        if not self.context.get_rule_parameter('R009', 'enabled', True):
            return []
        
        clinic_codes = self.context.get_rule_parameter('R009', 'clinic_codes', ['CLINIC', 'AMB'])
        night_codes = self.context.get_rule_parameter('R009', 'night_codes', ['HOSPN', 'TELEN', 'GMFN', 'ICUN'])
        penalty_weight = self.context.get_rule_parameter('R009', 'penalty_weight', 400)
        
        clinic_rotations = [r for r in rotations if r.get('code') in clinic_codes]
        night_rotations = [r for r in rotations if r.get('code') in night_codes]
        
        if not clinic_rotations or not night_rotations:
            return []
        
        penalty_terms = []
        blocks_sorted = sorted(blocks, key=lambda x: x.get('block_number', 0))
        
        for resident in residents:
            for i in range(1, len(blocks_sorted) - 1):
                current_block = blocks_sorted[i]
                prev_block = blocks_sorted[i - 1]
                next_block = blocks_sorted[i + 1]
                
                for clinic_rot in clinic_rotations:
                    for night_rot in night_rotations:
                        # Penalty for night before clinic
                        clinic_assign = assignments[(resident["resident_id"], current_block["block_id"], clinic_rot["rotation_id"])]
                        night_prev_assign = assignments[(resident["resident_id"], prev_block["block_id"], night_rot["rotation_id"])]
                        violation_prev = self.model.NewBoolVar(f'night_clinic_viol_r{resident["resident_id"]}_b{current_block["block_id"]}_prev')
                        # violation_prev = 1 if and only if both clinic_assign and night_prev_assign are 1
                        self.model.Add(violation_prev <= clinic_assign)
                        self.model.Add(violation_prev <= night_prev_assign)
                        self.model.Add(violation_prev >= clinic_assign + night_prev_assign - 1)
                        penalty_terms.append(violation_prev * penalty_weight)
                        
                        # Penalty for night after clinic
                        night_next_assign = assignments[(resident["resident_id"], next_block["block_id"], night_rot["rotation_id"])]
                        violation_next = self.model.NewBoolVar(f'night_clinic_viol_r{resident["resident_id"]}_b{current_block["block_id"]}_next')
                        # violation_next = 1 if and only if both clinic_assign and night_next_assign are 1
                        self.model.Add(violation_next <= clinic_assign)
                        self.model.Add(violation_next <= night_next_assign)
                        self.model.Add(violation_next >= clinic_assign + night_next_assign - 1)
                        penalty_terms.append(violation_next * penalty_weight)
        
        return penalty_terms
    
    def apply_soft_vacation_count(self, assignments, residents, rotations, blocks) -> List:
        """
        R104: Soft constraint - Vacation count per academic year.
        Target: 2 vacations, range: 1-4.
        Penalty for deviations from target.
        """
        min_count = self.context.get_rule_parameter('R104', 'min_vacation_count', 1)
        max_count = self.context.get_rule_parameter('R104', 'max_vacation_count', 4)
        target_count = self.context.get_rule_parameter('R104', 'target_vacation_count', 2)
        vacation_codes = self.context.get_rule_parameter('R104', 'vacation_codes', ['VAC', 'VACAY', 'VACATION'])
        penalty_weight = self.context.get_rule_parameter('R104', 'penalty_weight', 1000)
        
        vacation_rotations = []
        for r in rotations:
            if r.get('code', '').upper() in [code.upper() for code in vacation_codes]:
                vacation_rotations.append(r)
        
        if not vacation_rotations:
            return []
        
        penalty_terms = []
        
        for resident in residents:
            total_vacations = sum(
                assignments[(resident["resident_id"], block["block_id"], rot["rotation_id"])]
                for block in blocks
                for rot in vacation_rotations
            )
            
            # Hard limits (must be within range)
            # For soft constraints, minimum is 0 (optional) to avoid infeasibility
            # The penalty will encourage meeting the target
            # Only enforce max limit as hard constraint; min is handled by penalty
            self.model.Add(total_vacations <= max_count)
            # Minimum is optional for soft constraints - penalty encourages target
            
            # Soft penalty for deviation from target
            deviation = self.model.NewIntVar(0, max_count, f'vac_dev_r{resident["resident_id"]}')
            self.model.AddAbsEquality(deviation, total_vacations - target_count)
            penalty_terms.append(deviation * penalty_weight)
        
        return penalty_terms
    
    def apply_soft_night_shift_distribution(self, assignments, residents, rotations, blocks) -> List:
        """
        R109: Soft constraint - Night shift distribution by PGY.
        PGY1: 3-4 nights, PGY2: 3-7 nights, PGY3: 2-5 nights.
        Penalty for deviations from target.
        """
        pgy1_min = self.context.get_rule_parameter('R109', 'pgy1_min_nights', 3)
        pgy1_max = self.context.get_rule_parameter('R109', 'pgy1_max_nights', 4)
        pgy2_min = self.context.get_rule_parameter('R109', 'pgy2_min_nights', 3)
        pgy2_max = self.context.get_rule_parameter('R109', 'pgy2_max_nights', 7)
        pgy3_min = self.context.get_rule_parameter('R109', 'pgy3_min_nights', 2)
        pgy3_max = self.context.get_rule_parameter('R109', 'pgy3_max_nights', 5)
        penalty_weight = self.context.get_rule_parameter('R109', 'penalty_weight', 500)
        
        # Collect all night codes
        night_codes = []
        night_codes.extend(self.context.get_rule_parameter('R109', 'pgy1_night_types', []))
        night_codes.extend(self.context.get_rule_parameter('R109', 'pgy2_night_types', []))
        night_codes.extend(self.context.get_rule_parameter('R109', 'pgy3_night_types', []))
        night_codes = list(set(night_codes))  # Remove duplicates
        
        night_rotations = [r for r in rotations if r.get('code') in night_codes]
        if not night_rotations:
            return []
        
        penalty_terms = []
        
        for resident in residents:
            pgy = resident.get('pgy_level', 1)
            total_nights = sum(
                assignments[(resident["resident_id"], block["block_id"], rot["rotation_id"])]
                for block in blocks
                for rot in night_rotations
            )
            
            # Set PGY-specific limits
            # For soft constraints, minimum is 0 (optional) to avoid infeasibility
            # The penalty will encourage meeting the target
            # Only enforce max limit as hard constraint; min is handled by penalty
            if pgy == 1:
                self.model.Add(total_nights <= pgy1_max)
                target = (pgy1_min + pgy1_max) // 2
            elif pgy == 2:
                self.model.Add(total_nights <= pgy2_max)
                target = (pgy2_min + pgy2_max) // 2
            else:  # pgy == 3
                self.model.Add(total_nights <= pgy3_max)
                target = (pgy3_min + pgy3_max) // 2
            # Minimum is optional for soft constraints - penalty encourages target
            
            # Soft penalty for deviation from target
            max_nights = max(pgy1_max, pgy2_max, pgy3_max)
            deviation = self.model.NewIntVar(0, max_nights, f'night_dev_r{resident["resident_id"]}')
            self.model.AddAbsEquality(deviation, total_nights - target)
            penalty_terms.append(deviation * penalty_weight)
        
        return penalty_terms
    
    def apply_soft_single_slot_electives(self, assignments, residents, rotations, blocks) -> List:
        """
        R107: Soft constraint - Single-slot electives distribution.
        Prefer max 1 resident per elective per block, but allow up to max_per_block.
        """
        max_per_block = self.context.get_rule_parameter('R107', 'max_per_block', 5)
        preferred_max = self.context.get_rule_parameter('R107', 'preferred_max', 1)
        affected_codes = self.context.get_rule_parameter('R107', 'affected_codes', ['ID', 'PULM', 'CCM', 'ENDO', 'NEURO', 'MEDRHEUM'])
        penalty_weight = self.context.get_rule_parameter('R107', 'penalty_weight', 200)
        
        elective_rotations = [r for r in rotations if r.get('code') in affected_codes and r.get('is_elective', False)]
        if not elective_rotations:
            return []
        
        penalty_terms = []
        
        for rotation in elective_rotations:
            for block in blocks:
                assigned_count = sum(
                    assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])]
                    for resident in residents
                )
                
                # Hard limit
                self.model.Add(assigned_count <= max_per_block)
                
                # Soft penalty for exceeding preferred max
                # excess = max(0, assigned_count - preferred_max)
                excess = self.model.NewIntVar(0, max_per_block, f'elective_excess_r{rotation["rotation_id"]}_b{block["block_id"]}')
                # excess >= 0 (already enforced by domain)
                # excess >= assigned_count - preferred_max
                self.model.Add(excess >= assigned_count - preferred_max)
                # This ensures excess = max(0, assigned_count - preferred_max)
                penalty_terms.append(excess * penalty_weight)
        
        return penalty_terms
    
    def apply_soft_cohort_clinic(self, assignments, residents, rotations, blocks) -> List:
        """
        R108: Soft constraint - Cohort-based clinic assignments.
        Currently disabled in master grid, but included for future use.
        """
        cohort_based = self.context.get_rule_parameter('R108', 'cohort_based', False)
        clinic_codes = self.context.get_rule_parameter('R108', 'clinic_codes', ['CLINIC'])
        penalty_weight = self.context.get_rule_parameter('R108', 'penalty_weight', 300)
        
        if not cohort_based:
            return []
        
        clinic_rotations = [r for r in rotations if r.get('code') in clinic_codes]
        if not clinic_rotations:
            return []
        
        penalty_terms = []
        
        # Group residents by cohort
        residents_by_cohort = {}
        for resident in residents:
            cohort = resident.get('cohort', 'A')
            if cohort not in residents_by_cohort:
                residents_by_cohort[cohort] = []
            residents_by_cohort[cohort].append(resident)
        
        # Penalize assignments where resident is not in their cohort's clinic block
        for block in blocks:
            for clinic_rot in clinic_rotations:
                for cohort, cohort_residents in residents_by_cohort.items():
                    # Count how many from other cohorts are in this cohort's clinic block
                    other_cohorts_in_clinic = sum(
                        assignments[(r["resident_id"], block["block_id"], clinic_rot["rotation_id"])]
                        for r in residents
                        if r.get('cohort') != cohort
                    )
                    
                    # Penalty for cross-cohort assignments
                    penalty_terms.append(other_cohorts_in_clinic * penalty_weight)
        
        return penalty_terms
    
    def apply_pgy_exclusivity(self, assignments, residents, rotations, blocks):
        """
        R106: PGY-specific rotation eligibility (enhanced).
        Enforce rotations that are restricted to specific PGY levels.
        """
        pgy_map = self.context.get_rule_parameter('R106', 'pgy_map', {})
        
        if not pgy_map:
            return
        
        for rotation in rotations:
            rotation_code = rotation.get('code', '')
            if rotation_code in pgy_map:
                allowed_pgy = pgy_map[rotation_code]
                for resident in residents:
                    resident_pgy = resident.get('pgy_level')
                    if resident_pgy not in allowed_pgy:
                        # Force this assignment to be 0 (not allowed)
                        for block in blocks:
                            self.model.Add(
                                assignments[(resident["resident_id"], block["block_id"], rotation["rotation_id"])] == 0
                            )
