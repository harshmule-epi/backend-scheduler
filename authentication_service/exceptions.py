"""
Custom exceptions for authentication service
"""


class AuthenticationError(Exception):
    """Base authentication error"""
    pass


class InvalidTokenError(AuthenticationError):
    """Invalid or expired token"""
    pass


class ValidationError(AuthenticationError):
    """Validation error"""
    pass


class DuplicateUserError(AuthenticationError):
    """User already exists"""
    pass


class AccountLockedError(AuthenticationError):
    """Account is locked"""
    pass


class AccountDisabledError(AuthenticationError):
    """Account is disabled"""
    pass


class InsufficientPermissionsError(AuthenticationError):
    """User lacks required permissions"""
    pass

