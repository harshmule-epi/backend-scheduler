"""
Rotation Allocator
Allocates residents to rotations based on PGY eligibility, capacity, and rules.

The rotation allocator is responsible for:
1. Determining which rotation each resident should be assigned to
2. Respecting PGY eligibility rules
3. Enforcing rotation capacity limits
4. Applying PGY-specific quantitative rules (min/max blocks per PGY)
5. Handling mandatory rotations at fixed blocks
"""

import logging
from typing import Dict, Any, List, Optional, Tuple, Set
from collections import defaultdict
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class PGYBlockLimits:
    """Block limits for a specific PGY level on a rotation."""
    min_blocks: int = 0
    max_blocks: int = 26
    target_blocks: int = 0
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'PGYBlockLimits':
        return cls(
            min_blocks=data.get('min', 0),
            max_blocks=data.get('max', 26),
            target_blocks=data.get('target', data.get('min', 0))
        )


@dataclass
class RotationConfig:
    """Configuration for a rotation including PGY-specific rules."""
    rotation_id: str
    code: str
    name: str
    min_capacity: int = 0
    max_capacity: int = 999
    eligible_pgy: List[int] = field(default_factory=list)
    forbidden_pgy: List[int] = field(default_factory=list)
    is_elective: bool = False
    is_clinic: bool = False
    is_floor: bool = False
    shift_type: str = 'DAY'  # DAY or NIGHT
    rotation_category: str = 'INPATIENT'
    
    # PGY-specific limits
    pgy_limits: Dict[int, PGYBlockLimits] = field(default_factory=dict)
    
    # Mandatory settings
    is_mandatory: bool = False
    mandatory_block: Optional[int] = None
    mandatory_pgy: List[int] = field(default_factory=list)
    
    # Pairing settings
    requires_pairing: bool = False
    pairing_count: int = 1
    pairing_pgy: List[int] = field(default_factory=list)
    
    # Track eligibility
    track_eligibility: List[str] = field(default_factory=list)  # CATEGORICAL, PRELIM
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'RotationConfig':
        config = cls(
            rotation_id=str(data.get('rotation_id', '')),
            code=data.get('code', ''),
            name=data.get('name', ''),
            min_capacity=data.get('min_capacity', 0) or 0,
            max_capacity=data.get('max_capacity', 999) or 999,
            eligible_pgy=data.get('eligible_pgy', []) or [],
            forbidden_pgy=data.get('forbidden_pgy', []) or [],
            is_elective=data.get('is_elective', False),
            is_clinic=data.get('is_clinic', False),
            is_floor=data.get('is_floor', False),
            shift_type=data.get('shift_type', 'DAY') or 'DAY',
            rotation_category=data.get('rotation_category', 'INPATIENT') or 'INPATIENT',
            is_mandatory=data.get('is_mandatory', False),
            mandatory_block=data.get('mandatory_block'),
            mandatory_pgy=data.get('mandatory_pgy', []) or [],
            requires_pairing=data.get('requires_pairing', False),
            pairing_count=data.get('pairing_count', 1) or 1,
            pairing_pgy=data.get('pairing_pgy', []) or [],
            track_eligibility=data.get('track_eligibility', []) or []
        )
        
        # Parse PGY block limits
        pgy_limits_data = data.get('pgy_block_limits', {}) or {}
        for pgy_key, limits in pgy_limits_data.items():
            try:
                pgy_level = int(pgy_key.replace('pgy', ''))
                config.pgy_limits[pgy_level] = PGYBlockLimits.from_dict(limits)
            except (ValueError, TypeError):
                continue
        
        return config
    
    def is_pgy_eligible(self, pgy_level: int) -> bool:
        """Check if a PGY level is eligible for this rotation."""
        # Check forbidden list first
        if pgy_level in self.forbidden_pgy:
            return False
        
        # If eligible_pgy is empty, all PGY levels are eligible
        if not self.eligible_pgy:
            return True
        
        return pgy_level in self.eligible_pgy
    
    def is_track_eligible(self, track: str) -> bool:
        """Check if a track is eligible for this rotation."""
        if not self.track_eligibility:
            return True  # All tracks eligible if not specified
        return track.upper() in [t.upper() for t in self.track_eligibility]
    
    def get_pgy_limits(self, pgy_level: int) -> PGYBlockLimits:
        """Get block limits for a specific PGY level."""
        return self.pgy_limits.get(pgy_level, PGYBlockLimits())


