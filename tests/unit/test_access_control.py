"""Unit tests for AccessControlManager component.

Tests RBAC functionality including permission checking,
role management, and access control enforcement.
"""

import pytest
from src.security.access_control import (
    AccessControlManager,
    Role,
    Permission,
    ROLE_PERMISSIONS
)


@pytest.fixture
def acm():
    """AccessControlManager instance for testing."""
    return AccessControlManager()


@pytest.fixture
def acm_with_users():
    """AccessControlManager with pre-configured users."""
    manager = AccessControlManager()
    manager.grant_role("admin_user", Role.ADMIN)
    manager.grant_role("engineer_user", Role.DATA_ENGINEER)
    manager.grant_role("analyst_user", Role.ANALYST)
    manager.grant_role("auditor_user", Role.AUDITOR)
    return manager


class TestGrantRole:
    """Tests for role granting functionality."""
    
    def test_grant_single_role(self, acm):
        """Test granting a single role to a user."""
        acm.grant_role("john", Role.ANALYST)
        
        roles = acm.get_user_roles("john")
        assert len(roles) == 1
        assert Role.ANALYST in roles
    
    def test_grant_multiple_roles(self, acm):
        """Test granting multiple roles to the same user."""
        acm.grant_role("jane", Role.ANALYST)
        acm.grant_role("jane", Role.AUDITOR)
        
        roles = acm.get_user_roles("jane")
        assert len(roles) == 2
        assert Role.ANALYST in roles
        assert Role.AUDITOR in roles
    
    def test_grant_duplicate_role_is_idempotent(self, acm):
        """Test that granting the same role twice is idempotent."""
        acm.grant_role("bob", Role.DATA_ENGINEER)
        acm.grant_role("bob", Role.DATA_ENGINEER)
        
        roles = acm.get_user_roles("bob")
        assert len(roles) == 1
        assert Role.DATA_ENGINEER in roles
    
    def test_grant_role_empty_user_raises_error(self, acm):
        """Test that granting role to empty user raises ValueError."""
        with pytest.raises(ValueError, match="user cannot be empty"):
            acm.grant_role("", Role.ANALYST)
    
    def test_grant_role_invalid_role_raises_error(self, acm):
        """Test that granting invalid role raises ValueError."""
        with pytest.raises(ValueError, match="Invalid role"):
            acm.grant_role("alice", "invalid_role")


class TestRevokeRole:
    """Tests for role revocation functionality."""
    
    def test_revoke_existing_role(self, acm):
        """Test revoking a role that user has."""
        acm.grant_role("charlie", Role.ANALYST)
        acm.revoke_role("charlie", Role.ANALYST)
        
        roles = acm.get_user_roles("charlie")
        assert len(roles) == 0
    
    def test_revoke_one_of_multiple_roles(self, acm):
        """Test revoking one role when user has multiple."""
        acm.grant_role("dave", Role.ANALYST)
        acm.grant_role("dave", Role.AUDITOR)
        acm.revoke_role("dave", Role.ANALYST)
        
        roles = acm.get_user_roles("dave")
        assert len(roles) == 1
        assert Role.AUDITOR in roles
        assert Role.ANALYST not in roles
    
    def test_revoke_nonexistent_role_is_noop(self, acm):
        """Test that revoking a role user doesn't have is a no-op."""
        acm.grant_role("eve", Role.ANALYST)
        acm.revoke_role("eve", Role.ADMIN)  # User doesn't have this role
        
        roles = acm.get_user_roles("eve")
        assert len(roles) == 1
        assert Role.ANALYST in roles
    
    def test_revoke_from_nonexistent_user_is_noop(self, acm):
        """Test that revoking from non-existent user is a no-op."""
        # Should not raise error
        acm.revoke_role("nonexistent", Role.ANALYST)
        
        roles = acm.get_user_roles("nonexistent")
        assert len(roles) == 0
    
    def test_revoke_role_empty_user_raises_error(self, acm):
        """Test that revoking role from empty user raises ValueError."""
        with pytest.raises(ValueError, match="user cannot be empty"):
            acm.revoke_role("", Role.ANALYST)
    
    def test_revoke_role_invalid_role_raises_error(self, acm):
        """Test that revoking invalid role raises ValueError."""
        with pytest.raises(ValueError, match="Invalid role"):
            acm.revoke_role("frank", "invalid_role")
    
    def test_revoke_all_roles_removes_user(self, acm):
        """Test that revoking all roles removes user from mapping."""
        acm.grant_role("grace", Role.ANALYST)
        acm.revoke_role("grace", Role.ANALYST)
        
        # User should be removed from internal mapping
        assert "grace" not in acm.user_roles


