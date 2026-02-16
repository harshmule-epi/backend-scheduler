# User Management Microservice

Complete User Management microservice for the Multi-Tenant Scheduling System, built with FastAPI + SQLAlchemy, integrated with JWT authentication and RBAC authorization.

## Architecture

```
user_management/
├── routes/
│   ├── __init__.py
│   └── user_routes.py          # FastAPI route handlers
├── service/
│   ├── __init__.py
│   ├── user_service.py         # Business logic layer
│   └── role_validator.py       # Role hierarchy validation
├── repository/
│   ├── __init__.py
│   └── user_repository.py      # Database operations
├── schema/
│   ├── user_request.py         # Request schemas (Pydantic)
│   └── user_response.py        # Response schemas (Pydantic)
├── core/
│   ├── __init__.py
│   ├── dependencies.py         # FastAPI dependencies
│   └── exceptions.py          # Custom exceptions
└── utils/
    ├── __init__.py
    └── security.py             # Security utilities (reuses existing)
```

## Features

### ✅ JWT Integration
- All endpoints (except initial admin registration) require JWT authentication
- Uses `extract_user_context_from_jwt` from `rbac.middleware.dependencies`
- Extracts user context including: user_id, tenant_id, department_id, role, permissions

### ✅ RBAC Integration
- Uses `require_permission()` and `require_operation()` from RBAC middleware
- Enforces role-based permissions on all operations
- Validates tenant isolation
- Validates department-level restrictions for Chief/Director roles
- Enforces role hierarchy (e.g., Chief cannot create Admin)

### ✅ Multi-Tenant Support
- Tenant isolation enforced at DB level (RLS)
- All operations are tenant-aware
- X-Tenant-ID header support (extracted from JWT)

### ✅ Role Management
- Supports all system roles:
  - `PLATFORM_ADMIN` - Can do anything
  - `HOSPITAL_ADMIN` - Can manage all users in tenant
  - `PROGRAM_DIRECTOR` - Can manage department users
  - `CHIEF_RESIDENT` (DEPARTMENT_ADMIN) - Can manage department users (non-admins)
  - `COORDINATOR` - Limited user management
- Role hierarchy validation prevents lower roles from managing higher roles

## API Endpoints

### Public Endpoint (No Authentication)

#### `POST /api/v1/users/register-initial-admin`
Register an admin user for a tenant (public endpoint).

**Rules:**
- Allows multiple admins per tenant
- Creates user with `TENANT_ADMIN` role
- Uses bcrypt for password hashing
- No JWT token required

**Request Body:**
```json
{
  "tenant_id": 1,
  "username": "admin",
  "email": "admin@hospital.com",
  "password": "SecurePass123!",
  "first_name": "John",
  "last_name": "Doe",
  "phone": "+1234567890"
}
```

### Authenticated Endpoints (JWT + RBAC Required)

All other endpoints require:
- `Authorization: Bearer <token>` header
- RBAC permission validation

#### `POST /api/v1/users`
Create a new user (except initial admin).

**Required Permission:** `user:create`

**Request Body:**
```json
{
  "username": "jdoe",
  "email": "jdoe@hospital.com",
  "password": "SecurePass123!",
  "first_name": "Jane",
  "last_name": "Doe",
  "phone": "+1234567890",
  "role_code": "PROGRAM_DIRECTOR",
  "department_id": 1
}
```

#### `GET /api/v1/users`
List users with pagination and filters.

**Required Permission:** `user:view`

**Query Parameters:**
- `page` (int): Page number (default: 1)
- `page_size` (int): Items per page (default: 10, max: 100)
- `status` (str, optional): Filter by status (ACTIVE, INACTIVE, SUSPENDED, DELETED)
- `role_code` (str, optional): Filter by role code
- `department_id` (int, optional): Filter by department ID
- `search` (str, optional): Search term (username, email, first_name, last_name)
- `tenant_id` (int, optional): Filter by tenant ID

**RBAC Filtering:**
- Department-scoped roles (Chief, Director) automatically filter to their department
- Tenant isolation enforced automatically

#### `GET /api/v1/users/{user_id}`
Get user details by ID.

**Required Permission:** `user:view`

#### `PUT /api/v1/users/{user_id}`
Full update of user.

**Required Permission:** `user:update`

**Request Body:** Same as create, all fields optional

#### `PATCH /api/v1/users/{user_id}`
Partial update of user.

**Required Permission:** `user:update`

**Request Body:** Any subset of user fields

#### `PATCH /api/v1/users/{user_id}/activate`
Activate a user.

**Required Permission:** `user:activate`

**Response:**
```json
{
  "id": 1,
  "status": "ACTIVE",
  "message": "User activated successfully"
}
```