class RotationAllocator:
    """
    Allocates residents to rotations based on rules and constraints.
    
    Allocation strategy:
    1. Process mandatory rotations first (fixed block assignments)
    2. Process clinic blocks (entire cohort together)
    3. Process floor rotations by PGY eligibility
    4. Process electives based on preferences and availability
    5. Handle night rotations separately
    """
    
    def __init__(self, rotations: List[Dict], residents: List[Dict], blocks: List[Dict], rules: List[Dict] = None):
        self.rotations = rotations
        self.residents = residents
        self.blocks = blocks
        self.rules = rules or []
        
        # Indexed data
        self.rotation_configs: Dict[str, RotationConfig] = {}  # rotation_id -> config
        self.rotations_by_code: Dict[str, RotationConfig] = {}  # code -> config
        self.residents_by_id: Dict[str, Dict] = {}
        self.blocks_by_number: Dict[int, Dict] = {}
        
        # Allocation tracking
        self.allocation_counts: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))  # resident_id -> rotation_code -> count
        self.block_assignments: Dict[str, Dict[int, str]] = defaultdict(dict)  # resident_id -> block_number -> rotation_code
        
        self._index_data()
    
    def _index_data(self):
        """Index input data for efficient lookup."""
        for rotation in self.rotations:
            config = RotationConfig.from_dict(rotation)
            self.rotation_configs[config.rotation_id] = config
            self.rotations_by_code[config.code] = config
        
        for resident in self.residents:
            self.residents_by_id[str(resident.get('resident_id', ''))] = resident
        
        for block in self.blocks:
            self.blocks_by_number[block.get('block_number', 0)] = block
        
        logger.info(f"RotationAllocator indexed: {len(self.rotation_configs)} rotations, "
                   f"{len(self.residents_by_id)} residents, {len(self.blocks_by_number)} blocks")
    
    def get_eligible_rotations(self, resident: Dict, block_number: int, exclude_codes: Set[str] = None) -> List[RotationConfig]:
        """
        Get list of rotations a resident is eligible for at a specific block.
        
        Considers:
        - PGY eligibility
        - Track eligibility
        - Rotation capacity
        - Block limits already used
        """
        pgy_level = resident.get('pgy_level', 1)
        track = resident.get('track', 'CATEGORICAL')
        resident_id = str(resident.get('resident_id', ''))
        exclude_codes = exclude_codes or set()
        
        eligible = []
        
        for rotation_id, config in self.rotation_configs.items():
            # Skip excluded codes
            if config.code in exclude_codes:
                continue
            
            # Check PGY eligibility
            if not config.is_pgy_eligible(pgy_level):
                continue
            
            # Check track eligibility
            if not config.is_track_eligible(track):
                continue
            
            # Check if resident has reached max blocks for this rotation
            current_count = self.allocation_counts[resident_id][config.code]
            pgy_limits = config.get_pgy_limits(pgy_level)
            if current_count >= pgy_limits.max_blocks:
                continue
            
            eligible.append(config)
        
        return eligible
    
    def get_mandatory_rotations(self, pgy_level: int) -> List[Tuple[RotationConfig, int]]:
        """
        Get mandatory rotations for a PGY level with their fixed blocks.
        
        Returns:
            List of (rotation_config, block_number) tuples
        """
        mandatory = []
        
        for config in self.rotation_configs.values():
            if config.is_mandatory and pgy_level in config.mandatory_pgy:
                if config.mandatory_block:
                    mandatory.append((config, config.mandatory_block))
        
        return mandatory
    
    def get_floor_rotations(self, pgy_level: int, shift_type: str = 'DAY') -> List[RotationConfig]:
        """Get floor rotations eligible for a PGY level."""
        return [
            config for config in self.rotation_configs.values()
            if config.is_floor 
            and config.is_pgy_eligible(pgy_level)
            and config.shift_type == shift_type
        ]
    
    def get_night_rotations(self, pgy_level: int) -> List[RotationConfig]:
        """Get night rotations eligible for a PGY level."""
        return [
            config for config in self.rotation_configs.values()
            if config.shift_type == 'NIGHT'
            and config.is_pgy_eligible(pgy_level)
        ]
    
    def get_elective_rotations(self, pgy_level: int) -> List[RotationConfig]:
        """Get elective rotations eligible for a PGY level."""
        return [
            config for config in self.rotation_configs.values()
            if config.is_elective
            and config.is_pgy_eligible(pgy_level)
        ]
    
    def check_capacity_available(self, rotation_code: str, block_number: int, current_assignments: Dict[str, Dict[int, str]]) -> bool:
        """
        Check if there's capacity available for a rotation at a specific block.
        
        Args:
            rotation_code: Rotation code to check
            block_number: Block number
            current_assignments: Current assignments (resident_id -> block_number -> rotation_code)
        """
        config = self.rotations_by_code.get(rotation_code)
        if not config:
            return True  # Unknown rotation, allow
        
        # Count current assignments to this rotation at this block
        count = sum(
            1 for r_id, blocks in current_assignments.items()
            if blocks.get(block_number) == rotation_code
        )
        
        return count < config.max_capacity
    
    def get_block_count(self, resident_id: str, rotation_code: str) -> int:
        """Get current block count for a resident on a rotation."""
        return self.allocation_counts[resident_id][rotation_code]
    
    def record_assignment(self, resident_id: str, block_number: int, rotation_code: str):
        """Record an assignment for tracking purposes."""
        self.allocation_counts[resident_id][rotation_code] += 1
        self.block_assignments[resident_id][block_number] = rotation_code
    
    def get_pgy_block_requirements(self, pgy_level: int, track: str = 'CATEGORICAL') -> Dict[str, Dict[str, int]]:
        """
        Get block requirements for a specific PGY level and track.
        
        Returns:
            Dict mapping rotation_code -> {'min': x, 'max': y, 'target': z}
        """
        requirements = {}
        
        for config in self.rotation_configs.values():
            if not config.is_pgy_eligible(pgy_level):
                continue
            if not config.is_track_eligible(track):
                continue
            
            limits = config.get_pgy_limits(pgy_level)
            if limits.min_blocks > 0 or limits.max_blocks < 26:
                requirements[config.code] = {
                    'min': limits.min_blocks,
                    'max': limits.max_blocks,
                    'target': limits.target_blocks
                }
        
        return requirements
    
    def validate_assignment(self, resident: Dict, block_number: int, rotation_code: str) -> Tuple[bool, List[str]]:
        """
        Validate a proposed assignment.
        
        Returns:
            Tuple of (is_valid, list_of_violations)
        """
        violations = []
        resident_id = str(resident.get('resident_id', ''))
        pgy_level = resident.get('pgy_level', 1)
        track = resident.get('track', 'CATEGORICAL')
        
        config = self.rotations_by_code.get(rotation_code)
        if not config:
            violations.append(f"Unknown rotation code: {rotation_code}")
            return False, violations
        
        # Check PGY eligibility
        if not config.is_pgy_eligible(pgy_level):
            violations.append(f"PGY{pgy_level} not eligible for {rotation_code}")
        
        # Check track eligibility
        if not config.is_track_eligible(track):
            violations.append(f"Track {track} not eligible for {rotation_code}")
        
        # Check block limits
        current_count = self.allocation_counts[resident_id][rotation_code]
        limits = config.get_pgy_limits(pgy_level)
        if current_count >= limits.max_blocks:
            violations.append(f"Resident has reached max blocks ({limits.max_blocks}) for {rotation_code}")
        
        return len(violations) == 0, violations
    
    def get_allocation_summary(self, resident_id: str) -> Dict[str, Any]:
        """Get allocation summary for a resident."""
        resident = self.residents_by_id.get(resident_id, {})
        pgy_level = resident.get('pgy_level', 1)
        
        summary = {
            'resident_id': resident_id,
            'pgy_level': pgy_level,
            'total_blocks_assigned': sum(self.allocation_counts[resident_id].values()),
            'rotation_counts': dict(self.allocation_counts[resident_id]),
            'block_assignments': dict(self.block_assignments[resident_id])
        }
        
        # Check against requirements
        requirements = self.get_pgy_block_requirements(pgy_level, resident.get('track', 'CATEGORICAL'))
        violations = []
        
        for rot_code, req in requirements.items():
            count = self.allocation_counts[resident_id][rot_code]
            if count < req['min']:
                violations.append(f"{rot_code}: {count} blocks (min: {req['min']})")
            elif count > req['max']:
                violations.append(f"{rot_code}: {count} blocks (max: {req['max']})")
        
        summary['violations'] = violations
        summary['is_valid'] = len(violations) == 0
        
        return summary