class TestCheckPermission:
    """Tests for permission checking functionality."""
    
    def test_admin_has_all_permissions(self, acm_with_users):
        """Test that admin role has all permissions."""
        # Test a sample of different permission types
        assert acm_with_users.check_permission("admin_user", Permission.READ_RAW_DATA)
        assert acm_with_users.check_permission("admin_user", Permission.WRITE_CURATED_DATA)
        assert acm_with_users.check_permission("admin_user", Permission.READ_PII)
        assert acm_with_users.check_permission("admin_user", Permission.MANAGE_USERS)
        assert acm_with_users.check_permission("admin_user", Permission.TRAIN_MODELS)
    
    def test_data_engineer_permissions(self, acm_with_users):
        """Test data engineer role permissions."""
        # Should have data access and ETL permissions
        assert acm_with_users.check_permission("engineer_user", Permission.READ_RAW_DATA)
        assert acm_with_users.check_permission("engineer_user", Permission.WRITE_RAW_DATA)
        assert acm_with_users.check_permission("engineer_user", Permission.RUN_ETL_PIPELINE)
        assert acm_with_users.check_permission("engineer_user", Permission.MODIFY_QUALITY_RULES)
        
        # Should not have admin or PII permissions
        assert not acm_with_users.check_permission("engineer_user", Permission.MANAGE_USERS)
        assert not acm_with_users.check_permission("engineer_user", Permission.READ_PII)
    
    def test_analyst_permissions(self, acm_with_users):
        """Test analyst role permissions."""
        # Should have read access to curated data and analytics
        assert acm_with_users.check_permission("analyst_user", Permission.READ_CURATED_DATA)
        assert acm_with_users.check_permission("analyst_user", Permission.READ_ANALYTICS_VIEWS)
        assert acm_with_users.check_permission("analyst_user", Permission.CREATE_ANALYTICS_VIEWS)
        assert acm_with_users.check_permission("analyst_user", Permission.READ_MODEL_PREDICTIONS)
        
        # Should not have write access to data zones
        assert not acm_with_users.check_permission("analyst_user", Permission.WRITE_CURATED_DATA)
        assert not acm_with_users.check_permission("analyst_user", Permission.RUN_ETL_PIPELINE)
        assert not acm_with_users.check_permission("analyst_user", Permission.READ_PII)
    
    def test_auditor_permissions(self, acm_with_users):
        """Test auditor role permissions."""
        # Should have read access to all data and audit logs
        assert acm_with_users.check_permission("auditor_user", Permission.READ_RAW_DATA)
        assert acm_with_users.check_permission("auditor_user", Permission.READ_CLEANED_DATA)
        assert acm_with_users.check_permission("auditor_user", Permission.READ_CURATED_DATA)
        assert acm_with_users.check_permission("auditor_user", Permission.READ_PII)
        assert acm_with_users.check_permission("auditor_user", Permission.READ_AUDIT_LOGS)
        
        # Should not have write permissions
        assert not acm_with_users.check_permission("auditor_user", Permission.WRITE_RAW_DATA)
        assert not acm_with_users.check_permission("auditor_user", Permission.WRITE_CURATED_DATA)
        assert not acm_with_users.check_permission("auditor_user", Permission.RUN_ETL_PIPELINE)
    
    def test_user_without_roles_has_no_permissions(self, acm):
        """Test that user without roles has no permissions."""
        assert not acm.check_permission("no_role_user", Permission.READ_CURATED_DATA)
        assert not acm.check_permission("no_role_user", Permission.READ_RAW_DATA)
        assert not acm.check_permission("no_role_user", Permission.MANAGE_USERS)
    
    def test_empty_user_has_no_permissions(self, acm):
        """Test that empty user string has no permissions."""
        assert not acm.check_permission("", Permission.READ_CURATED_DATA)
    
    def test_multiple_roles_aggregate_permissions(self, acm):
        """Test that user with multiple roles has combined permissions."""
        acm.grant_role("multi_user", Role.ANALYST)
        acm.grant_role("multi_user", Role.AUDITOR)
        
        # Should have permissions from both roles
        assert acm.check_permission("multi_user", Permission.READ_CURATED_DATA)  # From analyst
        assert acm.check_permission("multi_user", Permission.CREATE_ANALYTICS_VIEWS)  # From analyst
        assert acm.check_permission("multi_user", Permission.READ_AUDIT_LOGS)  # From auditor
        assert acm.check_permission("multi_user", Permission.READ_PII)  # From auditor


