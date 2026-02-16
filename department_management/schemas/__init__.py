"""
Department Management Schemas
"""
from .department import (
    DepartmentCreate,
    DepartmentUpdate,
    DepartmentResponse,
    DepartmentConfigUpdate,
    DepartmentConfigResponse,
    DepartmentStatistics,
    DepartmentListResponse,
    DepartmentFilterParams,
    PaginationParams,
)

__all__ = [
    "DepartmentCreate",
    "DepartmentUpdate",
    "DepartmentResponse",
    "DepartmentConfigUpdate",
    "DepartmentConfigResponse",
    "DepartmentStatistics",
    "DepartmentListResponse",
    "DepartmentFilterParams",
    "PaginationParams",
]