def build_pgy_rules_from_client_spec() -> Dict[int, Dict[str, Any]]:
    """
    Build PGY-specific rules based on client specification.
    
    This is a reference implementation showing the rules from the client's PDF.
    In production, these should be loaded from the database rules table.
    """
    return {
        # PGY-1 Categorical
        1: {
            'track': 'CATEGORICAL',
            'floor_day': {'min': 9, 'max': 11, 'rotations': ['GMF', 'TELE', 'TELE3', 'GERI', 'ICU']},
            'floor_night': {'min': 3, 'max': 4, 'rotations': ['GMFN', 'TELEN']},
            'tele': {'min': 3, 'max': 4},
            'gmf': {'min': 3, 'max': 4},
            'tele3': {'count': 1, 'conditional': 'if only 3 TELE + 3 GMF, add 2 TELE3'},
            'icu': {'count': 2, 'day_only': True, 'no_night': True},
            'forbidden': ['HOSP', 'HOSPN', 'CCU', 'ONC', 'ED', 'CCM', 'MEDRHEUM', 'OFFSITE'],
            'electives': {'min': 3, 'max': 4},
            'jeopardy': {'count': 2}
        },
        # PGY-1 Prelim
        '1_PRELIM': {
            'track': 'PRELIM',
            'tele': {'count': 4},
            'gmf': {'count': 4},
            'tele3': {'count': 0},  # No Tele3
            'geri': {'count': 1},
            'icu': {'count': 2, 'day_only': True, 'no_night': True},
            'forbidden': ['HOSP', 'HOSPN', 'CCU', 'ED', 'CCM', 'MEDRHEUM', 'OFFSITE'],
            'electives': {'min': 9, 'max': 10},
            'jeopardy': {'min': 4, 'max': 5}
        },
        # PGY-2
        2: {
            'floor_day': {'count': 7, 'rotations': ['TELE', 'GMF', 'ICU']},
            'floor_night': {'count': 3, 'rotations': ['TELEN', 'TELE3N', 'ICUN'], 'one_each': True},
            'icu_day': {'min': 2, 'max': 3},
            'mandatory': [
                {'rotation': 'CCU', 'block': 1},
                {'rotation': 'ONC', 'block': 4},
                {'rotation': 'OFFSITE', 'count': 1, 'type': 'elective'},
                {'rotation': 'CCM', 'count': 1, 'type': 'elective'}
            ],
            'electives': {'count': 5},
            'jeopardy': {'count': 2}
        },
        # PGY-3
        3: {
            'floor_day': {'min': 3, 'max': 4, 'rotations': ['HOSP', 'TELE3']},
            'floor_night': {'min': 2, 'max': 3, 'rotations': ['TELEN', 'HOSPN'], 'telen_count': 1},
            'icu': {'min': 2, 'max': 3, 'rotations': ['ICUD', 'ICUN']},
            'mandatory': [
                {'rotation': 'CCU', 'block': 1},
                {'rotation': 'MEDRHEUM', 'count': 1},
                {'rotation': 'ED', 'count': 2, 'pairing': 2, 'pgy': 3}  # 2 PGY3 together per block
            ],
            'electives': {'min': 6, 'max': 7},
            'jeopardy': {'count': 2},
            'chief': {
                'electives': {'count': 3},
                'ttc': {'count': 2},  # Transition to Chief
                'last_month': 'chief_duties_only'
            }
        }
    }

