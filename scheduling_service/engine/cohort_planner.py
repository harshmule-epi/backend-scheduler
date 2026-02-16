"""
Cohort Planner
Plans schedule generation based on cohort rotation sequences.

The cohort planner is responsible for:
1. Loading cohort rotation sequences from the database
2. Determining block TYPE for each cohort (CLINIC, NIGHT/ELEC, ROTATION)
3. Mapping block types to eligible rotations
4. Ensuring clinic blocks are cohort-wide (entire cohort together)
"""

import logging
from typing import Dict, Any, List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from collections import defaultdict

from models import CohortRotationSequence, Resident, Rotation, Block
from scheduling_service.utils.schema import set_tenant_schema_context

logger = logging.getLogger(__name__)


# Block type to rotation category mapping
BLOCK_TYPE_ROTATION_MAP = {
    'CLINIC': ['CLINIC'],  # Entire cohort on CLINIC
    'NIGHT/ELEC': ['NIGHTS', 'NIGHT', 'ELECTIVE', 'JEOP', 'JEOPARDY'],  # Night shifts, electives, jeopardy
    'ROTATION': ['FLOOR', 'ICU', 'INPATIENT', 'MEDICINE'],  # Floor rotations (GMF, TELE, ICU, etc.)
}


class CohortPlanner:
    """
    Plans cohort-based scheduling.
    
    Key concepts:
    - 4 cohorts (A, B, C, D) follow the same rotation pattern, shifted by block
    - Block types: CLINIC, NIGHT/ELEC, ROTATION
    - CLINIC blocks: entire cohort (PGY1 + PGY2 + PGY3) together on CLINIC rotation
    - NIGHT/ELEC blocks: residents assigned to night shifts or electives
    - ROTATION blocks: residents assigned to floor rotations (GMF, TELE, ICU, etc.)
    """
    
    def __init__(self, db: AsyncSession, tenant_id: int, department_id: int, academic_year: str):
        self.db = db
        self.tenant_id = tenant_id
        self.department_id = department_id
        self.academic_year = academic_year
        
        # Loaded data
        self.cohort_sequences: Dict[str, Dict[int, Dict]] = {}  # cohort -> block_number -> sequence_data
        self.residents_by_cohort: Dict[str, List[Dict]] = defaultdict(list)  # cohort -> [residents]
        self.residents_by_pgy: Dict[int, List[Dict]] = defaultdict(list)  # pgy_level -> [residents]
        self.rotations_by_code: Dict[str, Dict] = {}  # rotation_code -> rotation_data
        self.rotations_by_category: Dict[str, List[Dict]] = defaultdict(list)  # category -> [rotations]
        self.blocks_by_number: Dict[int, Dict] = {}  # block_number -> block_data
        
        # Clinic blocks per cohort
        self.clinic_blocks_by_cohort: Dict[str, List[int]] = defaultdict(list)
        self.all_clinic_blocks: List[int] = []
    
    async def initialize(self, residents: List[Dict], rotations: List[Dict], blocks: List[Dict]):
        """
        Initialize the cohort planner with resident, rotation, and block data.
        Load cohort sequences from database.
        """
        await set_tenant_schema_context(self.db, self.tenant_id)
        
        # Index residents by cohort and PGY
        for resident in residents:
            cohort = resident.get('cohort', 'A')
            pgy = resident.get('pgy_level', 1)
            self.residents_by_cohort[cohort].append(resident)
            self.residents_by_pgy[pgy].append(resident)
        
        # Index rotations by code and category
        for rotation in rotations:
            code = rotation.get('code', '')
            self.rotations_by_code[code] = rotation
            
            # Categorize rotation
            category = rotation.get('rotation_category', 'FLOOR')
            self.rotations_by_category[category].append(rotation)
            
            # Also categorize by flags
            if rotation.get('is_clinic'):
                self.rotations_by_category['CLINIC'].append(rotation)
            if rotation.get('is_floor'):
                self.rotations_by_category['FLOOR'].append(rotation)
            if rotation.get('shift_type') == 'Night':
                self.rotations_by_category['NIGHT'].append(rotation)
        
        # Index blocks by number
        for block in blocks:
            self.blocks_by_number[block.get('block_number', 0)] = block
        
        # Load cohort sequences from database
        await self._load_cohort_sequences()
        
        # If no sequences in DB, generate default pattern
        if not self.cohort_sequences:
            logger.warning("No cohort sequences found in database, generating default pattern")
            self._generate_default_sequences()
        
        # Identify clinic blocks per cohort
        self._identify_clinic_blocks()
        
        logger.info(f"CohortPlanner initialized: {len(self.residents_by_cohort)} cohorts, "
                   f"{len(self.rotations_by_code)} rotations, {len(self.blocks_by_number)} blocks")
        logger.info(f"Clinic blocks by cohort: {dict(self.clinic_blocks_by_cohort)}")
    
    async def _load_cohort_sequences(self):
        """Load cohort rotation sequences from database."""
        try:
            stmt = select(CohortRotationSequence).filter(
                CohortRotationSequence.tenant_id == self.tenant_id,
                CohortRotationSequence.department_id == self.department_id,
                CohortRotationSequence.academic_year == self.academic_year
            ).order_by(CohortRotationSequence.cohort, CohortRotationSequence.block_number)
            
            result = await self.db.execute(stmt)
            sequences = result.scalars().all()
            
            for seq in sequences:
                cohort = seq.cohort
                block_num = seq.block_number
                
                if cohort not in self.cohort_sequences:
                    self.cohort_sequences[cohort] = {}
                
                self.cohort_sequences[cohort][block_num] = {
                    'rotation_type': seq.rotation_type,  # CLINIC, NIGHT/ELEC, ROTATION
                    'is_clinic_block': seq.is_clinic_block
                }
            
            logger.info(f"Loaded {len(sequences)} cohort sequences from database")
            
        except Exception as e:
            logger.error(f"Error loading cohort sequences: {str(e)}")
            self.cohort_sequences = {}
    
    def _generate_default_sequences(self):
        """
        Generate default cohort sequences based on observed pattern.
        
        Pattern (repeating every 4 blocks):
        - Cohort A: ROTATION, ROTATION, NIGHT/ELEC, CLINIC
        - Cohort B: ROTATION, ROTATION, CLINIC, NIGHT/ELEC
        - Cohort C: NIGHT/ELEC, CLINIC, ROTATION, ROTATION
        - Cohort D: CLINIC, NIGHT/ELEC, ROTATION, ROTATION
        """
        patterns = {
            'A': ['ROTATION', 'ROTATION', 'NIGHT/ELEC', 'CLINIC'],
            'B': ['ROTATION', 'ROTATION', 'CLINIC', 'NIGHT/ELEC'],
            'C': ['NIGHT/ELEC', 'CLINIC', 'ROTATION', 'ROTATION'],
            'D': ['CLINIC', 'NIGHT/ELEC', 'ROTATION', 'ROTATION'],
        }
        
        for cohort, pattern in patterns.items():
            self.cohort_sequences[cohort] = {}
            
            for block_num in range(1, 27):  # Blocks 1-26
                # Get position in 4-block cycle (0-3)
                cycle_position = (block_num - 1) % 4
                rotation_type = pattern[cycle_position]
                
                self.cohort_sequences[cohort][block_num] = {
                    'rotation_type': rotation_type,
                    'is_clinic_block': rotation_type == 'CLINIC'
                }
        
        logger.info(f"Generated default cohort sequences for {len(patterns)} cohorts")
    
    def _identify_clinic_blocks(self):
        """Identify which blocks are clinic blocks for each cohort."""
        self.clinic_blocks_by_cohort = defaultdict(list)
        self.all_clinic_blocks = []
        
        for cohort, sequences in self.cohort_sequences.items():
            for block_num, seq_data in sequences.items():
                if seq_data.get('is_clinic_block') or seq_data.get('rotation_type') == 'CLINIC':
                    self.clinic_blocks_by_cohort[cohort].append(block_num)
                    if block_num not in self.all_clinic_blocks:
                        self.all_clinic_blocks.append(block_num)
        
        # Sort all lists
        for cohort in self.clinic_blocks_by_cohort:
            self.clinic_blocks_by_cohort[cohort].sort()
        self.all_clinic_blocks.sort()
    
    def get_block_type(self, cohort: str, block_number: int) -> Optional[str]:
        """Get the block type (CLINIC, NIGHT/ELEC, ROTATION) for a cohort at a specific block."""
        if cohort in self.cohort_sequences and block_number in self.cohort_sequences[cohort]:
            return self.cohort_sequences[cohort][block_number].get('rotation_type')
        return None
    
    def get_cohort_sequence_data(self, cohort: str, block_number: int) -> Optional[Dict]:
        """Get full sequence data for a cohort at a specific block."""
        if cohort in self.cohort_sequences and block_number in self.cohort_sequences[cohort]:
            return self.cohort_sequences[cohort][block_number]
        return None
    
    def is_clinic_block_for_cohort(self, cohort: str, block_number: int) -> bool:
        """Check if a block is a clinic block for a specific cohort."""
        return block_number in self.clinic_blocks_by_cohort.get(cohort, [])
    
    def get_clinic_blocks_for_cohort(self, cohort: str) -> List[int]:
        """Get list of clinic block numbers for a specific cohort."""
        return self.clinic_blocks_by_cohort.get(cohort, []).copy()
    
    def get_all_clinic_blocks(self) -> List[int]:
        """Get list of all block numbers that are clinic for any cohort."""
        return self.all_clinic_blocks.copy()
    
    def get_residents_in_cohort(self, cohort: str) -> List[Dict]:
        """Get all residents in a specific cohort."""
        return self.residents_by_cohort.get(cohort, [])
    
    def get_residents_by_pgy(self, pgy_level: int) -> List[Dict]:
        """Get all residents at a specific PGY level."""
        return self.residents_by_pgy.get(pgy_level, [])
    
    def get_cohorts(self) -> List[str]:
        """Get list of all cohorts."""
        return list(self.cohort_sequences.keys())
    
    def get_eligible_rotations_for_block_type(self, block_type: str) -> List[Dict]:
        """
        Get rotations eligible for a given block type.
        
        Args:
            block_type: 'CLINIC', 'NIGHT/ELEC', or 'ROTATION'
        
        Returns:
            List of rotation dicts
        """
        if block_type == 'CLINIC':
            # Only CLINIC rotation
            clinic_rot = self.rotations_by_code.get('CLINIC')
            return [clinic_rot] if clinic_rot else []
        
        elif block_type == 'NIGHT/ELEC':
            # Night shifts and electives
            eligible = []
            for rot in self.rotations_by_code.values():
                code = rot.get('code', '')
                category = rot.get('rotation_category', '')
                shift_type = rot.get('shift_type', '')
                
                # Include if: night shift, elective, jeopardy, or has NIGHT/ELEC category
                if (shift_type == 'Night' or 
                    category in ['ELECTIVE', 'JEOPARDY', 'NIGHT'] or
                    'NIGHT' in code.upper() or
                    code in ['JEOP', 'JEOPARDY', 'OFFSITE', 'VACAY', 'VAC']):
                    eligible.append(rot)
            return eligible
        
        elif block_type == 'ROTATION':
            # Floor rotations (GMF, TELE, ICU, etc.)
            eligible = []
            for rot in self.rotations_by_code.values():
                code = rot.get('code', '')
                category = rot.get('rotation_category', '')
                is_floor = rot.get('is_floor', False)
                
                # Include floor rotations, ICU, medicine rotations
                if (is_floor or 
                    category in ['FLOOR', 'ICU', 'INPATIENT', 'MEDICINE'] or
                    code in ['GMF', 'TELE', 'ICU', 'HOSP', 'CCM', 'CARDS', 'RENAL', 
                             'NEURO', 'PULM', 'GI', 'ENDO', 'ID', 'ONC', 'HO', 
                             'GERI', 'MEDRHEUM', 'HOSPN', 'TELEN', 'GMFN']):
                    eligible.append(rot)
            return eligible
        
        return []
    
    def plan_cohort_assignments(self) -> Dict[str, Dict[int, Dict[str, Any]]]:
        """
        Plan assignments based on cohort sequences.
        
        Returns:
            Dict mapping cohort -> block_number -> {
                'block_type': str (CLINIC, NIGHT/ELEC, ROTATION),
                'is_clinic': bool,
                'eligible_rotations': List[Dict],
                'residents': List[Dict],
                'pgy_breakdown': Dict[int, List[Dict]]
            }
        """
        plan = {}
        
        for cohort in self.get_cohorts():
            plan[cohort] = {}
            cohort_residents = self.get_residents_in_cohort(cohort)
            
            # Group cohort residents by PGY
            pgy_breakdown = defaultdict(list)
            for resident in cohort_residents:
                pgy = resident.get('pgy_level', 1)
                pgy_breakdown[pgy].append(resident)
            
            for block_num in sorted(self.blocks_by_number.keys()):
                seq_data = self.get_cohort_sequence_data(cohort, block_num)
                
                if seq_data:
                    block_type = seq_data.get('rotation_type', 'ROTATION')
                    eligible_rotations = self.get_eligible_rotations_for_block_type(block_type)
                    
                    plan[cohort][block_num] = {
                        'block_type': block_type,
                        'is_clinic': block_type == 'CLINIC',
                        'eligible_rotations': eligible_rotations,
                        'residents': cohort_residents,
                        'pgy_breakdown': dict(pgy_breakdown)
                    }
                else:
                    # No sequence defined - default to ROTATION
                    plan[cohort][block_num] = {
                        'block_type': 'ROTATION',
                        'is_clinic': False,
                        'eligible_rotations': self.get_eligible_rotations_for_block_type('ROTATION'),
                        'residents': cohort_residents,
                        'pgy_breakdown': dict(pgy_breakdown)
                    }
        
        return plan
    
    def get_vacation_eligible_blocks(self, cohort: str) -> Tuple[List[int], List[int]]:
        """
        Get vacation-eligible blocks for a cohort.
        
        Rules:
        - 2 vacation blocks per resident
        - 1 in first 13 blocks, 1 in last 13 blocks
        - Cannot be clinic blocks for this cohort
        - Cannot be consecutive
        
        Returns:
            Tuple of (first_half_eligible, second_half_eligible) block numbers
        """
        clinic_blocks = set(self.get_clinic_blocks_for_cohort(cohort))
        first_half = []
        second_half = []
        
        for block_num in range(1, 27):
            # Skip clinic blocks for this cohort
            if block_num in clinic_blocks:
                continue
            
            if block_num <= 13:
                first_half.append(block_num)
            else:
                second_half.append(block_num)
        
        return first_half, second_half
    
    def validate_vacation_placement(self, resident: Dict, vacation_blocks: List[int]) -> Tuple[bool, List[str]]:
        """
        Validate vacation block placement for a resident.
        
        Rules:
        - Must have exactly 2 vacation blocks
        - 1 in first 13 blocks, 1 in last 13 blocks
        - Cannot be clinic blocks for resident's cohort
        - Cannot be consecutive
        
        Returns:
            Tuple of (is_valid, list_of_violations)
        """
        violations = []
        cohort = resident.get('cohort', 'A')
        clinic_blocks = set(self.get_clinic_blocks_for_cohort(cohort))
        
        if len(vacation_blocks) != 2:
            violations.append(f"Must have exactly 2 vacation blocks, got {len(vacation_blocks)}")
        
        if len(vacation_blocks) >= 1:
            first_half_count = sum(1 for b in vacation_blocks if b <= 13)
            second_half_count = sum(1 for b in vacation_blocks if b > 13)
            
            if first_half_count != 1:
                violations.append(f"Must have 1 vacation in first 13 blocks, got {first_half_count}")
            if second_half_count != 1:
                violations.append(f"Must have 1 vacation in last 13 blocks, got {second_half_count}")
        
        # Check for clinic blocks
        for block_num in vacation_blocks:
            if block_num in clinic_blocks:
                violations.append(f"Vacation cannot be on clinic block {block_num} for cohort {cohort}")
        
        # Check for consecutive blocks
        sorted_blocks = sorted(vacation_blocks)
        for i in range(len(sorted_blocks) - 1):
            if sorted_blocks[i + 1] - sorted_blocks[i] == 1:
                violations.append(f"Vacation blocks {sorted_blocks[i]} and {sorted_blocks[i+1]} are consecutive")
        
        return len(violations) == 0, violations


