"""
Rules Engine
Main orchestrator for rule validation.
Loads and executes all active department rules.
"""

from typing import List, Dict, Any
from .rule_validator import TenantRuleValidator
from .rule_definitions import RULE_DEFINITIONS, get_rule_definition


class TenantRuleEngine:
    """
    Main rule engine.
    Loads department rules and executes all validation functions.
    """
    
    def __init__(self, context, residents: List[Dict], rotations: List[Dict], blocks: List[Dict]):
        self.context = context
        self.validator = TenantRuleValidator(context, residents, rotations, blocks)
        self.active_rules = self._load_active_rules()
    
    def _load_active_rules(self) -> List[Dict]:
        """
        Get active rules from context (already loaded from database).
        Returns list of active rules for this department.
        """
        return [rule for rule in self.context.rules if rule.get('active', True)]
    
    async def validate_schedule(self, assignments: List[Dict]) -> Dict[str, Any]:
        """
        Run all active rules against assignments.
        
        Process:
        1. For each active rule, get the validation function name
        2. Get department-specific parameters for the rule
        3. Call the validation function
        4. Collect all violations
        5. Categorize by severity
        
        Returns: {
            'violations': List[Dict],
            'summary': {
                'total_violations': int,
                'critical_violations': int,
                'major_violations': int,
                'minor_violations': int,
                'rules_checked': int,
                'rules_passed': int,
                'rules_failed': int
            }
        }
        """
        all_violations = []
        rules_passed = 0
        rules_failed = 0
        
        # Execute each active rule
        for rule in self.active_rules:
            rule_code = rule['rule_code']
            rule_definition = get_rule_definition(rule_code)
            
            if not rule_definition:
                print(f"Warning: Rule definition not found for {rule_code}")
                continue
            
            # Get the validation function name
            func_name = rule_definition.validate_function
            
            # Get the validation function from validator
            if hasattr(self.validator, func_name):
                validate_func = getattr(self.validator, func_name)
                
                try:
                    # Execute validation
                    violations = validate_func(assignments)
                    
                    if violations:
                        # Update violations with severity from database rule (overrides any hardcoded severity)
                        db_severity = rule.get('severity')
                        if db_severity:
                            for violation in violations:
                                violation['severity'] = db_severity
                        
                        all_violations.extend(violations)
                        rules_failed += 1
                    else:
                        rules_passed += 1
                    
                except Exception as e:
                    print(f"Error executing rule {rule_code}: {str(e)}")
                    # Log error but continue with other rules
            else:
                print(f"Warning: Validation function {func_name} not found for rule {rule_code}")
        
        # Categorize violations by severity
        critical_count = len([v for v in all_violations if v.get('severity') == 'Critical'])
        major_count = len([v for v in all_violations if v.get('severity') == 'Major'])
        minor_count = len([v for v in all_violations if v.get('severity') == 'Minor'])
        
        return {
            'violations': all_violations,
            'summary': {
                'total_violations': len(all_violations),
                'critical_violations': critical_count,
                'major_violations': major_count,
                'minor_violations': minor_count,
                'rules_checked': len(self.active_rules),
                'rules_passed': rules_passed,
                'rules_failed': rules_failed
            }
        }
    
    async def validate_single_assignment(self, assignment: Dict, existing_assignments: List[Dict]) -> Dict[str, Any]:
        """
        Validate a single assignment change (for manual edits).
        Useful for real-time validation in UI.
        
        Returns: {
            'valid': bool,
            'violations': List[Dict]
        }
        """
        # Add the new assignment to existing ones
        all_assignments = existing_assignments + [assignment]
        
        # Run validation
        result = await self.validate_schedule(all_assignments)
        
        # Filter violations related to this specific assignment
        related_violations = [
            v for v in result['violations']
            if v.get('resident_id') == assignment['resident_id'] or
               v.get('block_id') == assignment['block_id']
        ]
        
        return {
            'valid': len(related_violations) == 0,
            'violations': related_violations
        }