class TestGetUserRoles:
    """Tests for getting user roles."""
    
    def test_get_roles_for_user_with_roles(self, acm):
        """Test getting roles for user with assigned roles."""
        acm.grant_role("henry", Role.ANALYST)
        acm.grant_role("henry", Role.AUDITOR)
        
        roles = acm.get_user_roles("henry")
        assert len(roles) == 2
        assert Role.ANALYST in roles
        assert Role.AUDITOR in roles
    
    def test_get_roles_for_user_without_roles(self, acm):
        """Test getting roles for user without roles."""
        roles = acm.get_user_roles("no_roles")
        assert len(roles) == 0
        assert isinstance(roles, set)
    
    def test_get_roles_returns_copy(self, acm):
        """Test that get_user_roles returns a copy, not reference."""
        acm.grant_role("iris", Role.ANALYST)
        
        roles1 = acm.get_user_roles("iris")
        roles1.add(Role.ADMIN)  # Modify the returned set
        
        roles2 = acm.get_user_roles("iris")
        # Original should be unchanged
        assert len(roles2) == 1
        assert Role.ANALYST in roles2
        assert Role.ADMIN not in roles2


class TestGetUserPermissions:
    """Tests for getting user permissions."""
    
    def test_get_permissions_for_analyst(self, acm_with_users):
        """Test getting all permissions for analyst role."""
        perms = acm_with_users.get_user_permissions("analyst_user")
        
        assert Permission.READ_CURATED_DATA in perms
        assert Permission.READ_ANALYTICS_VIEWS in perms
        assert Permission.CREATE_ANALYTICS_VIEWS in perms
        assert Permission.READ_QUALITY_REPORTS in perms
        assert Permission.READ_MODEL_PREDICTIONS in perms
        
        # Should not have write permissions
        assert Permission.WRITE_CURATED_DATA not in perms
        assert Permission.MANAGE_USERS not in perms
    
    def test_get_permissions_for_user_without_roles(self, acm):
        """Test getting permissions for user without roles."""
        perms = acm.get_user_permissions("no_roles")
        assert len(perms) == 0
        assert isinstance(perms, set)
    
    def test_get_permissions_aggregates_multiple_roles(self, acm):
        """Test that permissions are aggregated from multiple roles."""
        acm.grant_role("jack", Role.ANALYST)
        acm.grant_role("jack", Role.DATA_ENGINEER)
        
        perms = acm.get_user_permissions("jack")
        
        # Should have permissions from both roles
        assert Permission.READ_CURATED_DATA in perms  # Both roles
        assert Permission.CREATE_ANALYTICS_VIEWS in perms  # Analyst
        assert Permission.RUN_ETL_PIPELINE in perms  # Data engineer
        assert Permission.WRITE_RAW_DATA in perms  # Data engineer


class TestListUsers:
    """Tests for listing users."""
    
    def test_list_users_with_roles(self, acm_with_users):
        """Test listing all users with assigned roles."""
        users = acm_with_users.list_users()
        
        assert len(users) == 4
        assert "admin_user" in users
        assert "engineer_user" in users
        assert "analyst_user" in users
        assert "auditor_user" in users
    
    def test_list_users_empty(self, acm):
        """Test listing users when none have roles."""
        users = acm.list_users()
        assert len(users) == 0
        assert isinstance(users, list)
    
    def test_list_users_after_revoke(self, acm):
        """Test that users are removed from list after all roles revoked."""
        acm.grant_role("kate", Role.ANALYST)
        acm.grant_role("leo", Role.AUDITOR)
        
        users = acm.list_users()
        assert len(users) == 2
        
        acm.revoke_role("kate", Role.ANALYST)
        
        users = acm.list_users()
        assert len(users) == 1
        assert "leo" in users
        assert "kate" not in users


