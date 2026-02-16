"""
Pydantic schemas for Help Service API
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class HelpItem(BaseModel):
    """Individual help item (e.g., role level, rule type)"""
    level: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None
    permissions: Optional[List[str]] = None
    type: Optional[str] = None
    severity: Optional[str] = None
    rank: Optional[str] = None
    step: Optional[str] = None


class HelpSubsection(BaseModel):
    """Help subsection within a module"""
    title: str
    content: str
    items: Optional[List[Dict[str, Any]]] = None


class ModuleHelpResponse(BaseModel):
    """Response model for module help"""
    module_name: str
    overview: str
    key_concepts: List[str]
    features: List[str]
    subsections: Dict[str, HelpSubsection] = Field(default_factory=dict)


class SubsectionHelpResponse(BaseModel):
    """Response model for subsection help"""
    title: str
    content: str
    items: Optional[List[Dict[str, Any]]] = None


class ModuleListResponse(BaseModel):
    """Response model for list of available modules with full detailed data"""
    modules: List[ModuleHelpResponse] = Field(..., description="List of modules with complete detailed help content (same structure as individual module endpoint)")
    count: int = Field(..., description="Total number of modules")


class HelpSearchRequest(BaseModel):
    """Request model for searching help content"""
    query: str = Field(..., description="Search query")
    module: Optional[str] = Field(None, description="Filter by module name")


class HelpSearchResponse(BaseModel):
    """Response model for help search results"""
    results: List[Dict[str, Any]]
    count: int
    query: str

