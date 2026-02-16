"""
Fairness Score Calculator
Calculates fairness score including preference satisfaction.
"""

import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)


def calculate_fairness_score(
    objective_value: float,
    assignments: List[Dict],
    preferences: Dict[str, Dict[str, Any]],
    residents: List[Dict],
    rotations: List[Dict],
    blocks: List[Dict],
    violations: List[Dict],
    hard_penalty: float = 100.0,
    soft_penalty: float = 10.0
) -> Dict[str, Any]:
    """
    Calculate comprehensive fairness score including preference satisfaction.
    
    Args:
        objective_value: Raw objective value from solver
        assignments: List of assignments from solution
        preferences: Preferences dictionary (supports both old and new format)
        residents: List of residents
        rotations: List of rotations
        blocks: List of blocks
        violations: List of violations
        hard_penalty: Penalty per hard violation
        soft_penalty: Penalty per soft violation
    
    Returns:
        Dictionary with:
        - fairness_score: Final calculated fairness score
        - base_fairness: Base fairness from objective
        - preference_satisfaction_score: Preference satisfaction component
        - preference_satisfaction_pct: Percentage of preferences satisfied
        - violation_penalties: Total penalties from violations
    """
    # Base fairness from objective value
    base_fairness = objective_value
    
    # Calculate preference satisfaction
    preference_result = calculate_preference_satisfaction(
        assignments, preferences, residents, rotations, blocks
    )
    preference_satisfaction_score = preference_result['satisfaction_score']
    preference_satisfaction_pct = preference_result['satisfaction_pct']
    
    # Calculate violation penalties
    hard_violations = [v for v in violations if v.get('severity') == 'Critical']
    soft_violations = [v for v in violations if v.get('severity') in ['Major', 'Minor']]
    
    hard_penalty_total = len(hard_violations) * hard_penalty
    soft_penalty_total = len(soft_violations) * soft_penalty
    violation_penalties = hard_penalty_total + soft_penalty_total
    
    # Final fairness score
    fairness_score = (
        base_fairness
        - violation_penalties
        + preference_satisfaction_score
    )
    
    logger.info(
        f"Fairness calculation: base={base_fairness:.2f}, "
        f"preference_satisfaction={preference_satisfaction_score:.2f} ({preference_satisfaction_pct:.1f}%), "
        f"violation_penalties={violation_penalties:.2f}, "
        f"final={fairness_score:.2f}"
    )
    
    return {
        'fairness_score': fairness_score,
        'base_fairness': base_fairness,
        'preference_satisfaction_score': preference_satisfaction_score,
        'preference_satisfaction_pct': preference_satisfaction_pct,
        'violation_penalties': violation_penalties,
        'hard_violations_count': len(hard_violations),
        'soft_violations_count': len(soft_violations)
    }


