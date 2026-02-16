"""
Rule Validator
Implements validation functions for each rule.
"""

from typing import List, Dict, Any
from collections import defaultdict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text


class TenantRuleValidator:
    """
    Validates schedules against department-specific rules.
    Each validation function returns a list of violations.
    """
    
    def __init__(self, context, residents: List[Dict], rotations: List[Dict], blocks: List[Dict]):
        self.context = context
        # Normalize all ids to integers so lookups work regardless of upstream string/int mix
        self.residents = {int(r['resident_id']): r for r in residents}
        self.rotations = {int(r['rotation_id']): r for r in rotations}
        self.blocks = {int(b['block_id']): b for b in blocks}
        self.blocks_sorted = sorted(blocks, key=lambda x: x.get('block_number', 0))
    
    # ========== VALIDATION FUNCTIONS ==========
    
    def validate_no_consecutive_icu_night(self, assignments: List[Dict]) -> List[Dict]:
        """
        R001: No consecutive ICU or Night blocks.
        Check if any resident has ICU/Night rotations in consecutive blocks.
        """
        violations = []
        affected_codes = self.context.get_rule_parameter('R001', 'affected_codes', ['ICU', 'ICUN', 'HOSPN', 'TELEN', 'GMFN'])
        
        # Group assignments by resident
        resident_assignments = defaultdict(list)
        for assignment in assignments:
            resident_assignments[assignment['resident_id']].append(assignment)
        
        # Check each resident
        for resident_id, res_assignments in resident_assignments.items():
            # Sort by block number
            res_assignments_sorted = sorted(
                res_assignments, 
                key=lambda x: self.blocks.get(x['block_id'], {}).get('block_number', 0)
            )
            
            # Check consecutive blocks
            for i in range(len(res_assignments_sorted) - 1):
                current = res_assignments_sorted[i]
                next_assign = res_assignments_sorted[i + 1]
                
                current_rotation = self.rotations.get(current['rotation_id'], {})
                next_rotation = self.rotations.get(next_assign['rotation_id'], {})
                
                current_block = self.blocks.get(current['block_id'], {})
                next_block = self.blocks.get(next_assign['block_id'], {})
                
                current_block_num = current_block.get('block_number', 0)
                next_block_num = next_block.get('block_number', 0)
                
                # Check if consecutive
                if next_block_num == current_block_num + 1:
                    # Check if both are ICU/Night
                    current_code = current_rotation.get('code', '')
                    next_code = next_rotation.get('code', '')
                    if current_code in affected_codes and next_code in affected_codes:
                        violations.append({
                            'rule_id': 'R001',
                            'resident_id': resident_id,
                            'block_id': current['block_id'],
                            'assignment_id': current.get('assignment_id'),
                            'message': f"Resident has consecutive {current_code} and {next_code} in blocks {current_block_num} and {next_block_num}",
                            'severity': 'Critical'
                        })
        
        return violations
    
    def validate_icu_limit(self, assignments: List[Dict]) -> List[Dict]:
        """
        R002: Maximum ICU blocks per year.
        Count ICU blocks per resident and check against limit.
        """
        violations = []
        max_icu_blocks = self.context.get_rule_parameter('R002', 'max_blocks', 3)
        icu_codes = self.context.get_rule_parameter('R002', 'icu_codes', ['ICU', 'ICUN'])
        
        # Count ICU assignments per resident
        icu_counts = defaultdict(int)
        for assignment in assignments:
            rotation = self.rotations.get(assignment['rotation_id'], {})
            if rotation.get('code') in icu_codes:
                icu_counts[assignment['resident_id']] += 1
        
        # Check limits
        for resident_id, count in icu_counts.items():
            if count > max_icu_blocks:
                resident = self.residents.get(resident_id, {})
                violations.append({
                    'rule_id': 'R002',
                    'resident_id': resident_id,
                    'block_id': None,
                    'assignment_id': None,
                    'message': f"Resident {resident.get('first_name', '')} {resident.get('last_name', '')} assigned {count} ICU blocks (max: {max_icu_blocks})",
                    'severity': 'Critical'
                })
        
        return violations
    
    def validate_duty_hours(self, assignments: List[Dict]) -> List[Dict]:
        """
        R003: ACGME duty hour compliance (≤80 hours/week).
        Calculate duty hours per resident per week.
        """
        violations = []
        max_hours = self.context.get_rule_parameter('R003', 'max_hours_per_week', 80)
        
        # Group by resident and block
        for assignment in assignments:
            rotation = self.rotations.get(assignment['rotation_id'], {})
            duty_hours = rotation.get('duty_hours_per_week', 60)  # Default if not set
            
            if duty_hours > max_hours:
                resident = self.residents.get(assignment['resident_id'], {})
                block = self.blocks.get(assignment['block_id'], {})
                violations.append({
                    'rule_id': 'R003',
                    'resident_id': assignment['resident_id'],
                    'block_id': assignment['block_id'],
                    'assignment_id': assignment.get('assignment_id'),
                    'message': f"Resident {resident.get('first_name', '')} {resident.get('last_name', '')} assigned {duty_hours} hours/week in block {block.get('block_number', 'N/A')} (max: {max_hours})",
                    'severity': 'Critical'
                })
        
        return violations
    
    def validate_vacation_gap(self, assignments: List[Dict]) -> List[Dict]:
        """
        R004: Minimum gap between vacation blocks.
        Check gap between consecutive vacation assignments.
        """
        violations = []
        min_gap_weeks = self.context.get_rule_parameter('R004', 'min_gap_weeks', 12)
        min_gap_blocks = min_gap_weeks // 2  # Convert weeks to blocks (assuming 2-week blocks)
        vacation_codes = self.context.get_rule_parameter('R004', 'vacation_codes', ['VAC', 'VACATION'])
        
        # Find vacation assignments per resident
        resident_vacations = defaultdict(list)
        for assignment in assignments:
            rotation = self.rotations.get(assignment['rotation_id'], {})
            rotation_code = rotation.get('code', '').upper()
            if any(vac_code in rotation_code for vac_code in vacation_codes):
                resident_vacations[assignment['resident_id']].append(assignment)
        
        # Check gaps
        for resident_id, vacations in resident_vacations.items():
            if len(vacations) < 2:
                continue  # Need at least 2 vacations to check gap
            
            # Sort by block number
            vacations_sorted = sorted(
                vacations, 
                key=lambda x: self.blocks.get(x['block_id'], {}).get('block_number', 0)
            )
            
            for i in range(len(vacations_sorted) - 1):
                current_block = self.blocks.get(vacations_sorted[i]['block_id'], {})
                next_block = self.blocks.get(vacations_sorted[i + 1]['block_id'], {})
                current_block_num = current_block.get('block_number', 0)
                next_block_num = next_block.get('block_number', 0)
                gap = next_block_num - current_block_num
                
                if gap < min_gap_blocks:
                    resident = self.residents.get(resident_id, {})
                    violations.append({
                        'rule_id': 'R004',
                        'resident_id': resident_id,
                        'block_id': vacations_sorted[i]['block_id'],
                        'assignment_id': vacations_sorted[i].get('assignment_id'),
                        'message': f"Resident {resident.get('first_name', '')} {resident.get('last_name', '')} has vacation blocks with {gap * 2} weeks gap (min: {min_gap_weeks} weeks)",
                        'severity': 'Major'
                    })
        
        return violations
    
    def validate_rotation_capacity(self, assignments: List[Dict]) -> List[Dict]:
        """
        R007: Rotation capacity limits (min/max residents per block).
        Count residents per rotation per block and check limits.
        """
        violations = []
        
        # Count assignments per rotation per block
        rotation_block_counts = defaultdict(lambda: defaultdict(int))
        for assignment in assignments:
            rotation_block_counts[assignment['rotation_id']][assignment['block_id']] += 1
        
        # Check limits
        for rotation_id, block_counts in rotation_block_counts.items():
            rotation = self.rotations.get(rotation_id, {})
            min_capacity = rotation.get('min_capacity')
            max_capacity = rotation.get('max_capacity')
            
            for block_id, count in block_counts.items():
                block = self.blocks.get(block_id, {})
                
                # Check minimum
                if min_capacity and count < min_capacity:
                    violations.append({
                        'rule_id': 'R007',
                        'resident_id': None,
                        'block_id': block_id,
                        'assignment_id': None,
                        'message': f"Rotation {rotation.get('code', 'N/A')} in block {block.get('block_number', 'N/A')} has {count} residents (min: {min_capacity})",
                        'severity': 'Critical'
                    })
                
                # Check maximum
                if max_capacity and count > max_capacity:
                    violations.append({
                        'rule_id': 'R007',
                        'resident_id': None,
                        'block_id': block_id,
                        'assignment_id': None,
                        'message': f"Rotation {rotation.get('code', 'N/A')} in block {block.get('block_number', 'N/A')} has {count} residents (max: {max_capacity})",
                        'severity': 'Critical'
                    })
        
        return violations
    
    def validate_pgy_eligibility(self, assignments: List[Dict]) -> List[Dict]:
        """
        R008: PGY-level eligibility for rotations.
        Check if resident's PGY level is eligible for assigned rotation.
        """
        violations = []
        
        for assignment in assignments:
            resident = self.residents.get(assignment['resident_id'], {})
            rotation = self.rotations.get(assignment['rotation_id'], {})
            
            eligible_pgy = rotation.get('eligible_pgy', [])
            if isinstance(eligible_pgy, str):
                import json
                try:
                    eligible_pgy = json.loads(eligible_pgy)
                except:
                    eligible_pgy = []
            
            if eligible_pgy and resident.get('pgy_level') not in eligible_pgy:
                block = self.blocks.get(assignment['block_id'], {})
                violations.append({
                    'rule_id': 'R008',
                    'resident_id': assignment['resident_id'],
                    'block_id': assignment['block_id'],
                    'assignment_id': assignment.get('assignment_id'),
                    'message': f"PGY-{resident.get('pgy_level', 'N/A')} resident {resident.get('first_name', '')} {resident.get('last_name', '')} assigned to {rotation.get('code', 'N/A')} (eligible: PGY-{eligible_pgy}) in block {block.get('block_number', 'N/A')}",
                    'severity': 'Critical'
                })
        
        return violations
    
    def validate_no_night_around_clinic(self, assignments: List[Dict]) -> List[Dict]:
        """
        R009: No night shifts before/after clinic blocks.
        Check if resident has night rotation adjacent to clinic rotation.
        """
        violations = []
        
        if not self.context.get_rule_parameter('R009', 'enabled', True):
            return violations  # Rule disabled
        
        clinic_codes = self.context.get_rule_parameter('R009', 'clinic_codes', ['CLINIC', 'AMB'])
        night_codes = self.context.get_rule_parameter('R009', 'night_codes', ['HOSPN', 'TELEN', 'GMFN', 'ICUN'])
        
        # Group by resident
        resident_assignments = defaultdict(list)
        for assignment in assignments:
            resident_assignments[assignment['resident_id']].append(assignment)
        
        # Check each resident
        for resident_id, res_assignments in resident_assignments.items():
            # Sort by block number
            res_assignments_sorted = sorted(
                res_assignments, 
                key=lambda x: self.blocks.get(x['block_id'], {}).get('block_number', 0)
            )
            
            for i in range(len(res_assignments_sorted)):
                current = res_assignments_sorted[i]
                current_rotation = self.rotations.get(current['rotation_id'], {})
                current_code = current_rotation.get('code', '').upper()
                
                # Check if current is clinic
                if any(clinic in current_code for clinic in clinic_codes):
                    current_block = self.blocks.get(current['block_id'], {})
                    current_block_num = current_block.get('block_number', 0)
                    
                    # Check previous block
                    if i > 0:
                        prev = res_assignments_sorted[i - 1]
                        prev_rotation = self.rotations.get(prev['rotation_id'], {})
                        prev_block = self.blocks.get(prev['block_id'], {})
                        prev_block_num = prev_block.get('block_number', 0)
                        prev_code = prev_rotation.get('code', '')
                        
                        if prev_block_num == current_block_num - 1 and prev_code in night_codes:
                            resident = self.residents.get(resident_id, {})
                            violations.append({
                                'rule_id': 'R009',
                                'resident_id': resident_id,
                                'block_id': current['block_id'],
                                'assignment_id': current.get('assignment_id'),
                                'message': f"Resident {resident.get('first_name', '')} {resident.get('last_name', '')} has {prev_code} before clinic in blocks {prev_block_num}-{current_block_num}",
                                'severity': 'Major'
                            })
                    
                    # Check next block
                    if i < len(res_assignments_sorted) - 1:
                        next_assign = res_assignments_sorted[i + 1]
                        next_rotation = self.rotations.get(next_assign['rotation_id'], {})
                        next_block = self.blocks.get(next_assign['block_id'], {})
                        next_block_num = next_block.get('block_number', 0)
                        next_code = next_rotation.get('code', '')
                        
                        if next_block_num == current_block_num + 1 and next_code in night_codes:
                            resident = self.residents.get(resident_id, {})
                            violations.append({
                                'rule_id': 'R009',
                                'resident_id': resident_id,
                                'block_id': current['block_id'],
                                'assignment_id': current.get('assignment_id'),
                                'message': f"Resident {resident.get('first_name', '')} {resident.get('last_name', '')} has {next_code} after clinic in blocks {current_block_num}-{next_block_num}",
                                'severity': 'Major'
                            })
        
        return violations
    
    def validate_jeopardy_coverage(self, assignments: List[Dict]) -> List[Dict]:
        """
        R010: Jeopardy coverage requirements per block.
        Check if each block has minimum required jeopardy coverage with proper PGY mix.
        """
        violations = []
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
        
        # Count jeopardy assignments per block by PGY level
        block_jeopardy = defaultdict(lambda: {'pgy1': 0, 'pgy2': 0, 'pgy3': 0})
        
        for assignment in assignments:
            rotation = self.rotations.get(assignment['rotation_id'], {})
            rotation_code = rotation.get('code', '').upper()
            if any(jeop in rotation_code for jeop in jeopardy_codes) or rotation_code.startswith('JEOP/'):
                resident = self.residents.get(assignment['resident_id'], {})
                pgy_level = resident.get('pgy_level', 0)
                
                if pgy_level == 1:
                    block_jeopardy[assignment['block_id']]['pgy1'] += 1
                elif pgy_level == 2:
                    block_jeopardy[assignment['block_id']]['pgy2'] += 1
                elif pgy_level == 3:
                    block_jeopardy[assignment['block_id']]['pgy3'] += 1
        
        # Check each block
        for block_id, counts in block_jeopardy.items():
            block = self.blocks.get(block_id, {})
            
            if min_pgy1 > 0 and counts['pgy1'] < min_pgy1:
                violations.append({
                    'rule_id': 'R010',
                    'resident_id': None,
                    'block_id': block_id,
                    'assignment_id': None,
                    'message': f"Block {block.get('block_number', 'N/A')} has {counts['pgy1']} PGY1 jeopardy residents (min: {min_pgy1})",
                    'severity': 'Critical'
                })
            
            if min_pgy2 > 0 and counts['pgy2'] < min_pgy2:
                violations.append({
                    'rule_id': 'R010',
                    'resident_id': None,
                    'block_id': block_id,
                    'assignment_id': None,
                    'message': f"Block {block.get('block_number', 'N/A')} has {counts['pgy2']} PGY2 jeopardy residents (min: {min_pgy2})",
                    'severity': 'Critical'
                })
            
            if min_pgy3 > 0 and counts['pgy3'] < min_pgy3:
                violations.append({
                    'rule_id': 'R010',
                    'resident_id': None,
                    'block_id': block_id,
                    'assignment_id': None,
                    'message': f"Block {block.get('block_number', 'N/A')} has {counts['pgy3']} PGY3 jeopardy residents (min: {min_pgy3})",
                    'severity': 'Critical'
                })
        
        return violations
    
    def validate_elective_pgy(self, assignments: List[Dict]) -> List[Dict]:
        """
        E001: Elective PGY eligibility.
        Check PGY eligibility for elective rotations (same as R008 but specifically for electives).
        """
        violations = []
        
        for assignment in assignments:
            rotation = self.rotations.get(assignment['rotation_id'], {})
            
            if not rotation.get('is_elective', False):
                continue  # Skip non-electives
            
            resident = self.residents.get(assignment['resident_id'], {})
            eligible_pgy = rotation.get('eligible_pgy', [])
            
            if isinstance(eligible_pgy, str):
                import json
                try:
                    eligible_pgy = json.loads(eligible_pgy)
                except:
                    eligible_pgy = []
            
            if eligible_pgy and resident.get('pgy_level') not in eligible_pgy:
                block = self.blocks.get(assignment['block_id'], {})
                violations.append({
                    'rule_id': 'E001',
                    'resident_id': assignment['resident_id'],
                    'block_id': assignment['block_id'],
                    'assignment_id': assignment.get('assignment_id'),
                    'message': f"PGY-{resident.get('pgy_level', 'N/A')} resident {resident.get('first_name', '')} {resident.get('last_name', '')} assigned to elective {rotation.get('code', 'N/A')} (eligible: PGY-{eligible_pgy}) in block {block.get('block_number', 'N/A')}",
                    'severity': 'Critical'
                })
        
        return violations
    
    def validate_elective_weekend(self, assignments: List[Dict]) -> List[Dict]:
        """
        E002: Elective weekend coverage requirements.
        Check if electives requiring weekend coverage (ID, PULM) have it scheduled.
        
        Note: This is a simplified check. In reality, you'd need to verify actual weekend schedules.
        """
        violations = []
        weekend_required_codes = self.context.get_rule_parameter('E002', 'weekend_required_codes', ['ID', 'PULM'])
        
        # Group by rotation and block
        rotation_block_assignments = defaultdict(list)
        for assignment in assignments:
            rotation_block_assignments[(assignment['rotation_id'], assignment['block_id'])].append(assignment)
        
        # Check each elective requiring weekend coverage
        for (rotation_id, block_id), assigns in rotation_block_assignments.items():
            rotation = self.rotations.get(rotation_id, {})
            
            if rotation.get('is_elective') and rotation.get('code') in weekend_required_codes:
                # Check if weekend coverage is assigned (simplified check)
                if not rotation.get('requires_weekend_coverage', False):
                    continue
                
                # Here you would check if actual weekend schedule exists
                # For now, just log a warning if no residents assigned
                if len(assigns) == 0:
                    block = self.blocks.get(block_id, {})
                    violations.append({
                        'rule_id': 'E002',
                        'resident_id': None,
                        'block_id': block_id,
                        'assignment_id': None,
                        'message': f"Elective {rotation.get('code', 'N/A')} in block {block.get('block_number', 'N/A')} requires weekend coverage but no residents assigned",
                        'severity': 'Major'
                    })
        
        return violations
    
    def validate_exclusive_elective(self, assignments: List[Dict]) -> List[Dict]:
        """
        E003: Exclusive elective assignments (max 1 resident).
        Check if exclusive electives have only one resident assigned per block.
        """
        violations = []
        exclusive_codes = self.context.get_rule_parameter('E003', 'exclusive_codes', ['CCM'])
        max_residents = self.context.get_rule_parameter('E003', 'max_residents', 1)
        
        # Count assignments per rotation per block
        rotation_block_counts = defaultdict(lambda: defaultdict(list))
        for assignment in assignments:
            rotation_block_counts[assignment['rotation_id']][assignment['block_id']].append(assignment)
        
        # Check exclusive electives
        for rotation_id, block_counts in rotation_block_counts.items():
            rotation = self.rotations.get(rotation_id, {})
            
            # Check if this is an exclusive elective
            is_exclusive = (
                rotation.get('is_elective', False) and 
                (rotation.get('code') in exclusive_codes or rotation.get('exclusive_rule'))
            )
            
            if is_exclusive:
                for block_id, assigns in block_counts.items():
                    if len(assigns) > max_residents:
                        block = self.blocks.get(block_id, {})
                        resident_names = ', '.join([
                            f"{self.residents.get(a['resident_id'], {}).get('first_name', '')} {self.residents.get(a['resident_id'], {}).get('last_name', '')}" 
                            for a in assigns
                        ])
                        violations.append({
                            'rule_id': 'E003',
                            'resident_id': None,
                            'block_id': block_id,
                            'assignment_id': None,
                            'message': f"Exclusive elective {rotation.get('code', 'N/A')} in block {block.get('block_number', 'N/A')} has {len(assigns)} residents assigned (max: {max_residents}). Residents: {resident_names}",
                            'severity': 'Critical'
                        })
        
        return violations


    def validate_vacation_count(self, assignments: List[Dict]) -> List[Dict]:
        """
        R104: Vacation count per academic year.
        Check if each resident has 1-4 vacations (target 2).
        """
        violations = []
        min_count = self.context.get_rule_parameter('R104', 'min_vacation_count', 1)
        max_count = self.context.get_rule_parameter('R104', 'max_vacation_count', 4)
        target_count = self.context.get_rule_parameter('R104', 'target_vacation_count', 2)
        vacation_codes = self.context.get_rule_parameter('R104', 'vacation_codes', ['VAC', 'VACAY', 'VACATION'])
        
        # Group by resident
        resident_vacations = defaultdict(int)
        for assignment in assignments:
            rotation = self.rotations.get(assignment['rotation_id'], {})
            if rotation.get('code', '').upper() in [code.upper() for code in vacation_codes]:
                resident_vacations[assignment['resident_id']] += 1
        
        for resident_id, count in resident_vacations.items():
            resident = self.residents.get(resident_id, {})
            if count < min_count or count > max_count:
                violations.append({
                    'rule_id': 'R104',
                    'resident_id': resident_id,
                    'block_id': None,
                    'assignment_id': None,
                    'message': f"Resident {resident.get('first_name', '')} {resident.get('last_name', '')} has {count} vacation blocks (range: {min_count}-{max_count})",
                    'severity': 'Major'
                })
            elif count != target_count:
                violations.append({
                    'rule_id': 'R104',
                    'resident_id': resident_id,
                    'block_id': None,
                    'assignment_id': None,
                    'message': f"Resident {resident.get('first_name', '')} {resident.get('last_name', '')} has {count} vacation blocks (target: {target_count})",
                    'severity': 'Minor'
                })
        
        return violations
    
    def validate_pgy_exclusivity(self, assignments: List[Dict]) -> List[Dict]:
        """
        R106: PGY-specific rotation eligibility (enhanced).
        Check rotations that are restricted to specific PGY levels.
        """
        violations = []
        pgy_map = self.context.get_rule_parameter('R106', 'pgy_map', {})
        
        if not pgy_map:
            return violations
        
        for assignment in assignments:
            rotation = self.rotations.get(assignment['rotation_id'], {})
            rotation_code = rotation.get('code', '')
            
            if rotation_code in pgy_map:
                allowed_pgy = pgy_map[rotation_code]
                resident = self.residents.get(assignment['resident_id'], {})
                resident_pgy = resident.get('pgy_level')
                
                if resident_pgy not in allowed_pgy:
                    block = self.blocks.get(assignment['block_id'], {})
                    violations.append({
                        'rule_id': 'R106',
                        'resident_id': assignment['resident_id'],
                        'block_id': assignment['block_id'],
                        'assignment_id': assignment.get('assignment_id'),
                        'message': f"PGY-{resident_pgy} resident {resident.get('first_name', '')} {resident.get('last_name', '')} assigned to {rotation_code} (allowed: PGY-{allowed_pgy}) in block {block.get('block_number', 'N/A')}",
                        'severity': 'Critical'
                    })
        
        return violations
    
    def validate_night_shift_distribution(self, assignments: List[Dict]) -> List[Dict]:
        """
        R109: Night shift distribution by PGY.
        Check if night shifts are within PGY-specific ranges.
        """
        violations = []
        pgy1_min = self.context.get_rule_parameter('R109', 'pgy1_min_nights', 3)
        pgy1_max = self.context.get_rule_parameter('R109', 'pgy1_max_nights', 4)
        pgy2_min = self.context.get_rule_parameter('R109', 'pgy2_min_nights', 3)
        pgy2_max = self.context.get_rule_parameter('R109', 'pgy2_max_nights', 7)
        pgy3_min = self.context.get_rule_parameter('R109', 'pgy3_min_nights', 2)
        pgy3_max = self.context.get_rule_parameter('R109', 'pgy3_max_nights', 5)
        
        # Collect all night codes
        night_codes = []
        night_codes.extend(self.context.get_rule_parameter('R109', 'pgy1_night_types', []))
        night_codes.extend(self.context.get_rule_parameter('R109', 'pgy2_night_types', []))
        night_codes.extend(self.context.get_rule_parameter('R109', 'pgy3_night_types', []))
        night_codes = list(set(night_codes))  # Remove duplicates
        
        # Count night shifts per resident
        resident_nights = defaultdict(int)
        for assignment in assignments:
            rotation = self.rotations.get(assignment['rotation_id'], {})
            if rotation.get('code') in night_codes:
                resident_nights[assignment['resident_id']] += 1
        
        for resident_id, count in resident_nights.items():
            resident = self.residents.get(resident_id, {})
            pgy = resident.get('pgy_level', 1)
            
            if pgy == 1:
                min_nights, max_nights = pgy1_min, pgy1_max
            elif pgy == 2:
                min_nights, max_nights = pgy2_min, pgy2_max
            else:  # pgy == 3
                min_nights, max_nights = pgy3_min, pgy3_max
            
            if count < min_nights or count > max_nights:
                violations.append({
                    'rule_id': 'R109',
                    'resident_id': resident_id,
                    'block_id': None,
                    'assignment_id': None,
                    'message': f"PGY-{pgy} resident {resident.get('first_name', '')} {resident.get('last_name', '')} has {count} night shifts (range: {min_nights}-{max_nights})",
                    'severity': 'Major'
                })
        
        return violations
    
    def validate_single_slot_electives(self, assignments: List[Dict]) -> List[Dict]:
        """
        R107: Single-slot electives distribution.
        Check if electives exceed preferred max per block.
        """
        violations = []
        max_per_block = self.context.get_rule_parameter('R107', 'max_per_block', 5)
        preferred_max = self.context.get_rule_parameter('R107', 'preferred_max', 1)
        affected_codes = self.context.get_rule_parameter('R107', 'affected_codes', ['ID', 'PULM', 'CCM', 'ENDO', 'NEURO', 'MEDRHEUM'])
        
        # Count per rotation per block
        rotation_block_counts = defaultdict(lambda: defaultdict(int))
        for assignment in assignments:
            rotation = self.rotations.get(assignment['rotation_id'], {})
            if rotation.get('code') in affected_codes and rotation.get('is_elective', False):
                rotation_block_counts[assignment['rotation_id']][assignment['block_id']] += 1
        
        for rotation_id, block_counts in rotation_block_counts.items():
            rotation = self.rotations.get(rotation_id, {})
            for block_id, count in block_counts.items():
                if count > preferred_max:
                    block = self.blocks.get(block_id, {})
                    violations.append({
                        'rule_id': 'R107',
                        'resident_id': None,
                        'block_id': block_id,
                        'assignment_id': None,
                        'message': f"Elective {rotation.get('code', 'N/A')} in block {block.get('block_number', 'N/A')} has {count} residents (preferred max: {preferred_max})",
                        'severity': 'Major' if count > max_per_block else 'Minor'
                    })
        
        return violations
    
    def validate_cohort_clinic(self, assignments: List[Dict]) -> List[Dict]:
        """
        R108: Cohort-based clinic assignments.
        Currently disabled, but validation included for future use.
        """
        violations = []
        enabled = self.context.get_rule_parameter('R108', 'enabled', False)
        cohort_based = self.context.get_rule_parameter('R108', 'cohort_based', False)
        
        if not enabled or not cohort_based:
            return violations
        
        clinic_codes = self.context.get_rule_parameter('R108', 'clinic_codes', ['CLINIC'])
        clinic_rotations = [r for r in self.rotations.values() if r.get('code') in clinic_codes]
        
        # Group by cohort and block
        cohort_block_assignments = defaultdict(lambda: defaultdict(list))
        for assignment in assignments:
            rotation = self.rotations.get(assignment['rotation_id'], {})
            if rotation.get('code') in clinic_codes:
                resident = self.residents.get(assignment['resident_id'], {})
                cohort = resident.get('cohort', 'A')
                cohort_block_assignments[cohort][assignment['block_id']].append(assignment)
        
        # Check if residents from wrong cohort are in clinic
        for cohort, block_assignments in cohort_block_assignments.items():
            for block_id, assigns in block_assignments.items():
                for assignment in assigns:
                    resident = self.residents.get(assignment['resident_id'], {})
                    if resident.get('cohort') != cohort:
                        block = self.blocks.get(block_id, {})
                        violations.append({
                            'rule_id': 'R108',
                            'resident_id': assignment['resident_id'],
                            'block_id': block_id,
                            'assignment_id': assignment.get('assignment_id'),
                            'message': f"Resident {resident.get('first_name', '')} {resident.get('last_name', '')} from cohort {resident.get('cohort')} assigned to {cohort} clinic in block {block.get('block_number', 'N/A')}",
                            'severity': 'Major'
                        })
        
        return violations
    
    def validate_jeopardy_elective_combination(self, assignments: List[Dict]) -> List[Dict]:
        """
        R110: Jeopardy elective combination rules.
        Check if JEOP/* rotations are paired with allowed electives.
        """
        violations = []
        allowed_electives = self.context.get_rule_parameter('R110', 'allowed_electives', ['CARDS', 'ENDO', 'GI', 'HO', 'ID', 'MEDRHEUM', 'NEURO', 'PULM', 'RENAL'])
        
        # Check JEOP/* assignments
        for assignment in assignments:
            rotation = self.rotations.get(assignment['rotation_id'], {})
            rotation_code = rotation.get('code', '')
            
            if rotation_code.startswith('JEOP/'):
                # Extract elective from JEOP/ELECTIVE
                elective = rotation_code.split('/')[1] if '/' in rotation_code else None
                
                if elective and elective not in allowed_electives:
                    block = self.blocks.get(assignment['block_id'], {})
                    resident = self.residents.get(assignment['resident_id'], {})
                    violations.append({
                        'rule_id': 'R110',
                        'resident_id': assignment['resident_id'],
                        'block_id': assignment['block_id'],
                        'assignment_id': assignment.get('assignment_id'),
                        'message': f"JEOP/{elective} is not in allowed electives list. Allowed: {allowed_electives}",
                        'severity': 'Minor'
                    })
        
        return violations
    
    def validate_resident_preferences(self, assignments: List[Dict]) -> List[Dict]:
        """
        P001: Resident preferences validation (non-blocking).
        Preferences are soft constraints and should never cause schedule failure.
        This function exists for logging/debugging purposes only.
        
        Returns: Empty list (no violations, preferences are soft constraints)
        """
        # Preferences are soft constraints - no violations should be created
        # The actual preference satisfaction is calculated in fairness_calculator.py
        # This function is here for rule definition completeness but returns no violations
        return []
