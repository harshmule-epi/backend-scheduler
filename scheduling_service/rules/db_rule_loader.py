"""
Database Rule Loader
Loads scheduling rules from the database instead of hardcoded definitions.

Rules are stored in the rules table with:
- rule_code: Unique identifier (e.g., 'PGY1_FLOOR_DAY', 'PGY2_ICU_MAX')
- rule_type: 'Hard' or 'Soft'
- parameters: JSONB with rule-specific parameters
- active: Whether the rule is active
"""

import logging
from typing import Dict, Any, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from models import Rule
from scheduling_service.utils.schema import set_tenant_schema_context

logger = logging.getLogger(__name__)


# Rule categories for organization
RULE_CATEGORIES = {
    'BLOCK_STRUCTURE': 'Block structure rules (6+2 model, academic year)',
    'PGY_ELIGIBILITY': 'PGY-level eligibility rules',
    'PGY_QUANTITY': 'PGY-specific block count rules',
    'CAPACITY': 'Rotation capacity rules',
    'CONSECUTIVE': 'Consecutive block rules',
    'VACATION': 'Vacation placement rules',
    'MANDATORY': 'Mandatory rotation rules',
    'PAIRING': 'Resident pairing rules',
    'COHORT': 'Cohort-based rules',
    'CLINIC': 'Clinic block rules',
    'NIGHT': 'Night rotation rules',
    'ELECTIVE': 'Elective rotation rules',
    'JEOPARDY': 'Jeopardy coverage rules',
    'FAIRNESS': 'Fairness and distribution rules',
    'PREFERENCE': 'Preference satisfaction rules'
}


class DatabaseRuleLoader:
    """
    Loads scheduling rules from the database.
    
    Rules are organized by category and can be filtered by:
    - Rule type (Hard/Soft)
    - Category
    - Active status
    - PGY level applicability
    """
    
    def __init__(self, db: AsyncSession, tenant_id: int, department_id: int):
        self.db = db
        self.tenant_id = tenant_id
        self.department_id = department_id
        
        # Loaded rules
        self.rules: Dict[str, Dict] = {}  # rule_code -> rule_data
        self.hard_rules: Dict[str, Dict] = {}
        self.soft_rules: Dict[str, Dict] = {}
        self.rules_by_category: Dict[str, List[Dict]] = {}
    
    async def load_rules(self) -> Dict[str, Dict]:
        """
        Load all active rules from the database.
        
        Returns:
            Dict mapping rule_code to rule data
        """
        await set_tenant_schema_context(self.db, self.tenant_id)
        
        try:
            stmt = select(Rule).filter(
                Rule.tenant_id == self.tenant_id,
                Rule.department_id == self.department_id,
                Rule.active == True
            ).order_by(Rule.rule_code)
            
            result = await self.db.execute(stmt)
            rules = result.scalars().all()
            
            for rule in rules:
                rule_data = {
                    'rule_id': rule.id,
                    'rule_code': rule.rule_code,
                    'rule_type': rule.rule_type,
                    'description': rule.description,
                    'severity': rule.severity,
                    'parameters': rule.parameters or {},
                    'active': rule.active
                }
                
                self.rules[rule.rule_code] = rule_data
                
                # Categorize by type
                if rule.rule_type == 'Hard':
                    self.hard_rules[rule.rule_code] = rule_data
                else:
                    self.soft_rules[rule.rule_code] = rule_data
                
                # Categorize by category (from parameters)
                category = rule_data['parameters'].get('category', 'GENERAL')
                if category not in self.rules_by_category:
                    self.rules_by_category[category] = []
                self.rules_by_category[category].append(rule_data)
            
            logger.info(f"Loaded {len(self.rules)} rules from database "
                       f"({len(self.hard_rules)} hard, {len(self.soft_rules)} soft)")
            
            return self.rules
            
        except Exception as e:
            logger.error(f"Error loading rules from database: {str(e)}")
            return {}
    
    def get_rule(self, rule_code: str) -> Optional[Dict]:
        """Get a specific rule by code."""
        return self.rules.get(rule_code)
    
    def get_rule_parameter(self, rule_code: str, param_name: str, default: Any = None) -> Any:
        """Get a specific parameter from a rule."""
        rule = self.rules.get(rule_code)
        if rule:
            return rule.get('parameters', {}).get(param_name, default)
        return default
    
    def get_hard_rules(self) -> Dict[str, Dict]:
        """Get all hard constraint rules."""
        return self.hard_rules.copy()
    
    def get_soft_rules(self) -> Dict[str, Dict]:
        """Get all soft constraint rules."""
        return self.soft_rules.copy()
    
    def get_rules_by_category(self, category: str) -> List[Dict]:
        """Get all rules in a specific category."""
        return self.rules_by_category.get(category, [])
    
    def get_pgy_rules(self, pgy_level: int) -> List[Dict]:
        """Get all rules applicable to a specific PGY level."""
        pgy_rules = []
        
        for rule_code, rule_data in self.rules.items():
            params = rule_data.get('parameters', {})
            
            # Check if rule applies to this PGY level
            applicable_pgy = params.get('applicable_pgy', [])
            if not applicable_pgy or pgy_level in applicable_pgy:
                pgy_rules.append(rule_data)
        
        return pgy_rules
    
    def get_rotation_rules(self, rotation_code: str) -> List[Dict]:
        """Get all rules applicable to a specific rotation."""
        rotation_rules = []
        
        for rule_code, rule_data in self.rules.items():
            params = rule_data.get('parameters', {})
            
            # Check if rule applies to this rotation
            applicable_rotations = params.get('applicable_rotations', [])
            affected_codes = params.get('affected_codes', [])
            
            if rotation_code in applicable_rotations or rotation_code in affected_codes:
                rotation_rules.append(rule_data)
        
        return rotation_rules


