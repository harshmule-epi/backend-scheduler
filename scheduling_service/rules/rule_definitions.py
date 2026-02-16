"""
Rule Definitions
Defines all validation rules with configurable parameters.
"""

from typing import Dict, Any
from pydantic import BaseModel


class RuleDefinition(BaseModel):
    rule_code: str
    rule_type: str  # 'Hard' or 'Soft'
    description: str
    severity: str  # 'Critical', 'Major', 'Minor'
    default_parameters: Dict[str, Any]
    validate_function: str  # Function name in RuleValidator


# All rule definitions
RULE_DEFINITIONS: Dict[str, RuleDefinition] = {
    'R001': RuleDefinition(
        rule_code='R001',
        rule_type='Hard',
        description='No consecutive ICU or Night blocks',
        severity='Critical',
        default_parameters={'max_consecutive': 1, 'affected_codes': ['ICU', 'ICUN', 'HOSPN', 'TELEN', 'GMFN']},
        validate_function='validate_no_consecutive_icu_night'
    ),
    
    'R002': RuleDefinition(
        rule_code='R002',
        rule_type='Hard',
        description='Maximum ICU blocks per year',
        severity='Critical',
        default_parameters={'max_blocks': 3, 'icu_codes': ['ICU', 'ICUN']},
        validate_function='validate_icu_limit'
    ),
    
    'R003': RuleDefinition(
        rule_code='R003',
        rule_type='Hard',
        description='ACGME duty hour compliance (≤80 hours/week)',
        severity='Critical',
        default_parameters={'max_hours_per_week': 80},
        validate_function='validate_duty_hours'
    ),
    
    'R004': RuleDefinition(
        rule_code='R004',
        rule_type='Hard',
        description='Minimum gap between vacation blocks',
        severity='Major',
        default_parameters={'min_gap_weeks': 12, 'vacation_codes': ['VAC', 'VACATION']},
        validate_function='validate_vacation_gap'
    ),
    
    'R007': RuleDefinition(
        rule_code='R007',
        rule_type='Hard',
        description='Rotation capacity limits (min/max residents)',
        severity='Critical',
        default_parameters={},
        validate_function='validate_rotation_capacity'
    ),
    
    'R008': RuleDefinition(
        rule_code='R008',
        rule_type='Hard',
        description='PGY-level eligibility for rotations',
        severity='Critical',
        default_parameters={},
        validate_function='validate_pgy_eligibility'
    ),
    
    'R009': RuleDefinition(
        rule_code='R009',
        rule_type='Hard',
        description='No night shifts before/after clinic blocks',
        severity='Major',
        default_parameters={'enabled': True, 'clinic_codes': ['CLINIC', 'AMB'], 'night_codes': ['HOSPN', 'TELEN', 'GMFN', 'ICUN']},
        validate_function='validate_no_night_around_clinic'
    ),
    
    'R010': RuleDefinition(
        rule_code='R010',
        rule_type='Hard',
        description='Jeopardy coverage requirements per block',
        severity='Critical',
        default_parameters={'min_pgy1': 2, 'min_pgy2': 1, 'min_pgy3': 2, 'jeopardy_codes': ['JEOP', 'JEOPARDY']},
        validate_function='validate_jeopardy_coverage'
    ),
    
    'E001': RuleDefinition(
        rule_code='E001',
        rule_type='Hard',
        description='Elective PGY eligibility',
        severity='Critical',
        default_parameters={},
        validate_function='validate_elective_pgy'
    ),
    
    'E002': RuleDefinition(
        rule_code='E002',
        rule_type='Hard',
        description='Elective weekend coverage requirements',
        severity='Major',
        default_parameters={'weekend_required_codes': ['ID', 'PULM']},
        validate_function='validate_elective_weekend'
    ),
    
    'E003': RuleDefinition(
        rule_code='E003',
        rule_type='Hard',
        description='Exclusive elective assignments (max 1 resident)',
        severity='Critical',
        default_parameters={'max_residents': 1, 'exclusive_codes': ['CCM']},
        validate_function='validate_exclusive_elective'
    ),
    
    'R104': RuleDefinition(
        rule_code='R104',
        rule_type='Soft',
        description='Vacation blocks per academic year',
        severity='Major',
        default_parameters={
            'min_vacation_count': 1,
            'max_vacation_count': 4,
            'target_vacation_count': 2,
            'vacation_codes': ['VAC', 'VACAY', 'VACATION'],
            'penalty_weight': 1000
        },
        validate_function='validate_vacation_count'
    ),
    
    'R106': RuleDefinition(
        rule_code='R106',
        rule_type='Hard',
        description='PGY-specific rotation eligibility',
        severity='Critical',
        default_parameters={
            'pgy_map': {
                'ONC': [2],
                'OFFSITE': [2],
                'ED': [3],
                'HOSP': [3],
                'MEDRHEUM': [3],
                'TTC': [3],
                'CMR': [3],
                'JEOP/MEDRHEUM': [2]
            }
        },
        validate_function='validate_pgy_exclusivity'
    ),
    
    'R107': RuleDefinition(
        rule_code='R107',
        rule_type='Soft',
        description='Single-slot electives distribution',
        severity='Major',
        default_parameters={
            'max_per_block': 5,
            'preferred_max': 1,
            'affected_codes': ['ID', 'PULM', 'CCM', 'ENDO', 'NEURO', 'MEDRHEUM'],
            'penalty_weight': 200
        },
        validate_function='validate_single_slot_electives'
    ),
    
    'R108': RuleDefinition(
        rule_code='R108',
        rule_type='Soft',
        description='Cohort-based clinic assignments',
        severity='Major',
        default_parameters={
            'enabled': False,
            'cohort_based': False,
            'clinic_codes': ['CLINIC'],
            'penalty_weight': 300
        },
        validate_function='validate_cohort_clinic'
    ),
    
    'R109': RuleDefinition(
        rule_code='R109',
        rule_type='Soft',
        description='Night shift distribution by PGY',
        severity='Major',
        default_parameters={
            'pgy1_min_nights': 3,
            'pgy1_max_nights': 4,
            'pgy1_night_types': ['HOSPN', 'TELEN', 'GMFN', 'ICUN', 'NIGHTS', 'NIGHTS(T)'],
            'pgy2_min_nights': 3,
            'pgy2_max_nights': 7,
            'pgy2_night_types': ['HOSPN', 'TELEN', 'GMFN', 'ICUN', 'T3NIGHTS'],
            'pgy3_min_nights': 2,
            'pgy3_max_nights': 5,
            'pgy3_night_types': ['HOSPN', 'TELEN', 'GMFN', 'ICUN', 'T3NIGHTS', 'NIGHTS(T)'],
            'penalty_weight': 500
        },
        validate_function='validate_night_shift_distribution'
    ),
    
    'R110': RuleDefinition(
        rule_code='R110',
        rule_type='Soft',
        description='Jeopardy elective combination rules',
        severity='Minor',
        default_parameters={
            'allowed_electives': ['CARDS', 'ENDO', 'GI', 'HO', 'ID', 'MEDRHEUM', 'NEURO', 'PULM', 'RENAL'],
            'penalty_weight': 100
        },
        validate_function='validate_jeopardy_elective_combination'
    ),
    
    'P001': RuleDefinition(
        rule_code='P001',
        rule_type='Soft',
        description='Resident preferences',
        severity='Major',
        default_parameters={
            'preference_weight': 1.0,
            'preference_scale': 10
        },
        validate_function='validate_resident_preferences'  # Non-blocking validation
    ),
}


def get_rule_definition(rule_code: str) -> RuleDefinition:
    """Get rule definition by code"""
    return RULE_DEFINITIONS.get(rule_code)


def get_all_hard_rules() -> Dict[str, RuleDefinition]:
    """Get all hard constraint rules"""
    return {k: v for k, v in RULE_DEFINITIONS.items() if v.rule_type == 'Hard'}


def get_all_soft_rules() -> Dict[str, RuleDefinition]:
    """Get all soft constraint rules"""
    return {k: v for k, v in RULE_DEFINITIONS.items() if v.rule_type == 'Soft'}