class TestGetRolePermissions:
    """Tests for getting role permissions."""
    
    def test_get_admin_role_permissions(self, acm):
        """Test getting all permissions for admin role."""
        perms = acm.get_role_permissions(Role.ADMIN)
        
        # Admin should have all permissions
        assert len(perms) > 20
        assert Permission.MANAGE_USERS in perms
        assert Permission.READ_PII in perms
        assert Permission.WRITE_CURATED_DATA in perms
    
    def test_get_analyst_role_permissions(self, acm):
        """Test getting permissions for analyst role."""
        perms = acm.get_role_permissions(Role.ANALYST)
        
        assert Permission.READ_CURATED_DATA in perms
        assert Permission.READ_ANALYTICS_VIEWS in perms
        assert Permission.CREATE_ANALYTICS_VIEWS in perms
        
        # Should not have write or admin permissions
        assert Permission.WRITE_CURATED_DATA not in perms
        assert Permission.MANAGE_USERS not in perms
    
    def test_get_role_permissions_returns_copy(self, acm):
        """Test that get_role_permissions returns a copy."""
        perms1 = acm.get_role_permissions(Role.ANALYST)
        perms1.add(Permission.MANAGE_USERS)  # Modify the returned set
        
        perms2 = acm.get_role_permissions(Role.ANALYST)
        # Original should be unchanged
        assert Permission.MANAGE_USERS not in perms2
    
    def test_get_role_permissions_invalid_role_raises_error(self, acm):
        """Test that invalid role raises ValueError."""
        with pytest.raises(ValueError, match="Invalid role"):
            acm.get_role_permissions("invalid_role")


class TestHasAnyPermission:
    """Tests for checking if user has any of specified permissions."""
    
    def test_has_any_permission_with_one_match(self, acm_with_users):
        """Test when user has one of the specified permissions."""
        result = acm_with_users.has_any_permission(
            "analyst_user",
            [Permission.READ_CURATED_DATA, Permission.WRITE_CURATED_DATA]
        )
        assert result is True
    
    def test_has_any_permission_with_multiple_matches(self, acm_with_users):
        """Test when user has multiple specified permissions."""
        result = acm_with_users.has_any_permission(
            "admin_user",
            [Permission.READ_CURATED_DATA, Permission.WRITE_CURATED_DATA, Permission.MANAGE_USERS]
        )
        assert result is True
    
    def test_has_any_permission_with_no_matches(self, acm_with_users):
        """Test when user has none of the specified permissions."""
        result = acm_with_users.has_any_permission(
            "analyst_user",
            [Permission.WRITE_CURATED_DATA, Permission.MANAGE_USERS, Permission.RUN_ETL_PIPELINE]
        )
        assert result is False
    
    def test_has_any_permission_empty_list(self, acm_with_users):
        """Test with empty permission list."""
        result = acm_with_users.has_any_permission("analyst_user", [])
        assert result is False


class TestHasAllPermissions:
    """Tests for checking if user has all specified permissions."""
    
    def test_has_all_permissions_with_all_matches(self, acm_with_users):
        """Test when user has all specified permissions."""
        result = acm_with_users.has_all_permissions(
            "admin_user",
            [Permission.READ_CURATED_DATA, Permission.WRITE_CURATED_DATA, Permission.MANAGE_USERS]
        )
        assert result is True
    
    def test_has_all_permissions_with_partial_matches(self, acm_with_users):
        """Test when user has only some of the specified permissions."""
        result = acm_with_users.has_all_permissions(
            "analyst_user",
            [Permission.READ_CURATED_DATA, Permission.WRITE_CURATED_DATA]
        )
        assert result is False
    
    def test_has_all_permissions_with_no_matches(self, acm_with_users):
        """Test when user has none of the specified permissions."""
        result = acm_with_users.has_all_permissions(
            "analyst_user",
            [Permission.WRITE_CURATED_DATA, Permission.MANAGE_USERS]
        )
        assert result is False
    
    def test_has_all_permissions_empty_list(self, acm_with_users):
        """Test with empty permission list."""
        result = acm_with_users.has_all_permissions("analyst_user", [])
        assert result is True  # Vacuous truth: all of zero permissions are satisfied