class CohortSequenceLoader:
    """
    Utility class to load/save cohort rotation sequences.
    Can be used to import sequences from Excel or other sources.
    """
    
    @staticmethod
    async def save_sequences(
        db: AsyncSession,
        tenant_id: int,
        department_id: int,
        academic_year: str,
        sequences: List[Dict]
    ) -> int:
        """
        Save cohort rotation sequences to database.
        
        Args:
            sequences: List of dicts with keys:
                - cohort: str (A, B, C, D)
                - block_number: int (1-26)
                - rotation_type: str (CLINIC, NIGHT/ELEC, ROTATION)
                - is_clinic_block: bool
        
        Returns:
            Number of sequences saved
        """
        await set_tenant_schema_context(db, tenant_id)
        
        saved_count = 0
        for seq_data in sequences:
            seq = CohortRotationSequence(
                tenant_id=tenant_id,
                department_id=department_id,
                academic_year=academic_year,
                cohort=seq_data['cohort'],
                block_number=seq_data['block_number'],
                rotation_type=seq_data.get('rotation_type', 'ROTATION'),
                is_clinic_block=seq_data.get('is_clinic_block', False),
                notes=seq_data.get('notes')
            )
            db.add(seq)
            saved_count += 1
        
        await db.commit()
        logger.info(f"Saved {saved_count} cohort rotation sequences")
        return saved_count
    
    @staticmethod
    async def delete_sequences(
        db: AsyncSession,
        tenant_id: int,
        department_id: int,
        academic_year: str
    ) -> int:
        """Delete all cohort sequences for a given academic year."""
        from sqlalchemy import delete
        
        await set_tenant_schema_context(db, tenant_id)
        
        stmt = delete(CohortRotationSequence).where(
            and_(
                CohortRotationSequence.tenant_id == tenant_id,
                CohortRotationSequence.department_id == department_id,
                CohortRotationSequence.academic_year == academic_year
            )
        )
        
        result = await db.execute(stmt)
        await db.commit()
        
        deleted_count = result.rowcount
        logger.info(f"Deleted {deleted_count} cohort rotation sequences")
        return deleted_count
