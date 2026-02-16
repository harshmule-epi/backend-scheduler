"""
Pydantic schemas for Tenant entity
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional, Dict, Any
from datetime import datetime


class TenantCreate(BaseModel):
    """Schema for creating a new tenant"""
    tenant_code: str = Field(..., min_length=2, max_length=20, description="Unique tenant code")
    tenant_name: str = Field(..., min_length=1, max_length=100, description="Tenant display name")
    domain: Optional[str] = Field(None, max_length=100, description="Custom domain")
    logo_url: Optional[str] = Field(None, max_length=255, description="Logo URL")
    timezone: str = Field("America/New_York", max_length=50, description="Timezone")
    subscription_tier: str = Field("BASIC", description="Subscription tier")
    max_hospitals: int = Field(5, ge=1, description="Maximum hospitals limit")
    max_users: int = Field(100, ge=1, description="Maximum users limit")
    features: Dict[str, Any] = Field(default_factory=dict, description="Feature flags")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    
    @field_validator('tenant_code')
    @classmethod
    def validate_tenant_code(cls, v):
        """Validate tenant code format"""
        if not v.replace('_', '').replace('-', '').isalnum():
            raise ValueError('Tenant code must contain only alphanumeric characters, underscores, and hyphens')
        return v.upper()
    
    @field_validator('subscription_tier')
    @classmethod
    def validate_subscription_tier(cls, v):
        """Validate subscription tier"""
        valid_tiers = ['BASIC', 'PROFESSIONAL', 'ENTERPRISE']
        if v not in valid_tiers:
            raise ValueError(f'Subscription tier must be one of: {", ".join(valid_tiers)}')
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "tenant_code": "MONTE",
                "tenant_name": "Montefiore Medical Center",
                "domain": "montefiore.local",
                "logo_url": "https://example.com/logo.png",
                "timezone": "America/New_York",
                "subscription_tier": "ENTERPRISE",
                "max_hospitals": 10,
                "max_users": 500,
                "features": {},
                "metadata": {}
            }
        }


class TenantUpdate(BaseModel):
    """Schema for updating tenant information"""
    tenant_name: Optional[str] = Field(None, min_length=1, max_length=100)
    domain: Optional[str] = Field(None, max_length=100)
    logo_url: Optional[str] = Field(None, max_length=255)
    timezone: Optional[str] = Field(None, max_length=50)
    status: Optional[str] = Field(None, description="Tenant status")
    subscription_tier: Optional[str] = Field(None, description="Subscription tier")
    max_hospitals: Optional[int] = Field(None, ge=1)
    max_users: Optional[int] = Field(None, ge=1)
    features: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None
    
    @field_validator('status')
    @classmethod
    def validate_status(cls, v):
        """Validate status"""
        if v and v not in ['ACTIVE', 'SUSPENDED', 'DELETED']:
            raise ValueError('Status must be one of: ACTIVE, SUSPENDED, DELETED')
        return v
    
    @field_validator('subscription_tier')
    @classmethod
    def validate_subscription_tier(cls, v):
        """Validate subscription tier"""
        if v and v not in ['BASIC', 'PROFESSIONAL', 'ENTERPRISE']:
            raise ValueError('Subscription tier must be one of: BASIC, PROFESSIONAL, ENTERPRISE')
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "tenant_name": "Montefiore Medical Center Updated",
                "status": "ACTIVE",
                "subscription_tier": "ENTERPRISE"
            }
        }


class TenantResponse(BaseModel):
    """Schema for tenant response"""
    id: int
    tenant_code: str
    tenant_name: str
    domain: Optional[str]
    logo_url: Optional[str]
    timezone: str
    status: str
    subscription_tier: str
    max_hospitals: int
    max_users: int
    features: Dict[str, Any]
    metadata: Dict[str, Any] = Field(alias="meta_data")
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True
        populate_by_name = True  # Allow both alias and field name
        json_schema_extra = {
            "example": {
                "id": 1,
                "tenant_code": "MONTE",
                "tenant_name": "Montefiore Medical Center",
                "domain": "montefiore.local",
                "logo_url": "https://example.com/logo.png",
                "timezone": "America/New_York",
                "status": "ACTIVE",
                "subscription_tier": "ENTERPRISE",
                "max_hospitals": 10,
                "max_users": 500,
                "features": {},
                "metadata": {},
                "created_at": "2024-01-01T00:00:00",
                "updated_at": "2024-01-01T00:00:00"
            }
        }


class TenantConfigUpdate(BaseModel):
    """Schema for updating tenant configuration"""
    features: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "features": {
                    "scheduling": True,
                    "reporting": True
                },
                "metadata": {
                    "custom_field": "value"
                }
            }
        }


class TenantStatistics(BaseModel):
    """Schema for tenant statistics"""
    tenant_id: int
    total_users: int
    active_users: int
    total_departments: int
    active_departments: int
    total_residents: int
    active_residents: int
    total_schedule_runs: int
    last_schedule_run: Optional[datetime]
    subscription_tier: str
    status: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "tenant_id": 1,
                "total_users": 150,
                "active_users": 145,
                "total_departments": 5,
                "active_departments": 5,
                "total_residents": 200,
                "active_residents": 195,
                "total_schedule_runs": 50,
                "last_schedule_run": "2024-01-15T10:30:00",
                "subscription_tier": "ENTERPRISE",
                "status": "ACTIVE"
            }
        }


class PaginationParams(BaseModel):
    """Schema for pagination parameters"""
    page: int = Field(1, ge=1, description="Page number (starts from 1)")
    page_size: int = Field(10, ge=1, le=100, description="Number of items per page (max 100)")


class TenantFilterParams(BaseModel):
    """Schema for filtering tenants"""
    status: Optional[str] = Field(None, description="Filter by status")
    subscription_tier: Optional[str] = Field(None, description="Filter by subscription tier")
    search: Optional[str] = Field(None, description="Search in tenant_code, tenant_name, domain")


class PaginatedTenantResponse(BaseModel):
    """Schema for paginated tenant response"""
    total: int
    page: int
    page_size: int
    total_pages: int
    items: list[TenantResponse]
    
    class Config:
        json_schema_extra = {
            "example": {
                "total": 50,
                "page": 1,
                "page_size": 10,
                "total_pages": 5,
                "items": []
            }
        }

