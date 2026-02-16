"""
Tenant Scheduling Context Manager
Manages tenant and department context for schedule generation.
Loads dept-specific configuration, rules, and resource limits.
Uses tenant-specific schemas (tenant_1, tenant_2, etc.) for data isolation.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text, and_
from typing import Dict, Any
import json
from models import Tenant, Department, Rule
from scheduling_service.utils.schema import get_tenant_schema_name, set_tenant_schema_context


class TenantSchedulingContext:
    """
    Context manager for tenant-isolated schedule generation.
    """
    
    def __init__(self, run_id: str, tenant_id: str, department_id: str, db: AsyncSession):
        self.run_id = run_id
        self.tenant_id = tenant_id
        self.department_id = department_id
        self.db = db
        self.tenant_id_int = int(tenant_id)  # Store as int for schema operations
        self.schema_name = get_tenant_schema_name(self.tenant_id_int)
        
        # Will be loaded
        self.tenant_config: Dict[str, Any] = {}
        self.department_config: Dict[str, Any] = {}
        self.rules: list = []
        self.resource_limits: Dict[str, Any] = {}
        self.s3_prefix: str = ""
    
    async def initialize(self):
        """Load all configuration and set schema context"""
        # Set tenant schema context first (this replaces RLS for schema-per-tenant)
        await set_tenant_schema_context(self.db, self.tenant_id_int)
        await self.load_tenant_config()
        await self.load_department_config()
        await self.load_department_rules()
        self.resource_limits = self.get_resource_limits()
        self.s3_prefix = f"tenant-{self.tenant_id}/department-{self.department_id}/run-{self.run_id}/"
    
    async def load_tenant_config(self):
        """
        Load tenant configuration from core.mst_tenants table using ORM.
        Contains: subscription_tier, features_enabled, limits, branding
        
        Note: Tenant table is in 'core' schema, accessible via search_path.
        """
        try:
            # Schema context already set in initialize(), core schema is in search_path
            stmt = select(Tenant).filter(Tenant.id == self.tenant_id_int)
            result = await self.db.execute(stmt)
            tenant = result.scalar_one_or_none()
            
            if tenant:
                # Tenant model has 'features' (JSON) and 'meta_data' (JSON), not 'configuration'
                # Use features as the main configuration source
                if tenant.features:
                    if isinstance(tenant.features, str):
                        self.tenant_config = json.loads(tenant.features)
                    elif isinstance(tenant.features, dict):
                        self.tenant_config = tenant.features
                    else:
                        self.tenant_config = {}
                else:
                    self.tenant_config = {}
                
                # Add subscription_tier (convert to title case for consistency)
                subscription_tier = tenant.subscription_tier or 'BASIC'
                self.tenant_config['subscription_tier'] = subscription_tier.title()  # BASIC -> Basic
                
                # Include metadata if available
                if tenant.meta_data:
                    if isinstance(tenant.meta_data, dict):
                        self.tenant_config.update(tenant.meta_data)
            else:
                # Default configuration if tenant not found
                self.tenant_config = {'subscription_tier': 'Basic'}
        except Exception as e:
            print(f"Error loading tenant config: {str(e)}")
            self.tenant_config = {'subscription_tier': 'Basic'}
    
    async def load_department_config(self):
        """
        Load department configuration from tenant schema departments table using ORM.
        Contains: scheduling rules, pgy_levels, cohorts, blocks_per_year, 
                 max_icu_blocks, min_vacation_gap_weeks, etc.
        
        Also merges schedule run configuration (from request) which may override
        department defaults (e.g., preferences_weight, fairness_weight, solver settings).
        
        Note: Department table is in tenant schema (tenant_X.departments).
        """
        try:
            # Schema context already set, so Department will query from tenant schema
            stmt = select(Department).filter(
                Department.id == int(self.department_id),
                Department.tenant_id == self.tenant_id_int
            )
            result = await self.db.execute(stmt)
            department = result.scalar_one_or_none()
            
            if department:
                if isinstance(department.configuration, str):
                    self.department_config = json.loads(department.configuration)
                elif isinstance(department.configuration, dict):
                    self.department_config = department.configuration
                else:
                    self.department_config = {}
            else:
                self.department_config = {}
            
            # Load schedule run configuration and merge (request config overrides dept config)
            await self._load_schedule_run_config()
            
        except Exception as e:
            print(f"Error loading department config: {str(e)}")
            self.department_config = {}
    
    async def _load_schedule_run_config(self):
        """
        Load configuration from schedule_runs table for this run.
        This includes preferences_weight, fairness_weight, and other request-level config.
        These override department-level defaults.
        
        IMPORTANT: Schema context must already be set via initialize() before this is called.
        """
        try:
            # Ensure schema context is set (it should be set in initialize(), but double-check)
            await set_tenant_schema_context(self.db, self.tenant_id_int)
            
            from models import ScheduleRun
            stmt = select(ScheduleRun).filter(ScheduleRun.id == int(self.run_id))
            result = await self.db.execute(stmt)
            schedule_run = result.scalar_one_or_none()
            
            if schedule_run and schedule_run.configuration:
                run_config = schedule_run.configuration
                if isinstance(run_config, str):
                    run_config = json.loads(run_config)
                
                # Merge run config into department config (run config takes precedence)
                if isinstance(run_config, dict):
                    # Ensure weights dict exists
                    if 'weights' not in self.department_config:
                        self.department_config['weights'] = {}
                    
                    # Update weights from run config
                    if 'preferences_weight' in run_config:
                        self.department_config['weights']['preference_weight'] = run_config['preferences_weight']
                    if 'fairness_weight' in run_config:
                        self.department_config['weights']['fairness_weight'] = run_config['fairness_weight']
                    
                    # Merge other config options
                    for key, value in run_config.items():
                        if key not in ['preferences_weight', 'fairness_weight']:
                            self.department_config[key] = value
        except Exception as e:
            print(f"Error loading schedule run config: {str(e)}")
            # Continue with department config only
    
    async def load_department_rules(self):
        """
        Load active department-specific rules from tenant schema rules table using ORM.
        Each rule has: rule_code, rule_type, parameters, active status
        
        Note: Rules table is in tenant schema (tenant_X.rules).
        """
        try:
            # Schema context already set, so Rule will query from tenant schema
            stmt = select(Rule).filter(
                Rule.department_id == int(self.department_id),
                Rule.tenant_id == self.tenant_id_int,
                Rule.active == True
            ).order_by(Rule.rule_code)
            
            result = await self.db.execute(stmt)
            rules = result.scalars().all()
            
            self.rules = []
            for rule in rules:
                rule_dict = {
                    'rule_id': rule.id,  # Use .id instead of .rule_id (model uses Integer primary key)
                    'rule_code': rule.rule_code,
                    'rule_type': rule.rule_type,
                    'description': rule.description,
                    'severity': rule.severity,
                    'parameters': rule.parameters or {},
                    'active': rule.active
                }
                
                # Parse JSON parameters if they're strings
                if isinstance(rule_dict.get('parameters'), str):
                    try:
                        rule_dict['parameters'] = json.loads(rule_dict['parameters'])
                    except:
                        rule_dict['parameters'] = {}
                elif rule_dict.get('parameters') is None:
                    rule_dict['parameters'] = {}
                
                self.rules.append(rule_dict)
        except Exception as e:
            print(f"Error loading department rules: {str(e)}")
            self.rules = []
    
    def get_resource_limits(self) -> Dict[str, Any]:
        """
        Get resource limits based on tenant subscription tier.
        
        Subscription Tiers:
        - Basic: solver_timeout=30s, cpu_cores=2, memory_mb=4096, max_iterations=10000
        - Professional: solver_timeout=60s, cpu_cores=4, memory_mb=8192, max_iterations=50000
        - Enterprise: solver_timeout=120s, cpu_cores=8, memory_mb=16384, max_iterations=100000
        
        Returns: dict with solver_timeout, cpu_cores, memory_mb, max_iterations
        """
        tier = self.tenant_config.get('subscription_tier', 'Basic')
        
        limits_map = {
            'Basic': {
                'solver_timeout': 30,
                'cpu_cores': 2,
                'memory_mb': 4096,
                'max_iterations': 10000
            },
            'Professional': {
                'solver_timeout': 60,
                'cpu_cores': 4,
                'memory_mb': 8192,
                'max_iterations': 50000
            },
            'Enterprise': {
                'solver_timeout': 120,
                'cpu_cores': 8,
                'memory_mb': 16384,
                'max_iterations': 100000
            }
        }
        
        return limits_map.get(tier, limits_map['Basic'])
    
    def get_rule_parameter(self, rule_code: str, param_name: str, default_value: Any) -> Any:
        """
        Get a specific parameter value for a rule.
        Falls back to default if not found.
        """
        for rule in self.rules:
            if rule['rule_code'] == rule_code:
                params = rule.get('parameters', {})
                return params.get(param_name, default_value)
        return default_value