def get_default_cohort_rules() -> List[Dict]:
    """
    Get default rules for cohort-based scheduling.
    These are the rules that should be seeded into the database.
    """
    return [
        # Block Structure Rules
        {
            'rule_code': 'BLOCK_STRUCTURE_6_2',
            'rule_type': 'Hard',
            'description': '6+2 model: 6 weeks inpatient + 2 weeks outpatient per 8-week cycle',
            'severity': 'Critical',
            'parameters': {
                'category': 'BLOCK_STRUCTURE',
                'inpatient_weeks': 6,
                'outpatient_weeks': 2,
                'cycle_blocks': 4,  # 4 blocks of 2 weeks = 8 weeks
                'clinic_position': 4  # 4th block in cycle is clinic
            }
        },
        {
            'rule_code': 'ACADEMIC_YEAR_STRUCTURE',
            'rule_type': 'Hard',
            'description': 'Academic year: July 1 - June 30, 26 blocks of 2 weeks (last may be 15 days)',
            'severity': 'Critical',
            'parameters': {
                'category': 'BLOCK_STRUCTURE',
                'total_blocks': 26,
                'block_duration_days': 14,
                'last_block_days': 15,  # Last block may be 15 days
                'start_month': 7,  # July
                'end_month': 6  # June
            }
        },
        
        # Vacation Rules
        {
            'rule_code': 'VACATION_COUNT',
            'rule_type': 'Hard',
            'description': '2 vacation blocks per resident per academic year',
            'severity': 'Critical',
            'parameters': {
                'category': 'VACATION',
                'vacation_count': 2,
                'vacation_codes': ['VAC', 'VACATION']
            }
        },
        {
            'rule_code': 'VACATION_DISTRIBUTION',
            'rule_type': 'Hard',
            'description': '1 vacation in first 13 blocks, 1 in last 13 blocks',
            'severity': 'Critical',
            'parameters': {
                'category': 'VACATION',
                'first_half_count': 1,
                'second_half_count': 1,
                'first_half_blocks': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13],
                'second_half_blocks': [14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26]
            }
        },
        {
            'rule_code': 'VACATION_NOT_CLINIC',
            'rule_type': 'Hard',
            'description': 'Vacation blocks cannot be clinic blocks',
            'severity': 'Critical',
            'parameters': {
                'category': 'VACATION',
                'forbidden_rotation_types': ['CLINIC', 'OUTPATIENT']
            }
        },
        {
            'rule_code': 'VACATION_NOT_CONSECUTIVE',
            'rule_type': 'Hard',
            'description': 'Vacation blocks cannot be consecutive',
            'severity': 'Critical',
            'parameters': {
                'category': 'VACATION',
                'min_gap_blocks': 1
            }
        },
        
        # Cohort Rules
        {
            'rule_code': 'COHORT_CLINIC_TOGETHER',
            'rule_type': 'Hard',
            'description': 'Entire cohort (PGY1 + PGY2 + PGY3) together on clinic blocks',
            'severity': 'Critical',
            'parameters': {
                'category': 'COHORT',
                'clinic_codes': ['CLINIC'],
                'all_pgy_together': True
            }
        },
        {
            'rule_code': 'COHORT_ROTATION_ORDER',
            'rule_type': 'Hard',
            'description': 'Cohorts follow predefined rotation order from cohort_rotation_sequences',
            'severity': 'Critical',
            'parameters': {
                'category': 'COHORT',
                'use_sequence_table': True
            }
        },
        
        # PGY-1 Categorical Rules
        {
            'rule_code': 'PGY1_CAT_FLOOR_DAY',
            'rule_type': 'Hard',
            'description': 'PGY-1 Categorical: 9-11 floor day blocks (GMF, Tele, Tele3, Geri, ICU)',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [1],
                'applicable_track': ['CATEGORICAL'],
                'min_blocks': 9,
                'max_blocks': 11,
                'affected_codes': ['GMF', 'TELE', 'TELE3', 'GERI', 'ICU']
            }
        },
        {
            'rule_code': 'PGY1_CAT_FLOOR_NIGHT',
            'rule_type': 'Hard',
            'description': 'PGY-1 Categorical: 3-4 floor night blocks (GMFN, TeleN)',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [1],
                'applicable_track': ['CATEGORICAL'],
                'min_blocks': 3,
                'max_blocks': 4,
                'affected_codes': ['GMFN', 'TELEN']
            }
        },
        {
            'rule_code': 'PGY1_CAT_TELE',
            'rule_type': 'Hard',
            'description': 'PGY-1 Categorical: 3-4 Tele blocks',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [1],
                'applicable_track': ['CATEGORICAL'],
                'min_blocks': 3,
                'max_blocks': 4,
                'affected_codes': ['TELE']
            }
        },
        {
            'rule_code': 'PGY1_CAT_GMF',
            'rule_type': 'Hard',
            'description': 'PGY-1 Categorical: 3-4 GMF blocks',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [1],
                'applicable_track': ['CATEGORICAL'],
                'min_blocks': 3,
                'max_blocks': 4,
                'affected_codes': ['GMF']
            }
        },
        {
            'rule_code': 'PGY1_CAT_ICU',
            'rule_type': 'Hard',
            'description': 'PGY-1 Categorical: ~2 ICU blocks (days only, no ICU nights)',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [1],
                'applicable_track': ['CATEGORICAL'],
                'target_blocks': 2,
                'day_only': True,
                'affected_codes': ['ICU'],
                'forbidden_codes': ['ICUN']
            }
        },
        {
            'rule_code': 'PGY1_FORBIDDEN',
            'rule_type': 'Hard',
            'description': 'PGY-1 forbidden rotations: HOSP, CCU, Oncology, ED, CCM, Med/Rheum, Offsite',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_ELIGIBILITY',
                'applicable_pgy': [1],
                'forbidden_codes': ['HOSP', 'HOSPN', 'CCU', 'ONC', 'ED', 'CCM', 'MEDRHEUM', 'OFFSITE']
            }
        },
        {
            'rule_code': 'PGY1_CAT_ELECTIVES',
            'rule_type': 'Soft',
            'description': 'PGY-1 Categorical: 3-4 elective blocks',
            'severity': 'Major',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [1],
                'applicable_track': ['CATEGORICAL'],
                'min_blocks': 3,
                'max_blocks': 4,
                'rotation_type': 'ELECTIVE'
            }
        },
        {
            'rule_code': 'PGY1_CAT_JEOPARDY',
            'rule_type': 'Hard',
            'description': 'PGY-1 Categorical: 2 Jeopardy blocks',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [1],
                'applicable_track': ['CATEGORICAL'],
                'target_blocks': 2,
                'affected_codes': ['JEOP', 'JEOPARDY']
            }
        },
        
        # PGY-1 Prelim Rules
        {
            'rule_code': 'PGY1_PRELIM_TELE',
            'rule_type': 'Hard',
            'description': 'PGY-1 Prelim: 4 Tele blocks',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [1],
                'applicable_track': ['PRELIM'],
                'target_blocks': 4,
                'affected_codes': ['TELE']
            }
        },
        {
            'rule_code': 'PGY1_PRELIM_GMF',
            'rule_type': 'Hard',
            'description': 'PGY-1 Prelim: 4 GMF blocks',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [1],
                'applicable_track': ['PRELIM'],
                'target_blocks': 4,
                'affected_codes': ['GMF']
            }
        },
        {
            'rule_code': 'PGY1_PRELIM_NO_TELE3',
            'rule_type': 'Hard',
            'description': 'PGY-1 Prelim: No Tele3',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_ELIGIBILITY',
                'applicable_pgy': [1],
                'applicable_track': ['PRELIM'],
                'forbidden_codes': ['TELE3']
            }
        },
        {
            'rule_code': 'PGY1_PRELIM_ELECTIVES',
            'rule_type': 'Soft',
            'description': 'PGY-1 Prelim: 9-10 elective blocks',
            'severity': 'Major',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [1],
                'applicable_track': ['PRELIM'],
                'min_blocks': 9,
                'max_blocks': 10,
                'rotation_type': 'ELECTIVE'
            }
        },
        {
            'rule_code': 'PGY1_PRELIM_JEOPARDY',
            'rule_type': 'Hard',
            'description': 'PGY-1 Prelim: 4-5 Jeopardy blocks',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [1],
                'applicable_track': ['PRELIM'],
                'min_blocks': 4,
                'max_blocks': 5,
                'affected_codes': ['JEOP', 'JEOPARDY']
            }
        },
        
        # PGY-2 Rules
        {
            'rule_code': 'PGY2_FLOOR_DAY',
            'rule_type': 'Hard',
            'description': 'PGY-2: 7 floor day blocks (Tele, GMF, ICU)',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [2],
                'target_blocks': 7,
                'affected_codes': ['TELE', 'GMF', 'ICU']
            }
        },
        {
            'rule_code': 'PGY2_FLOOR_NIGHT',
            'rule_type': 'Hard',
            'description': 'PGY-2: 3 floor night blocks (TeleN, Tele3N, ICUN - 1 each)',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [2],
                'target_blocks': 3,
                'affected_codes': ['TELEN', 'TELE3N', 'ICUN'],
                'one_each': True
            }
        },
        {
            'rule_code': 'PGY2_ICU_DAY',
            'rule_type': 'Hard',
            'description': 'PGY-2: 2-3 ICU day blocks',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [2],
                'min_blocks': 2,
                'max_blocks': 3,
                'affected_codes': ['ICU']
            }
        },
        {
            'rule_code': 'PGY2_CCU_BLOCK1',
            'rule_type': 'Hard',
            'description': 'PGY-2: CCU mandatory at Block 1',
            'severity': 'Critical',
            'parameters': {
                'category': 'MANDATORY',
                'applicable_pgy': [2],
                'rotation_code': 'CCU',
                'mandatory_block': 1
            }
        },
        {
            'rule_code': 'PGY2_ONC_BLOCK4',
            'rule_type': 'Hard',
            'description': 'PGY-2: Oncology mandatory at Block 4',
            'severity': 'Critical',
            'parameters': {
                'category': 'MANDATORY',
                'applicable_pgy': [2],
                'rotation_code': 'ONC',
                'mandatory_block': 4
            }
        },
        {
            'rule_code': 'PGY2_OFFSITE_MANDATORY',
            'rule_type': 'Hard',
            'description': 'PGY-2: 1 Offsite elective mandatory',
            'severity': 'Critical',
            'parameters': {
                'category': 'MANDATORY',
                'applicable_pgy': [2],
                'rotation_code': 'OFFSITE',
                'target_blocks': 1
            }
        },
        {
            'rule_code': 'PGY2_CCM_MANDATORY',
            'rule_type': 'Hard',
            'description': 'PGY-2: 1 CCM elective mandatory',
            'severity': 'Critical',
            'parameters': {
                'category': 'MANDATORY',
                'applicable_pgy': [2],
                'rotation_code': 'CCM',
                'target_blocks': 1
            }
        },
        {
            'rule_code': 'PGY2_ELECTIVES',
            'rule_type': 'Soft',
            'description': 'PGY-2: ~5 elective blocks',
            'severity': 'Major',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [2],
                'target_blocks': 5,
                'rotation_type': 'ELECTIVE'
            }
        },
        {
            'rule_code': 'PGY2_JEOPARDY',
            'rule_type': 'Hard',
            'description': 'PGY-2: 2 Jeopardy blocks',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [2],
                'target_blocks': 2,
                'affected_codes': ['JEOP', 'JEOPARDY']
            }
        },
        
        # PGY-3 Rules
        {
            'rule_code': 'PGY3_FLOOR_DAY',
            'rule_type': 'Hard',
            'description': 'PGY-3: 3-4 floor day blocks (mostly HOSP + 1 Tele3)',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [3],
                'min_blocks': 3,
                'max_blocks': 4,
                'affected_codes': ['HOSP', 'TELE3']
            }
        },
        {
            'rule_code': 'PGY3_FLOOR_NIGHT',
            'rule_type': 'Hard',
            'description': 'PGY-3: 2-3 floor night blocks (1 TeleN, rest HOSPN)',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [3],
                'min_blocks': 2,
                'max_blocks': 3,
                'affected_codes': ['TELEN', 'HOSPN'],
                'telen_count': 1
            }
        },
        {
            'rule_code': 'PGY3_ICU',
            'rule_type': 'Hard',
            'description': 'PGY-3: 2-3 ICU blocks (ICUD + ICUN)',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [3],
                'min_blocks': 2,
                'max_blocks': 3,
                'affected_codes': ['ICUD', 'ICUN', 'ICU']
            }
        },
        {
            'rule_code': 'PGY3_CCU_BLOCK1',
            'rule_type': 'Hard',
            'description': 'PGY-3: CCU mandatory at Block 1',
            'severity': 'Critical',
            'parameters': {
                'category': 'MANDATORY',
                'applicable_pgy': [3],
                'rotation_code': 'CCU',
                'mandatory_block': 1
            }
        },
        {
            'rule_code': 'PGY3_MEDRHEUM',
            'rule_type': 'Hard',
            'description': 'PGY-3: 1 Med-Rheum block mandatory',
            'severity': 'Critical',
            'parameters': {
                'category': 'MANDATORY',
                'applicable_pgy': [3],
                'rotation_code': 'MEDRHEUM',
                'target_blocks': 1
            }
        },
        {
            'rule_code': 'PGY3_ED',
            'rule_type': 'Hard',
            'description': 'PGY-3: 2 ED blocks (2 PGY3 together per block)',
            'severity': 'Critical',
            'parameters': {
                'category': 'MANDATORY',
                'applicable_pgy': [3],
                'rotation_code': 'ED',
                'target_blocks': 2,
                'requires_pairing': True,
                'pairing_count': 2,
                'pairing_pgy': [3]
            }
        },
        {
            'rule_code': 'PGY3_ELECTIVES',
            'rule_type': 'Soft',
            'description': 'PGY-3: 6-7 elective blocks',
            'severity': 'Major',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [3],
                'min_blocks': 6,
                'max_blocks': 7,
                'rotation_type': 'ELECTIVE'
            }
        },
        {
            'rule_code': 'PGY3_JEOPARDY',
            'rule_type': 'Hard',
            'description': 'PGY-3: 2 Jeopardy blocks',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [3],
                'target_blocks': 2,
                'affected_codes': ['JEOP', 'JEOPARDY']
            }
        },
        
        # Chief Resident Rules
        {
            'rule_code': 'CHIEF_ELECTIVES',
            'rule_type': 'Hard',
            'description': 'Chiefs: Only 3 elective blocks',
            'severity': 'Critical',
            'parameters': {
                'category': 'PGY_QUANTITY',
                'applicable_pgy': [3],
                'applicable_role': ['CHIEF'],
                'target_blocks': 3,
                'rotation_type': 'ELECTIVE'
            }
        },
        {
            'rule_code': 'CHIEF_TTC',
            'rule_type': 'Hard',
            'description': 'Chiefs: 2 TTC (Transition to Chief) blocks',
            'severity': 'Critical',
            'parameters': {
                'category': 'MANDATORY',
                'applicable_pgy': [3],
                'applicable_role': ['CHIEF'],
                'rotation_code': 'TTC',
                'target_blocks': 2
            }
        },
        
        # Consecutive Block Rules
        {
            'rule_code': 'NO_CONSECUTIVE_ICU_NIGHT',
            'rule_type': 'Hard',
            'description': 'No consecutive ICU or Night blocks',
            'severity': 'Critical',
            'parameters': {
                'category': 'CONSECUTIVE',
                'max_consecutive': 1,
                'affected_codes': ['ICU', 'ICUN', 'HOSPN', 'TELEN', 'GMFN', 'TELE3N']
            }
        }
    ]