class TestRolePermissionMappings:
    """Tests for role-permission mapping configuration."""
    
    def test_all_roles_have_mappings(self):
        """Test that all roles have permission mappings defined."""
        for role in Role:
            assert role in ROLE_PERMISSIONS
            assert isinstance(ROLE_PERMISSIONS[role], set)
    
    def test_admin_has_most_permissions(self):
        """Test that admin role has the most permissions."""
        admin_perms = len(ROLE_PERMISSIONS[Role.ADMIN])
        
        for role in Role:
            if role != Role.ADMIN:
                assert len(ROLE_PERMISSIONS[role]) <= admin_perms
    
    def test_analyst_cannot_write_data(self):
        """Test that analyst role has no write permissions to data zones."""
        analyst_perms = ROLE_PERMISSIONS[Role.ANALYST]
        
        assert Permission.WRITE_RAW_DATA not in analyst_perms
        assert Permission.WRITE_CLEANED_DATA not in analyst_perms
        assert Permission.WRITE_CURATED_DATA not in analyst_perms
    
    def test_auditor_cannot_modify_data(self):
        """Test that auditor role has no modification permissions."""
        auditor_perms = ROLE_PERMISSIONS[Role.AUDITOR]
        
        assert Permission.WRITE_RAW_DATA not in auditor_perms
        assert Permission.WRITE_CLEANED_DATA not in auditor_perms
        assert Permission.WRITE_CURATED_DATA not in auditor_perms
        assert Permission.RUN_ETL_PIPELINE not in auditor_perms
        assert Permission.MANAGE_USERS not in auditor_perms
    
    def test_data_engineer_has_etl_permissions(self):
        """Test that data engineer has necessary ETL permissions."""
        engineer_perms = ROLE_PERMISSIONS[Role.DATA_ENGINEER]
        
        assert Permission.READ_RAW_DATA in engineer_perms
        assert Permission.WRITE_RAW_DATA in engineer_perms
        assert Permission.READ_CLEANED_DATA in engineer_perms
        assert Permission.WRITE_CLEANED_DATA in engineer_perms
        assert Permission.RUN_ETL_PIPELINE in engineer_perms
        assert Permission.MODIFY_ETL_CONFIG in engineer_perms


class TestAccessControlScenarios:
    """Integration tests for realistic access control scenarios."""
    
    def test_unauthorized_access_denied(self, acm_with_users):
        """Test that unauthorized access is properly denied."""
        # Analyst tries to run ETL pipeline
        assert not acm_with_users.check_permission("analyst_user", Permission.RUN_ETL_PIPELINE)
        
        # Analyst tries to access PII
        assert not acm_with_users.check_permission("analyst_user", Permission.READ_PII)
        
        # Data engineer tries to manage users
        assert not acm_with_users.check_permission("engineer_user", Permission.MANAGE_USERS)
    
    def test_authorized_access_granted(self, acm_with_users):
        """Test that authorized access is properly granted."""
        # Admin can do everything
        assert acm_with_users.check_permission("admin_user", Permission.MANAGE_USERS)
        assert acm_with_users.check_permission("admin_user", Permission.RUN_ETL_PIPELINE)
        assert acm_with_users.check_permission("admin_user", Permission.READ_PII)
        
        # Data engineer can run ETL
        assert acm_with_users.check_permission("engineer_user", Permission.RUN_ETL_PIPELINE)
        
        # Analyst can read analytics
        assert acm_with_users.check_permission("analyst_user", Permission.READ_ANALYTICS_VIEWS)
        
        # Auditor can read audit logs
        assert acm_with_users.check_permission("auditor_user", Permission.READ_AUDIT_LOGS)
    
    def test_role_change_updates_permissions(self, acm):
        """Test that changing roles updates permissions correctly."""
        acm.grant_role("mike", Role.ANALYST)
        
        # Initially cannot run ETL
        assert not acm.check_permission("mike", Permission.RUN_ETL_PIPELINE)
        
        # Promote to data engineer
        acm.grant_role("mike", Role.DATA_ENGINEER)
        
        # Now can run ETL
        assert acm.check_permission("mike", Permission.RUN_ETL_PIPELINE)
        
        # Still has analyst permissions
        assert acm.check_permission("mike", Permission.CREATE_ANALYTICS_VIEWS)
    
    def test_role_revocation_removes_permissions(self, acm):
        """Test that revoking role removes associated permissions."""
        acm.grant_role("nancy", Role.DATA_ENGINEER)
        
        # Initially can run ETL
        assert acm.check_permission("nancy", Permission.RUN_ETL_PIPELINE)
        
        # Revoke role
        acm.revoke_role("nancy", Role.DATA_ENGINEER)
        
        # No longer can run ETL
        assert not acm.check_permission("nancy", Permission.RUN_ETL_PIPELINE)