def calculate_preference_satisfaction(
    assignments: List[Dict],
    preferences: Dict[str, Dict[str, Any]],
    residents: List[Dict],
    rotations: List[Dict],
    blocks: List[Dict]
) -> Dict[str, Any]:
    """
    Calculate preference satisfaction from actual assignments.
    Supports both old format (rotation_id with rank/weight) and new format (rotation_code with preference_value).
    
    Returns:
        Dictionary with:
        - satisfaction_score: Normalized preference satisfaction score (0-100)
        - satisfaction_pct: Percentage of preferences satisfied (0-100)
        - total_preferences: Total number of preferences
        - satisfied_preferences: Number of satisfied preferences
        - max_possible_score: Maximum possible preference score
    """
    # Create lookup maps
    rotation_code_to_id = {r["code"]: r["rotation_id"] for r in rotations}
    rotation_id_to_code = {r["rotation_id"]: r["code"] for r in rotations}
    
    # Create assignment lookup: (resident_id, block_id, rotation_id) -> True
    assignment_set = set()
    for assignment in assignments:
        key = (
            str(assignment['resident_id']),
            str(assignment['block_id']),
            str(assignment['rotation_id'])
        )
        assignment_set.add(key)
    
    # Track satisfaction
    total_preferences = 0
    satisfied_preferences = 0
    total_satisfaction_value = 0
    max_possible_score = 0
    
    for resident in residents:
        resident_id = str(resident["resident_id"])
        resident_prefs = preferences.get(resident_id, {})
        
        # Check if new mapped format
        is_new_format = any(key in resident_prefs for key in ["rotation", "vacation", "block"])
        
        if is_new_format:
            # NEW FORMAT: Check rotation preferences
            rotation_prefs = resident_prefs.get("rotation", {})
            for rotation_code, preference_value in rotation_prefs.items():
                if rotation_code not in rotation_code_to_id:
                    continue
                
                rotation_id = rotation_code_to_id[rotation_code]
                total_preferences += 1
                # Only count positive preferences for max_possible_score
                max_possible_score += abs(preference_value) if preference_value > 0 else 0
                
                # Check if any assignment matches this preference
                for block in blocks:
                    key = (resident_id, str(block["block_id"]), str(rotation_id))
                    if key in assignment_set:
                        satisfied_preferences += 1
                        total_satisfaction_value += preference_value
                        break  # Count each preference only once
            
            # Check vacation preferences
            vacation_prefs = resident_prefs.get("vacation", {})
            for block_key, preference_value in vacation_prefs.items():
                if not block_key.startswith("block_id_"):
                    continue
                
                try:
                    block_id_int = int(block_key.replace("block_id_", ""))
                except ValueError:
                    continue
                
                # Find vacation rotation
                vacation_rotations = [r for r in rotations if r.get("code") in ["VAC", "VACAY", "VACATION"]]
                if not vacation_rotations:
                    continue
                
                vacation_rotation_id = vacation_rotations[0]["rotation_id"]
                total_preferences += 1
                max_possible_score += abs(preference_value) if preference_value > 0 else 0
                
                key = (resident_id, str(block_id_int), str(vacation_rotation_id))
                if key in assignment_set:
                    satisfied_preferences += 1
                    total_satisfaction_value += preference_value
        
        else:
            # OLD FORMAT: Check rotation_id preferences
            for rotation_id, pref_data in resident_prefs.items():
                if not isinstance(pref_data, dict):
                    continue
                
                rank = pref_data.get('rank')
                weight = pref_data.get('weight', 1.0)
                
                if rank is None or rank <= 0:
                    continue
                
                total_preferences += 1
                # Estimate preference value from rank/weight
                max_rank = 10
                normalized_rank = min(rank, max_rank)
                estimated_value = ((max_rank - normalized_rank + 1) / max_rank) * 5 * float(weight)
                estimated_value = max(-5, min(5, round(estimated_value)))
                max_possible_score += abs(estimated_value) if estimated_value > 0 else 0
                
                # Check if any assignment matches
                for block in blocks:
                    key = (resident_id, str(block["block_id"]), str(rotation_id))
                    if key in assignment_set:
                        satisfied_preferences += 1
                        total_satisfaction_value += estimated_value
                        break
    
    # Calculate percentage
    satisfaction_pct = (
        (satisfied_preferences / total_preferences * 100)
        if total_preferences > 0 else 100.0
    )
    
    # Normalize satisfaction score (scale to 0-100 range)
    satisfaction_score = (
        (total_satisfaction_value / max_possible_score * 100)
        if max_possible_score > 0 else 0.0
    )
    
    logger.info(
        f"Preference satisfaction: {satisfied_preferences}/{total_preferences} "
        f"({satisfaction_pct:.1f}%), score: {satisfaction_score:.2f}"
    )
    
    return {
        'satisfaction_score': satisfaction_score,
        'satisfaction_pct': satisfaction_pct,
        'total_preferences': total_preferences,
        'satisfied_preferences': satisfied_preferences,
        'max_possible_score': max_possible_score,
        'total_satisfaction_value': total_satisfaction_value
    }

