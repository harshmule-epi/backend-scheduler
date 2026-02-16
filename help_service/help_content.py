"""
Help content definitions for all system modules.
This file contains static help content that can be served via the help API.
"""

from typing import Dict, List, Any

# Help content structure:
# {
#   "module_name": {
#     "overview": "Module description",
#     "key_concepts": ["concept1", "concept2"],
#     "features": ["feature1", "feature2"],
#     "subsections": {
#       "subsection_name": {
#         "title": "Subsection title",
#         "content": "Detailed content",
#         "items": [...]  # For lists like roles
#       }
#     }
#   }
# }

HELP_CONTENT: Dict[str, Dict[str, Any]] = {
    "dashboard": {
        "module_name": "Dashboard",
        "overview": "The Dashboard provides a consolidated overview of key system metrics, recent activities, and alerts. It helps users quickly understand system status and take informed actions.",
        "key_concepts": [
            "Real-time metrics and statistics",
            "Schedule generation status",
            "Violation summaries",
            "Fairness score tracking",
            "Recent activity feed"
        ],
        "features": [
            "View schedule generation progress",
            "Monitor violation counts and severity",
            "Track fairness scores across schedules",
            "View resident distribution charts",
            "Access rotation utilization reports"
        ],
        "subsections": {}
    },
    
    "user": {
        "module_name": "User Management",
        "overview": "The User module manages application users, their roles, and access permissions. It ensures secure and role-based access to system features.",
        "key_concepts": [
            "User accounts and authentication",
            "Role-based access control (RBAC)",
            "Multi-tenant user isolation",
            "User activation and deactivation",
            "Password management"
        ],
        "features": [
            "Create and manage user accounts",
            "Assign roles to users",
            "Activate/deactivate users",
            "Reset user passwords",
            "View user activity and audit logs"
        ],
        "subsections": {}
    },
    
    "role": {
        "module_name": "Role Management",
        "overview": "The Role module defines and manages user roles with specific permissions. The system supports two primary role types: Tenant Administrator and Chief Resident. Roles control what actions users can perform within the system.",
        "key_concepts": [
            "Role-based access control (RBAC)",
            "Permission assignments",
            "Tenant Administrator role",
            "Chief Resident role",
            "Role levels and responsibilities"
        ],
        "features": [
            "Assign roles to users",
            "View role details and permissions",
            "Manage Tenant Administrator access",
            "Manage Chief Resident access",
            "Configure role-based permissions"
        ],
        "subsections": {
            "role_levels": {
                "title": "Role Levels Explained",
                "content": "The system supports two primary role levels, each with specific responsibilities and permissions:",
                "items": [
                    {
                        "level": "TENANT_ADMIN",
                        "name": "Tenant Administrator",
                        "description": "Manages a specific tenant (organization). Can create departments, manage users within the tenant, and configure tenant-level settings.",
                        "permissions": [
                            "Manage departments within tenant",
                            "Create tenant administrators and program directors",
                            "View tenant-wide analytics",
                            "Configure tenant settings",
                            "Manage all users in tenant"
                        ]
                    },
                    {
                        "level": "CHIEF_RESIDENT",
                        "name": "Chief Resident",
                        "description": "Senior resident who assists with program management. Can view schedules, manage preferences, and assist with resident coordination.",
                        "permissions": [
                            "View department schedules",
                            "Manage resident preferences",
                            "View resident assignments",
                            "Assist with schedule coordination",
                            "Limited administrative functions"
                        ]
                    }
                ]
            }
        }
    },
    
    "resident": {
        "module_name": "Resident Management",
        "overview": "The Resident section maintains detailed resident profiles, including academic details, assigned rotations, and preferences for scheduling and evaluation.",
        "key_concepts": [
            "Resident profiles and demographics",
            "PGY levels (Post-Graduate Year)",
            "Cohorts and tracks",
            "Resident status (Active, Inactive, etc.)",
            "Assignment history"
        ],
        "features": [
            "Create and manage resident profiles",
            "Assign residents to departments",
            "Set PGY levels and cohorts",
            "View assignment history",
            "Bulk import residents",
            "Update resident information"
        ],
        "subsections": {
            "pgy_levels": {
                "title": "PGY Levels",
                "content": "PGY (Post-Graduate Year) levels indicate a resident's year of training:",
                "items": [
                    {"level": "PGY1", "description": "First year resident (intern)"},
                    {"level": "PGY2", "description": "Second year resident"},
                    {"level": "PGY3", "description": "Third year resident"},
                    {"level": "PGY4+", "description": "Fourth year and beyond (fellows, chief residents)"}
                ]
            },
            "cohorts": {
                "title": "Cohorts",
                "content": "Cohorts group residents who started training in the same academic year. Used for scheduling and tracking purposes.",
            },
            "tracks": {
                "title": "Tracks",
                "content": "Tracks represent different training pathways or specializations within a residency program.",
            }
        }
    },
    
    "department": {
        "module_name": "Department Management",
        "overview": "The Department module defines and manages departments within the organization. It supports allocation of residents, rotations, and rules at a departmental level.",
        "key_concepts": [
            "Department structure",
            "Multi-department access",
            "Department-specific rules",
            "Program director assignment",
            "Cross-department coordination"
        ],
        "features": [
            "Create and manage departments",
            "Assign program directors",
            "Configure department-specific rules",
            "Manage cross-department access",
            "View department statistics"
        ],
        "subsections": {}
    },
    
    "rotation": {
        "module_name": "Rotation Management",
        "overview": "The Rotation section handles comprehensive rotation definitions for cohort-based scheduling. It manages rotation attributes including capacity, eligibility, track restrictions, mandatory assignments, pairing requirements, and block-specific constraints. Rotations are central to the 6+2 scheduling model where residents alternate between inpatient and outpatient (clinic) blocks.",
        "key_concepts": [
            "Rotation codes and names (unique identifiers)",
            "Capacity management (min/max per block)",
            "PGY eligibility and restrictions",
            "Track eligibility (CATEGORICAL vs PRELIM)",
            "Rotation categories (INPATIENT, OUTPATIENT, ELECTIVE, CLINIC, VACATION, NIGHT, JEOPARDY)",
            "Shift types (DAY vs NIGHT)",
            "Clinic vs Floor rotations",
            "Mandatory rotations with fixed block assignments",
            "Pairing requirements for rotations requiring multiple residents",
            "PGY-specific block limits (min/max/target)",
            "Display order for UI organization",
            "Night rotation variants",
            "Block type compatibility (CLINIC, NIGHT/ELEC, ROTATION)"
        ],
        "features": [
            "Create and manage rotations with comprehensive attributes",
            "Set rotation capacity limits (min/max per block)",
            "Define PGY eligibility and forbidden PGY levels",
            "Configure track eligibility (CATEGORICAL, PRELIM, or both)",
            "Set rotation category and shift type",
            "Mark rotations as clinic or floor rotations",
            "Configure mandatory rotations with fixed block numbers",
            "Set pairing requirements (e.g., ED requires 2 PGY3 residents)",
            "Define PGY-specific block limits (min/max/target counts)",
            "Link day and night rotation variants",
            "Set display order for UI organization",
            "View rotation capacity and coverage reports",
            "Import rotations in bulk",
            "Seed preset rotations for quick setup",
            "Export rotation data"
        ],
        "subsections": {
            "rotation_categories": {
                "title": "Rotation Categories",
                "content": "Rotations are categorized to support the cohort-based scheduling model:",
                "items": [
                    {"description": "INPATIENT: Inpatient rotations such as GMF (General Medicine Floor), TELE (Telemetry), HOSP (Hospitalist), etc. These are typically floor rotations."},
                    {"description": "OUTPATIENT: Outpatient rotations including clinic-based assignments."},
                    {"description": "ELECTIVE: Optional rotations that residents can choose based on preferences."},
                    {"description": "CLINIC: Clinic blocks in the 6+2 model. All categorical residents in a cohort must be on CLINIC during clinic blocks. Prelim residents cannot do CLINIC."},
                    {"description": "VACATION: Vacation blocks. Each resident gets 2 vacation blocks per academic year, distributed across halves."},
                    {"description": "NIGHT: Night shift rotations (e.g., GMFN, TELEN). These are night variants of day rotations."},
                    {"description": "JEOPARDY: Backup/coverage rotations for staffing needs and emergency coverage."}
                ]
            },
            "rotation_attributes": {
                "title": "Rotation Attributes Explained",
                "content": "Each rotation has detailed attributes that control scheduling behavior:",
                "items": [
                    {"description": "rotation_category: Categorizes the rotation (INPATIENT, OUTPATIENT, ELECTIVE, CLINIC, VACATION, NIGHT, JEOPARDY). Used by the scheduler to determine block type compatibility."},
                    {"description": "shift_type: Specifies DAY or NIGHT shift. Night rotations have shift_type='NIGHT'."},
                    {"description": "is_clinic: Boolean flag indicating if this is a clinic/outpatient rotation in the 6+2 model. CLINIC rotations have is_clinic=true."},
                    {"description": "is_floor: Boolean flag indicating if this is a floor rotation (GMF, TELE, HOSP, etc.). Floor rotations typically have is_floor=true."},
                    {"description": "eligible_pgy: Array of PGY levels that can do this rotation (e.g., [1, 2] for PGY1 and PGY2)."},
                    {"description": "forbidden_pgy: Array of PGY levels explicitly blocked from this rotation (e.g., [2] means PGY2 cannot do this rotation)."},
                    {"description": "track_eligibility: Array of tracks eligible: ['CATEGORICAL'] (only categorical), ['PRELIM'] (only prelim), or ['CATEGORICAL', 'PRELIM'] (both). Prelim residents cannot do CLINIC rotations."},
                    {"description": "pgy_block_limits: JSON object specifying min/max/target block counts per PGY level. Example: {'pgy1': {'min': 3, 'max': 4, 'target': 3}, 'pgy2': {'min': 1, 'max': 3, 'target': 2}}."},
                    {"description": "is_mandatory: Boolean indicating if this rotation is mandatory for certain PGY levels."},
                    {"description": "mandatory_block: Fixed block number (1-26) where this rotation must occur. Used for rotations that must happen at a specific time."},
                    {"description": "mandatory_pgy: Array of PGY levels for which this rotation is mandatory (e.g., [1] means mandatory for PGY1)."},
                    {"description": "requires_pairing: Boolean indicating if residents must be paired together (e.g., ED requires 2 PGY3 residents together)."},
                    {"description": "pairing_count: Number of residents that must be paired together (e.g., 2 for ED)."},
                    {"description": "pairing_pgy: Array of PGY levels that must be paired (e.g., [3] for PGY3 pairing)."},
                    {"description": "allows_night: Boolean indicating if this rotation has a night version (e.g., GMF allows night, so GMFN exists)."},
                    {"description": "night_rotation_code: Code of the corresponding night rotation (e.g., 'GMFN' for GMF)."},
                    {"description": "day_rotation_code: Code of the corresponding day rotation (for night rotations, links back to day version)."},
                    {"description": "display_order: Integer for UI ordering. Rotations are displayed in ascending order by display_order, then by code if display_order is equal."},
                    {"description": "min_capacity: Minimum number of residents required per block."},
                    {"description": "max_capacity: Maximum number of residents allowed per block."},
                    {"description": "duration_weeks: Duration of rotation in weeks (typically 2 weeks per block)."}
                ]
            },
            "cohort_scheduling": {
                "title": "Cohort-Based Scheduling Model",
                "content": "The system uses a cohort-based scheduling model with the 6+2 structure:",
                "items": [
                    {"description": "6+2 Model: 6 weeks of inpatient rotations followed by 2 weeks of outpatient (clinic) rotations, repeating in 8-week cycles (4 blocks)."},
                    {"description": "Cohort Alignment: Residents in the same cohort (same academic year start) follow the same block type sequence. All categorical residents in a cohort must be on CLINIC during clinic blocks."},
                    {"description": "Block Types: Three block types: CLINIC (clinic blocks), NIGHT/ELEC (night or elective blocks), and ROTATION (regular rotation blocks)."},
                    {"description": "Prelim Restrictions: Prelim residents cannot do CLINIC rotations. On clinic blocks, prelims are assigned to ROTATION or NIGHT/ELEC rotations instead."},
                    {"description": "Track Eligibility: Each rotation specifies which tracks (CATEGORICAL, PRELIM) are eligible. This ensures proper assignment based on resident type."}
                ]
            },
            "validation_rules": {
                "title": "Rotation Validation Rules",
                "content": "The system enforces validation rules for rotation data:",
                "items": [
                    {"description": "Code Uniqueness: Rotation codes must be unique within a tenant and department."},
                    {"description": "Capacity Validation: max_capacity must be >= min_capacity if both are set."},
                    {"description": "Category Validation: rotation_category must be one of: INPATIENT, OUTPATIENT, ELECTIVE, CLINIC, VACATION, NIGHT, JEOPARDY."},
                    {"description": "Shift Type Validation: shift_type must be either DAY or NIGHT."},
                    {"description": "Track Eligibility: track_eligibility can only contain 'CATEGORICAL' and/or 'PRELIM'."},
                    {"description": "Mandatory Block Range: mandatory_block must be between 1 and 26 (academic year blocks)."},
                    {"description": "Pairing Count: pairing_count must be >= 2 if requires_pairing is true."},
                    {"description": "Display Order Auto-Generation: If display_order is not provided during creation, it is auto-generated as max(existing display_order) + 1."}
                ]
            },
            "display_order": {
                "title": "Display Order",
                "content": "Display order controls how rotations are sorted and displayed in the user interface. This attribute helps organize rotations in a logical and user-friendly manner.",
                "items": [
                    {"description": "Purpose: Display order is an integer value that determines the sequence in which rotations appear in lists, dropdowns, and selection interfaces throughout the application."},
                    {"description": "Sorting Logic: Rotations are sorted first by display_order in ascending order (lower numbers appear first). If multiple rotations have the same display_order value, they are then sorted alphabetically by rotation code."},
                    {"description": "Auto-Generation: When creating a new rotation, if display_order is not explicitly provided, the system automatically assigns it as the maximum existing display_order value plus 1. This ensures new rotations appear at the end of the list by default."},
                    {"description": "Manual Assignment: You can manually set display_order to any integer value to control the exact position where a rotation should appear. For example, setting display_order=1 will make a rotation appear first in the list."},
                    {"description": "Best Practices: Use sequential numbers (1, 2, 3, ...) or spaced numbers (10, 20, 30, ...) to allow easy insertion of new rotations between existing ones. Group related rotations together by assigning them consecutive display_order values."},
                    {"description": "Updating Display Order: You can update the display_order of any existing rotation at any time. Changes take effect immediately in all UI components that display rotations."},
                    {"description": "API Behavior: The GET /rotations API endpoint returns rotations ordered by display_order (ascending), then by code if display_order values are equal. This ensures consistent ordering across all API responses."},
                    {"description": "UI Impact: Display order affects rotation selection dropdowns, rotation lists, assignment interfaces, and any other UI component that displays rotations. A well-organized display order improves user experience and reduces selection errors."},
                    {"description": "Display Order Numbering Scheme: The system uses a standardized numbering scheme to organize rotations by type. The following ranges are used: Floor Day rotations (10, 20, 30, 40, 50, 60), Floor Night rotations (110, 120, 130, 140, 150), Mandatory rotations (200, 210, 220, 230), Mandatory Electives (300, 310), General Electives (400, 410, 420, 430, 440, 450, 460, 470), Jeopardy (500), Clinic (600), Vacation (700), Chief rotations (800, 810). This numbering scheme groups related rotations together and makes it easy to identify rotation types at a glance."}
                ]
            }
        }
    },
    
    "rule": {
        "module_name": "Rule Management",
        "overview": "The Rule module enforces comprehensive business and academic constraints used during cohort-based schedule generation. Rules are categorized into multiple categories (BLOCK_STRUCTURE, VACATION, COHORT, PGY_QUANTITY, MANDATORY, CONSECUTIVE, PREFERENCE, FAIRNESS) and can be Hard (must be satisfied) or Soft (preferred). The system includes 40 preset rules (34 Hard, 6 Soft) that can be seeded, and supports dynamic rule parameter configuration for flexible constraint management.",
        "key_concepts": [
            "Hard vs Soft rules (must satisfy vs preferred)",
            "Rule severity levels (Critical, Major, Minor)",
            "Rule categories (BLOCK_STRUCTURE, VACATION, COHORT, PGY_QUANTITY, MANDATORY, CONSECUTIVE, PREFERENCE, FAIRNESS)",
            "Rule codes and unique identifiers",
            "Rule parameters (JSON-based flexible configuration)",
            "Rule activation/deactivation (toggle on/off)",
            "Rule validation and violation tracking",
            "Dynamic parameter metadata for form generation",
            "Preset rule seeding for quick setup",
            "Rule-based constraint enforcement in scheduling"
        ],
        "features": [
            "Create and manage custom scheduling rules",
            "List all rules with filtering and pagination",
            "Get detailed rule information by ID",
            "Update rule parameters and descriptions",
            "Toggle rules on/off (activate/deactivate)",
            "Seed preset rules (40 rules: 34 Hard, 6 Soft)",
            "Get rule parameter metadata for dynamic form generation",
            "View rule violations in generated schedules",
            "Configure rule severity levels",
            "Set rule categories for organization",
            "Define flexible rule parameters as JSON"
        ],
        "subsections": {
            "rule_types": {
                "title": "Rule Types and Severity",
                "content": "Rules are categorized by type (Hard/Soft) and severity level:",
                "items": [
                    {"type": "Hard Rules", "description": "Must be satisfied during schedule generation. If violated, the schedule generation will fail with INFEASIBLE status. These are critical constraints that cannot be violated."},
                    {"type": "Soft Rules", "description": "Preferred but not required. Violations reduce schedule quality and fairness score but don't prevent schedule generation. The scheduler tries to minimize soft rule violations."},
                    {"severity": "Critical", "description": "Highest priority violations that must be addressed immediately. Critical violations prevent schedule publishing."},
                    {"severity": "Major", "description": "Significant violations that should be resolved. Major violations indicate important constraint breaches."},
                    {"severity": "Minor", "description": "Minor violations that are acceptable but noted. Minor violations are typically soft rule violations or minor deviations."}
                ]
            },
            "rule_categories": {
                "title": "Rule Categories",
                "content": "Rules are organized into categories for better management and understanding:",
                "items": [
                    {"description": "BLOCK_STRUCTURE: Rules governing the academic year and block structure. Examples: ACAD_YEAR (26 blocks, July 1 - June 30), BLOCK_6_2 (6+2 model: 6 weeks inpatient + 2 weeks outpatient per 8-week cycle)."},
                    {"description": "VACATION: Rules for vacation block allocation. Examples: VAC_COUNT (2 vacation blocks per resident), VAC_DIST (1 vacation in first 13 blocks, 1 in last 13 blocks), VAC_CLINIC (vacation cannot be on clinic blocks), VAC_CONSEC (vacation blocks cannot be consecutive)."},
                    {"description": "COHORT: Rules for cohort-based scheduling. Examples: COHORT_CLI (entire cohort together on clinic blocks), COHORT_PRELIM (prelim residents cannot do CLINIC rotation), COHORT_SEQ (cohort rotation sequence enforcement)."},
                    {"description": "PGY_QUANTITY: Rules for PGY-level quantity constraints. Examples: PGY1C_FLD (PGY1 Categorical floor day blocks), PGY1C_FLN (PGY1 Categorical floor night blocks), PGY2_FLD, PGY2_FLN, PGY3_FLD, PGY3_FLN, etc."},
                    {"description": "MANDATORY: Rules for mandatory rotation assignments. Examples: MAND_ROT (mandatory rotations for specific PGY levels), MAND_BLOCK (rotations that must occur at specific blocks)."},
                    {"description": "CONSECUTIVE: Rules preventing consecutive assignments. Examples: NO_CONSEC (no consecutive night blocks), NO_CONSEC_ROT (no consecutive same rotation)."},
                    {"description": "PREFERENCE: Rules for preference satisfaction. Examples: PREF_WEIGHT (weight for preference satisfaction in optimization), PREF_PRIORITY (priority levels for preferences)."},
                    {"description": "FAIRNESS: Rules for fair distribution. Examples: FAIR_DIST (fair distribution of rotations across residents), FAIR_NIGHT (fair distribution of night blocks)."}
                ]
            },
            "rule_parameters": {
                "title": "Rule Parameters",
                "content": "Rules use flexible JSON-based parameters for configuration. The system provides metadata for dynamic form generation:",
                "items": [
                    {"description": "category: Rule category (BLOCK_STRUCTURE, VACATION, COHORT, etc.). Used for organization and filtering."},
                    {"description": "rotation_codes: Array of rotation codes affected by the rule (e.g., ['CLINIC', 'VACATION'])."},
                    {"description": "pgy_levels: Array of PGY levels affected (e.g., [1, 2, 3])."},
                    {"description": "tracks: Array of tracks affected (e.g., ['CATEGORICAL', 'PRELIM'])."},
                    {"description": "min_count: Minimum count or threshold value (integer)."},
                    {"description": "max_count: Maximum count or threshold value (integer)."},
                    {"description": "target_count: Target or ideal count (integer)."},
                    {"description": "block_numbers: Array of specific block numbers (e.g., [1, 2, 3])."},
                    {"description": "forbidden_rotations: Array of rotation codes that are forbidden in certain contexts."},
                    {"description": "required_rotations: Array of rotation codes that are required."},
                    {"description": "weight: Weight or priority value (float, typically 0.0-1.0)."},
                    {"description": "gap_blocks: Minimum gap in blocks between assignments (integer)."},
                    {"description": "clinic_codes: Array of clinic rotation codes (e.g., ['CLINIC'])."},
                    {"description": "all_pgy_together: Boolean indicating if all PGY levels must be together."},
                    {"description": "total_blocks: Total number of blocks in academic year (typically 26)."},
                    {"description": "block_duration_days: Duration of each block in days (typically 14)."},
                    {"description": "vacation_count: Number of vacation blocks required per resident."},
                    {"description": "first_half_count: Number of vacation blocks required in first half."},
                    {"description": "second_half_count: Number of vacation blocks required in second half."}
                ]
            },
            "rule_validation": {
                "title": "Rule Validation and Enforcement",
                "content": "Rules are validated and enforced during schedule generation:",
                "items": [
                    {"step": "Rule Loading", "description": "Active rules are loaded from the database and organized by category and type."},
                    {"step": "Constraint Building", "description": "Each rule's parameters are used to build constraints in the optimization model (CP-SAT solver)."},
                    {"step": "Hard Rule Enforcement", "description": "Hard rules create mandatory constraints. If any hard rule cannot be satisfied, the solver returns INFEASIBLE status."},
                    {"step": "Soft Rule Optimization", "description": "Soft rules are added to the objective function. The solver minimizes soft rule violations while satisfying all hard rules."},
                    {"step": "Violation Tracking", "description": "After schedule generation, all rule violations are recorded in the violations table with severity levels."},
                    {"step": "Violation Resolution", "description": "Violations can be viewed, filtered by severity, and marked as resolved. Critical violations prevent schedule publishing."}
                ]
            },
            "rule_examples": {
                "title": "Example Rules",
                "content": "Examples of common rules and their parameters:",
                "items": [
                    {"rule": "BLOCK_6_2", "description": "6+2 model rule. Parameters: category='BLOCK_STRUCTURE', inpatient_weeks=6, outpatient_weeks=2, cycle_blocks=4, clinic_position=4."},
                    {"rule": "VAC_COUNT", "description": "Vacation count rule. Parameters: category='VACATION', vacation_count=2, vacation_codes=['VAC', 'VACATION']."},
                    {"rule": "VAC_DIST", "description": "Vacation distribution rule. Parameters: category='VACATION', first_half_count=1, second_half_count=1, first_half_end=13, second_half_start=14."},
                    {"rule": "COHORT_CLI", "description": "Cohort clinic rule. Parameters: category='COHORT', clinic_codes=['CLINIC'], all_pgy_together=true."},
                    {"rule": "COHORT_PRELIM", "description": "Prelim restriction rule. Parameters: category='COHORT', forbidden_rotations=['CLINIC'], tracks=['PRELIM']."},
                    {"rule": "PGY1C_FLD", "description": "PGY1 Categorical floor day blocks. Parameters: category='PGY_QUANTITY', pgy_levels=[1], tracks=['CATEGORICAL'], min_count=3, max_count=4, target_count=3, rotation_codes=['GMF', 'TELE', 'HOSP', etc.]."},
                    {"rule": "NO_CONSEC", "description": "No consecutive rule. Parameters: category='CONSECUTIVE', gap_blocks=1, rotation_codes=['GMFN', 'TELEN', etc.]."}
                ]
            }
        }
    },
    
    "schedule": {
        "module_name": "Schedule Management",
        "overview": "The Schedule section generates and manages resident schedules based on rotations, rules, and preferences. It allows viewing and tracking of assignments over time.",
        "key_concepts": [
            "Schedule generation",
            "Academic year and blocks",
            "Assignment creation",
            "Schedule validation",
            "Schedule publishing",
            "Fairness scoring"
        ],
        "features": [
            "Generate automated schedules",
            "View schedule details",
            "Validate schedules against rules",
            "Publish schedules",
            "View assignment history",
            "Track fairness scores"
        ],
        "subsections": {
            "schedule_generation": {
                "title": "Schedule Generation Process",
                "content": "The system uses constraint programming to generate optimal schedules:",
                "items": [
                    {"step": "1. Configuration", "description": "Set academic year, blocks, and scheduling parameters"},
                    {"step": "2. Data Loading", "description": "Load residents, rotations, blocks, and rules"},
                    {"step": "3. Constraint Building", "description": "Apply all rules and constraints to the optimization model"},
                    {"step": "4. Optimization", "description": "Solve for optimal assignments using CP-SAT solver"},
                    {"step": "5. Validation", "description": "Validate generated schedule against all rules"},
                    {"step": "6. Publishing", "description": "Publish validated schedule for use"}
                ]
            },
            "fairness_score": {
                "title": "Fairness Score",
                "content": "The fairness score measures how evenly rotations are distributed among residents. Higher scores indicate better fairness.",
            }
        }
    },
    
    "violation": {
        "module_name": "Violation Management",
        "overview": "The Violation module highlights conflicts or rule breaches identified during scheduling. It helps administrators review and resolve issues efficiently.",
        "key_concepts": [
            "Rule violations",
            "Violation severity",
            "Violation resolution",
            "Violation tracking",
            "Critical violations"
        ],
        "features": [
            "View all violations",
            "Filter by severity",
            "View violations by resident",
            "View violations by rule",
            "Track violation resolution"
        ],
        "subsections": {
            "violation_severity": {
                "title": "Violation Severity Levels",
                "content": "Violations are categorized by severity:",
                "items": [
                    {"severity": "Critical", "description": "Must be resolved. Prevents schedule from being published."},
                    {"severity": "Major", "description": "Should be resolved. Indicates significant rule violations."},
                    {"severity": "Minor", "description": "Acceptable but noted. Minor deviations from ideal."}
                ]
            }
        }
    },
    
    "preference": {
        "module_name": "Preference Management",
        "overview": "The Preference section allows residents to submit rotation and department preferences. These inputs are considered during schedule generation.",
        "key_concepts": [
            "Rotation preferences",
            "Preference ranking",
            "Preference weights",
            "Preference satisfaction",
            "Academic year preferences"
        ],
        "features": [
            "Submit rotation preferences",
            "Set preference rankings",
            "Set preference weights",
            "View preference history",
            "Track preference satisfaction"
        ],
        "subsections": {
            "preference_ranking": {
                "title": "Preference Ranking",
                "content": "Residents can rank their preferences:",
                "items": [
                    {"rank": "1", "description": "Highest priority - most desired"},
                    {"rank": "2-5", "description": "High priority"},
                    {"rank": "6-10", "description": "Medium priority"},
                    {"rank": "11+", "description": "Lower priority"}
                ]
            }
        }
    },
    
    "report": {
        "module_name": "Reports",
        "overview": "The Reports module provides analytical and operational reports for monitoring system performance, compliance, and historical data insights.",
        "key_concepts": [
            "Analytical reports",
            "Operational reports",
            "Custom report generation",
            "Data export",
            "Historical analysis"
        ],
        "features": [
            "Generate custom reports",
            "View analytical dashboards",
            "Export data to CSV/Excel",
            "View historical trends",
            "Generate compliance reports"
        ],
        "subsections": {}
    },
    
    "block": {
        "module_name": "Block Management",
        "overview": "The Block module manages time blocks within academic years. Blocks represent periods of time (typically 2 weeks) used for scheduling rotations.",
        "key_concepts": [
            "Block numbering",
            "Block dates",
            "Academic year structure",
            "Block sequences"
        ],
        "features": [
            "Create and manage blocks",
            "Set block dates",
            "View block sequences",
            "Manage academic year structure"
        ],
        "subsections": {}
    }
}


def get_module_help(module_name: str) -> Dict[str, Any]:
    """
    Get help content for a specific module.
    
    Args:
        module_name: Name of the module (e.g., 'role', 'resident', 'schedule')
        
    Returns:
        Dictionary containing help content for the module
    """
    module_name_lower = module_name.lower()
    return HELP_CONTENT.get(module_name_lower, {
        "module_name": module_name.title(),
        "overview": f"Help content for {module_name} module is not available.",
        "key_concepts": [],
        "features": [],
        "subsections": {}
    })


def get_all_modules() -> List[str]:
    """
    Get list of all available module names.
    
    Returns:
        List of module names
    """
    return list(HELP_CONTENT.keys())


def get_subsection_help(module_name: str, subsection: str) -> Dict[str, Any]:
    """
    Get help content for a specific subsection within a module.
    
    Args:
        module_name: Name of the module
        subsection: Name of the subsection
        
    Returns:
        Dictionary containing subsection help content
    """
    module_help = get_module_help(module_name)
    subsections = module_help.get("subsections", {})
    return subsections.get(subsection, {
        "title": subsection.title(),
        "content": f"Help content for {subsection} in {module_name} is not available."
    })

