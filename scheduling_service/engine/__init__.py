"""
Scheduling Engine Module

Supports two scheduling approaches:
1. Legacy: MultiTenantSchedulerEngine (original constraint-based)
2. Cohort-Based: CohortSchedulerEngine (client's cohort-driven rules)
"""

from .main_engine import MultiTenantSchedulerEngine
from .context_manager import TenantSchedulingContext
from .constraint_builder import TenantConstraintBuilder
from .optimizer import TenantOptimizer
from .schedule_writer import TenantScheduleWriter

# Cohort-based scheduling components
from .cohort_main_engine import CohortSchedulerEngine, get_scheduler_engine
from .cohort_planner import CohortPlanner, CohortSequenceLoader
from .cohort_constraint_builder import CohortConstraintBuilder
from .rotation_allocator import RotationAllocator, RotationConfig

__all__ = [
    # Legacy engine
    'MultiTenantSchedulerEngine',
    'TenantSchedulingContext',
    'TenantConstraintBuilder',
    'TenantOptimizer',
    'TenantScheduleWriter',
    # Cohort-based engine
    'CohortSchedulerEngine',
    'get_scheduler_engine',
    'CohortPlanner',
    'CohortSequenceLoader',
    'CohortConstraintBuilder',
    'RotationAllocator',
    'RotationConfig'
]

