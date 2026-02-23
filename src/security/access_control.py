"""Access Control Manager - Manages role-based access control (RBAC).

This module implements RBAC for controlling access to sensitive tables and data.
Defines roles, permissions, and provides methods to check access and manage roles.

Requirements: 13.1, 13.6
"""

from typing import Dict, Set, List, Optional
from enum import Enum


class Role(Enum):
    """Enumeration of system roles."""
    ADMIN = "admin"
    ANALYST = "analyst"
    DATA_ENGINEER = "data_engineer"
    AUDITOR = "auditor"


class Permission(Enum):
    """Enumeration of system permissions."""
    # Data access permissions
    READ_RAW_DATA = "read_raw_data"
    WRITE_RAW_DATA = "write_raw_data"
    READ_CLEANED_DATA = "read_cleaned_data"
    WRITE_CLEANED_DATA = "write_cleaned_data"
    READ_CURATED_DATA = "read_curated_data"
    WRITE_CURATED_DATA = "write_curated_data"
    
    # Sensitive data permissions
    READ_PII = "read_pii"
    READ_CUSTOMER_DATA = "read_customer_data"
    WRITE_CUSTOMER_DATA = "write_customer_data"
    
    # ETL permissions
    RUN_ETL_PIPELINE = "run_etl_pipeline"
    MODIFY_ETL_CONFIG = "modify_etl_config"
    
    # Analytics permissions
    READ_ANALYTICS_VIEWS = "read_analytics_views"
    CREATE_ANALYTICS_VIEWS = "create_analytics_views"
    
    # ML permissions
    TRAIN_MODELS = "train_models"
    DEPLOY_MODELS = "deploy_models"
    READ_MODEL_PREDICTIONS = "read_model_predictions"
    
    # Security permissions
    MANAGE_USERS = "manage_users"
    MANAGE_ROLES = "manage_roles"
    READ_AUDIT_LOGS = "read_audit_logs"
    MODIFY_SECURITY_CONFIG = "modify_security_config"
    
    # Data quality permissions
    READ_QUALITY_REPORTS = "read_quality_reports"
    MODIFY_QUALITY_RULES = "modify_quality_rules"


# Role-Permission mappings
ROLE_PERMISSIONS: Dict[Role, Set[Permission]] = {
    Role.ADMIN: {
        # Admins have all permissions
        Permission.READ_RAW_DATA,
        Permission.WRITE_RAW_DATA,
        Permission.READ_CLEANED_DATA,
        Permission.WRITE_CLEANED_DATA,
        Permission.READ_CURATED_DATA,
        Permission.WRITE_CURATED_DATA,
        Permission.READ_PII,
        Permission.READ_CUSTOMER_DATA,
        Permission.WRITE_CUSTOMER_DATA,
        Permission.RUN_ETL_PIPELINE,
        Permission.MODIFY_ETL_CONFIG,
        Permission.READ_ANALYTICS_VIEWS,
        Permission.CREATE_ANALYTICS_VIEWS,
        Permission.TRAIN_MODELS,
        Permission.DEPLOY_MODELS,
        Permission.READ_MODEL_PREDICTIONS,
        Permission.MANAGE_USERS,
        Permission.MANAGE_ROLES,
        Permission.READ_AUDIT_LOGS,
        Permission.MODIFY_SECURITY_CONFIG,
        Permission.READ_QUALITY_REPORTS,
        Permission.MODIFY_QUALITY_RULES,
    },
    Role.DATA_ENGINEER: {
        # Data engineers can read/write data zones and run ETL
        Permission.READ_RAW_DATA,
        Permission.WRITE_RAW_DATA,
        Permission.READ_CLEANED_DATA,
        Permission.WRITE_CLEANED_DATA,
        Permission.READ_CURATED_DATA,
        Permission.WRITE_CURATED_DATA,
        Permission.RUN_ETL_PIPELINE,
        Permission.MODIFY_ETL_CONFIG,
        Permission.READ_QUALITY_REPORTS,
        Permission.MODIFY_QUALITY_RULES,
        Permission.READ_ANALYTICS_VIEWS,
    },
    Role.ANALYST: {
        # Analysts can read curated data and analytics views
        Permission.READ_CURATED_DATA,
        Permission.READ_ANALYTICS_VIEWS,
        Permission.CREATE_ANALYTICS_VIEWS,
        Permission.READ_QUALITY_REPORTS,
        Permission.READ_MODEL_PREDICTIONS,
    },
    Role.AUDITOR: {
        # Auditors can read all data and audit logs but cannot modify
        Permission.READ_RAW_DATA,
        Permission.READ_CLEANED_DATA,
        Permission.READ_CURATED_DATA,
        Permission.READ_PII,
        Permission.READ_CUSTOMER_DATA,
        Permission.READ_AUDIT_LOGS,
        Permission.READ_QUALITY_REPORTS,
        Permission.READ_ANALYTICS_VIEWS,
    },
}