#### `PATCH /api/v1/users/{user_id}/deactivate`
Deactivate a user.

**Required Permission:** `user:deactivate`

**Response:**
```json
{
  "id": 1,
  "status": "INACTIVE",
  "message": "User deactivated successfully"
}
```

#### `DELETE /api/v1/users/{user_id}`
Soft delete a user (sets status to DELETED).

**Required Permission:** `user:soft_delete`

**Response:** 204 No Content

## Role Hierarchy & Permissions

### Who Can Create Which Roles

| Manager Role | Can Create Roles |
|-------------|------------------|
| PLATFORM_ADMIN | All roles |
| TENANT_ADMIN | All except PLATFORM_ADMIN |
| HOSPITAL_ADMIN | HOSPITAL_ADMIN, DEPARTMENT_ADMIN, PROGRAM_DIRECTOR, COORDINATOR, RESIDENT, FACULTY, VIEWER |
| DEPARTMENT_ADMIN (Chief) | COORDINATOR, RESIDENT, FACULTY, VIEWER |
| PROGRAM_DIRECTOR | COORDINATOR, RESIDENT, FACULTY, VIEWER |

### Who Can Manage Which Users

| Manager Role | Can Manage |
|-------------|------------|
| PLATFORM_ADMIN | All users (any tenant) |
| TENANT_ADMIN | All users in their tenant (except PLATFORM_ADMIN) |
| HOSPITAL_ADMIN | Non-admin users in their tenant |
| DEPARTMENT_ADMIN (Chief) | Non-admin users in their department |
| PROGRAM_DIRECTOR | Non-admin users in their department |

### Department-Level Restrictions

- **DEPARTMENT_ADMIN (Chief)**: Can only access/manage users in their own department
- **PROGRAM_DIRECTOR**: Can only access/manage users in their own department
- **HOSPITAL_ADMIN**: Can access any department in their tenant
- **TENANT_ADMIN**: Can access any department in their tenant
- **PLATFORM_ADMIN**: Can access any department (any tenant)

## Security Features

1. **Password Hashing**: Uses bcrypt (via `utils.security.hash_password`)
2. **JWT Validation**: All authenticated endpoints validate JWT token
3. **RBAC Enforcement**: Permission checks on every operation
4. **Tenant Isolation**: Enforced at application and database level
5. **Department Scoping**: Automatic filtering for department-scoped roles
6. **Role Hierarchy**: Prevents privilege escalation

## Error Handling

Custom exceptions defined in `core/exceptions.py`:
- `UserNotFoundError` (404)
- `UserAlreadyExistsError` (409)
- `InitialAdminExistsError` (409)
- `InvalidRoleError` (400)
- `RoleHierarchyError` (403)
- `TenantMismatchError` (403)
- `DepartmentAccessError` (403)
- `UserStatusError` (400)

## Integration Points

### JWT Middleware
- Uses `rbac.middleware.dependencies.extract_user_context_from_jwt`
- Extracts user context from JWT token claims

### RBAC Service
- Uses `rbac.core.service.RBACService` for authorization checks
- Uses `rbac.middleware.dependencies.require_permission()` and `require_operation()`
- Validates permissions, tenant access, department access, and role hierarchy

### Database Models
- `models.user.User` - User entity
- `models.role.Role` - Role entity
- `models.tenant.Tenant` - Tenant entity
- `models.user_access_control.UserAccessControl` - Department access control

## Usage Example

```python
from user_management.routes import router
from fastapi import FastAPI

app = FastAPI()
app.include_router(router)  # Router already has prefix="/api/v1/users"
```

## Testing

To test the endpoints:

1. **Register Initial Admin:**
```bash
curl -X POST "http://localhost:8000/api/v1/users/register-initial-admin" \
  -H "Content-Type: application/json" \
  -d '{
    "tenant_id": 1,
    "username": "admin",
    "email": "admin@hospital.com",
    "password": "SecurePass123!",
    "first_name": "John",
    "last_name": "Doe"
  }'
```

2. **Login to get JWT token** (via authentication service)

3. **Create User:**
```bash
curl -X POST "http://localhost:8000/api/v1/users" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "jdoe",
    "email": "jdoe@hospital.com",
    "password": "SecurePass123!",
    "first_name": "Jane",
    "last_name": "Doe",
    "role_code": "PROGRAM_DIRECTOR",
    "department_id": 1
  }'
```

## Notes

- All user operations are logged with `created_by` and `updated_by` fields
- Soft delete is used (status = DELETED) instead of hard delete
- Department access is managed through `UserAccessControl` model
- The service automatically handles CHIEF_RESIDENT → DEPARTMENT_ADMIN role mapping