class AccessControlManager:
    """Manages role-based access control for the platform.
    
    Provides methods to check permissions, grant/revoke roles, and manage
    user access to sensitive resources.
    
    Attributes:
        user_roles: Mapping of user IDs to their assigned roles
    """
    
    def __init__(self):
        """Initialize Access Control Manager.
        
        Initializes with empty user-role mappings. Roles must be granted
        explicitly using grant_role().
        """
        self.user_roles: Dict[str, Set[Role]] = {}
    
    def check_permission(self, user: str, permission: Permission) -> bool:
        """Check if user has permission for an action.
        
        Verifies whether the user has at least one role that grants the
        specified permission.
        
        Args:
            user: User identifier (e.g., username or user ID)
            permission: Permission to check
        
        Returns:
            bool: True if user has permission, False otherwise
            
        Examples:
            >>> acm = AccessControlManager()
            >>> acm.grant_role("john", Role.ANALYST)
            >>> acm.check_permission("john", Permission.READ_CURATED_DATA)
            True
            >>> acm.check_permission("john", Permission.WRITE_CURATED_DATA)
            False
        """
        if not user:
            return False
        
        # Get user's roles
        user_role_set = self.user_roles.get(user, set())
        
        # Check if any of the user's roles grant this permission
        for role in user_role_set:
            if permission in ROLE_PERMISSIONS.get(role, set()):
                return True
        
        return False
    
    def grant_role(self, user: str, role: Role) -> None:
        """Grant a role to a user.
        
        Adds the specified role to the user's role set. If the user already
        has the role, this is a no-op.
        
        Args:
            user: User identifier
            role: Role to grant
            
        Raises:
            ValueError: If user is empty or role is invalid
            
        Examples:
            >>> acm = AccessControlManager()
            >>> acm.grant_role("jane", Role.DATA_ENGINEER)
            >>> acm.get_user_roles("jane")
            {<Role.DATA_ENGINEER: 'data_engineer'>}
        """
        if not user:
            raise ValueError("user cannot be empty")
        if not isinstance(role, Role):
            raise ValueError(f"Invalid role: {role}. Must be a Role enum value")
        
        if user not in self.user_roles:
            self.user_roles[user] = set()
        
        self.user_roles[user].add(role)
    
    def revoke_role(self, user: str, role: Role) -> None:
        """Revoke a role from a user.
        
        Removes the specified role from the user's role set. If the user
        doesn't have the role, this is a no-op.
        
        Args:
            user: User identifier
            role: Role to revoke
            
        Raises:
            ValueError: If user is empty or role is invalid
            
        Examples:
            >>> acm = AccessControlManager()
            >>> acm.grant_role("bob", Role.ANALYST)
            >>> acm.revoke_role("bob", Role.ANALYST)
            >>> acm.get_user_roles("bob")
            set()
        """
        if not user:
            raise ValueError("user cannot be empty")
        if not isinstance(role, Role):
            raise ValueError(f"Invalid role: {role}. Must be a Role enum value")
        
        if user in self.user_roles:
            self.user_roles[user].discard(role)
            
            # Clean up empty role sets
            if not self.user_roles[user]:
                del self.user_roles[user]
    
    def get_user_roles(self, user: str) -> Set[Role]:
        """Get all roles assigned to a user.
        
        Args:
            user: User identifier
        
        Returns:
            Set[Role]: Set of roles assigned to the user (empty set if none)
            
        Examples:
            >>> acm = AccessControlManager()
            >>> acm.grant_role("alice", Role.ADMIN)
            >>> acm.grant_role("alice", Role.AUDITOR)
            >>> roles = acm.get_user_roles("alice")
            >>> len(roles)
            2
        """
        return self.user_roles.get(user, set()).copy()
    
    def get_user_permissions(self, user: str) -> Set[Permission]:
        """Get all permissions available to a user.
        
        Aggregates permissions from all roles assigned to the user.
        
        Args:
            user: User identifier
        
        Returns:
            Set[Permission]: Set of all permissions the user has
            
        Examples:
            >>> acm = AccessControlManager()
            >>> acm.grant_role("charlie", Role.ANALYST)
            >>> perms = acm.get_user_permissions("charlie")
            >>> Permission.READ_CURATED_DATA in perms
            True
        """
        user_role_set = self.user_roles.get(user, set())
        permissions = set()
        
        for role in user_role_set:
            permissions.update(ROLE_PERMISSIONS.get(role, set()))
        
        return permissions
    
    def list_users(self) -> List[str]:
        """List all users with assigned roles.
        
        Returns:
            List[str]: List of user identifiers
        """
        return list(self.user_roles.keys())
    
    def get_role_permissions(self, role: Role) -> Set[Permission]:
        """Get all permissions for a specific role.
        
        Args:
            role: Role to query
        
        Returns:
            Set[Permission]: Set of permissions granted by the role
            
        Raises:
            ValueError: If role is invalid
        """
        if not isinstance(role, Role):
            raise ValueError(f"Invalid role: {role}. Must be a Role enum value")
        
        return ROLE_PERMISSIONS.get(role, set()).copy()
    
    def has_any_permission(self, user: str, permissions: List[Permission]) -> bool:
        """Check if user has any of the specified permissions.
        
        Args:
            user: User identifier
            permissions: List of permissions to check
        
        Returns:
            bool: True if user has at least one of the permissions
            
        Examples:
            >>> acm = AccessControlManager()
            >>> acm.grant_role("dave", Role.ANALYST)
            >>> acm.has_any_permission("dave", [Permission.READ_CURATED_DATA, Permission.WRITE_CURATED_DATA])
            True
        """
        for permission in permissions:
            if self.check_permission(user, permission):
                return True
        return False
    
    def has_all_permissions(self, user: str, permissions: List[Permission]) -> bool:
        """Check if user has all of the specified permissions.
        
        Args:
            user: User identifier
            permissions: List of permissions to check
        
        Returns:
            bool: True if user has all of the permissions
            
        Examples:
            >>> acm = AccessControlManager()
            >>> acm.grant_role("eve", Role.DATA_ENGINEER)
            >>> acm.has_all_permissions("eve", [Permission.READ_RAW_DATA, Permission.WRITE_RAW_DATA])
            True
        """
        for permission in permissions:
            if not self.check_permission(user, permission):
                return False
        return True
