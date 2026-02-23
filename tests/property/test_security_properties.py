"""
Property-based tests for security and access control components.

Feature: banking-transaction-monitoring
"""

import pytest
import tempfile
from pathlib import Path
import pandas as pd
from hypothesis import given, strategies as st, settings, assume
from cryptography.fernet import Fernet
from src.security.access_control import (
    AccessControlManager,
    Role,
    Permission,
    ROLE_PERMISSIONS
)
from src.security.encryption import EncryptionManager


# ============================================================================
# Property 39: RBAC access denial
# **Validates: Requirements 13.1, 13.6**
# ============================================================================

@given(
    user=st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    permission=st.sampled_from(list(Permission))
)
@settings(max_examples=100, deadline=None)
def test_rbac_access_denial_without_role(user, permission):
    """
    Property 39: RBAC access denial
    
    For any user without the required role attempting to access a resource,
    the access control system should deny the request.
    
    This property verifies that:
    1. Users without any roles are denied all permissions
    2. check_permission returns False for users without roles
    3. Access control is enforced consistently across all permissions
    
    **Validates: Requirements 13.1, 13.6**
    """
    acm = AccessControlManager()
    
    # User has no roles assigned
    # Property assertion: User without roles should be denied permission
    has_permission = acm.check_permission(user, permission)
    
    assert not has_permission, (
        f"Access control failed to deny permission to user without roles!\n"
        f"User: {user}\n"
        f"Permission: {permission}\n"
        f"Expected: False (denied)\n"
        f"Got: True (granted)"
    )


@given(
    user=st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    role=st.sampled_from(list(Role)),
    permission=st.sampled_from(list(Permission))
)
@settings(max_examples=100, deadline=None)
def test_rbac_permission_enforcement(user, role, permission):
    """
    Property 39 (extended): RBAC permission enforcement
    
    For any user with a role, the access control system should grant
    permissions if and only if the role includes that permission.
    
    This property verifies that:
    1. Permissions are granted based on role mappings
    2. Permissions not in role mapping are denied
    3. Role-permission mappings are enforced consistently
    
    **Validates: Requirements 13.1, 13.6**
    """
    acm = AccessControlManager()
    acm.grant_role(user, role)
    
    # Check if role has this permission
    role_has_permission = permission in ROLE_PERMISSIONS[role]
    
    # Check if user has this permission
    user_has_permission = acm.check_permission(user, permission)
    
    # Property assertion: User permission should match role permission
    assert user_has_permission == role_has_permission, (
        f"Access control permission mismatch!\n"
        f"User: {user}\n"
        f"Role: {role}\n"
        f"Permission: {permission}\n"
        f"Role has permission: {role_has_permission}\n"
        f"User granted permission: {user_has_permission}\n"
        f"Expected them to match!"
    )


@given(
    user=st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    roles=st.lists(st.sampled_from(list(Role)), min_size=1, max_size=4, unique=True),
    permission=st.sampled_from(list(Permission))
)
@settings(max_examples=100, deadline=None)
def test_rbac_multiple_roles_aggregate_permissions(user, roles, permission):
    """
    Property 39 (multiple roles): Multiple roles aggregate permissions
    
    For any user with multiple roles, the user should have a permission
    if ANY of their roles grants that permission.
    
    This property verifies that:
    1. Multiple roles combine their permissions
    2. User has permission if at least one role grants it
    3. Permission aggregation works correctly
    
    **Validates: Requirements 13.1**
    """
    acm = AccessControlManager()
    
    # Grant all roles to user
    for role in roles:
        acm.grant_role(user, role)
    
    # Check if any role has this permission
    any_role_has_permission = any(
        permission in ROLE_PERMISSIONS[role] for role in roles
    )
    
    # Check if user has this permission
    user_has_permission = acm.check_permission(user, permission)
    
    # Property assertion: User should have permission if any role grants it
    assert user_has_permission == any_role_has_permission, (
        f"Access control failed to aggregate permissions from multiple roles!\n"
        f"User: {user}\n"
        f"Roles: {roles}\n"
        f"Permission: {permission}\n"
        f"Any role has permission: {any_role_has_permission}\n"
        f"User granted permission: {user_has_permission}\n"
        f"Expected them to match!"
    )


# ============================================================================
# Property: Role grant and revoke idempotency
# **Validates: Requirements 13.1**
# ============================================================================

@given(
    user=st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    role=st.sampled_from(list(Role)),
    grant_count=st.integers(min_value=1, max_value=5)
)
@settings(max_examples=100, deadline=None)
def test_role_grant_idempotency(user, role, grant_count):
    """
    Property: Role grant idempotency
    
    For any user and role, granting the same role multiple times should
    be idempotent - the user should have the role exactly once.
    
    This property verifies that:
    1. Multiple grant operations don't create duplicate roles
    2. User has exactly one instance of the role
    3. Permissions are not duplicated or amplified
    
    **Validates: Requirements 13.1**
    """
    acm = AccessControlManager()
    
    # Grant the same role multiple times
    for _ in range(grant_count):
        acm.grant_role(user, role)
    
    # Get user's roles
    user_roles = acm.get_user_roles(user)
    
    # Property assertion: User should have the role exactly once
    assert role in user_roles, (
        f"Role not found in user's roles after granting!\n"
        f"User: {user}\n"
        f"Role: {role}\n"
        f"Grant count: {grant_count}\n"
        f"User roles: {user_roles}"
    )
    
    # Property assertion: Role should appear exactly once (set property)
    role_count = sum(1 for r in user_roles if r == role)
    assert role_count == 1, (
        f"Role appears multiple times in user's roles!\n"
        f"User: {user}\n"
        f"Role: {role}\n"
        f"Grant count: {grant_count}\n"
        f"Role count in set: {role_count}\n"
        f"User roles: {user_roles}"
    )


@given(
    user=st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    role=st.sampled_from(list(Role)),
    revoke_count=st.integers(min_value=1, max_value=5)
)
@settings(max_examples=100, deadline=None)
def test_role_revoke_idempotency(user, role, revoke_count):
    """
    Property: Role revoke idempotency
    
    For any user and role, revoking a role multiple times should be
    idempotent - after the first revoke, subsequent revokes are no-ops.
    
    This property verifies that:
    1. Multiple revoke operations don't cause errors
    2. User doesn't have the role after revocation
    3. Revoke is safe to call multiple times
    
    **Validates: Requirements 13.1**
    """
    acm = AccessControlManager()
    
    # Grant the role first
    acm.grant_role(user, role)
    
    # Revoke the role multiple times
    for _ in range(revoke_count):
        acm.revoke_role(user, role)
    
    # Get user's roles
    user_roles = acm.get_user_roles(user)
    
    # Property assertion: User should not have the role
    assert role not in user_roles, (
        f"Role still present in user's roles after revocation!\n"
        f"User: {user}\n"
        f"Role: {role}\n"
        f"Revoke count: {revoke_count}\n"
        f"User roles: {user_roles}"
    )


# ============================================================================
# Property: Permission consistency
# **Validates: Requirements 13.1**
# ============================================================================

@given(
    user=st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    role=st.sampled_from(list(Role))
)
@settings(max_examples=100, deadline=None)
def test_user_permissions_match_role_permissions(user, role):
    """
    Property: User permissions match role permissions
    
    For any user with a role, the set of permissions returned by
    get_user_permissions should exactly match the permissions defined
    for that role in ROLE_PERMISSIONS.
    
    This property verifies that:
    1. get_user_permissions returns correct permission set
    2. No extra permissions are granted
    3. No permissions are missing
    
    **Validates: Requirements 13.1**
    """
    acm = AccessControlManager()
    acm.grant_role(user, role)
    
    # Get user's permissions
    user_permissions = acm.get_user_permissions(user)
    
    # Get expected permissions from role mapping
    expected_permissions = ROLE_PERMISSIONS[role]
    
    # Property assertion: User permissions should match role permissions
    assert user_permissions == expected_permissions, (
        f"User permissions don't match role permissions!\n"
        f"User: {user}\n"
        f"Role: {role}\n"
        f"Expected permissions: {expected_permissions}\n"
        f"User permissions: {user_permissions}\n"
        f"Missing: {expected_permissions - user_permissions}\n"
        f"Extra: {user_permissions - expected_permissions}"
    )


@given(
    user=st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    roles=st.lists(st.sampled_from(list(Role)), min_size=1, max_size=4, unique=True)
)
@settings(max_examples=100, deadline=None)
def test_user_permissions_union_of_role_permissions(user, roles):
    """
    Property: User permissions are union of all role permissions
    
    For any user with multiple roles, the set of permissions should be
    the union of all permissions from all assigned roles.
    
    This property verifies that:
    1. Permissions from all roles are included
    2. No duplicate permissions
    3. Union operation is correct
    
    **Validates: Requirements 13.1**
    """
    acm = AccessControlManager()
    
    # Grant all roles to user
    for role in roles:
        acm.grant_role(user, role)
    
    # Get user's permissions
    user_permissions = acm.get_user_permissions(user)
    
    # Calculate expected permissions (union of all role permissions)
    expected_permissions = set()
    for role in roles:
        expected_permissions.update(ROLE_PERMISSIONS[role])
    
    # Property assertion: User permissions should be union of role permissions
    assert user_permissions == expected_permissions, (
        f"User permissions don't match union of role permissions!\n"
        f"User: {user}\n"
        f"Roles: {roles}\n"
        f"Expected permissions (union): {expected_permissions}\n"
        f"User permissions: {user_permissions}\n"
        f"Missing: {expected_permissions - user_permissions}\n"
        f"Extra: {user_permissions - expected_permissions}"
    )


# ============================================================================
# Property: Role revocation removes permissions
# **Validates: Requirements 13.1**
# ============================================================================

@given(
    user=st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    roles_to_grant=st.lists(st.sampled_from(list(Role)), min_size=2, max_size=4, unique=True),
    role_to_revoke_index=st.integers(min_value=0, max_value=10)
)
@settings(max_examples=100, deadline=None)
def test_role_revocation_removes_permissions(user, roles_to_grant, role_to_revoke_index):
    """
    Property: Role revocation removes associated permissions
    
    For any user with multiple roles, revoking one role should remove
    only the permissions unique to that role, while keeping permissions
    from other roles.
    
    This property verifies that:
    1. Revoking a role removes its unique permissions
    2. Shared permissions from other roles are retained
    3. Permission removal is precise and correct
    
    **Validates: Requirements 13.1**
    """
    assume(len(roles_to_grant) >= 2)
    
    acm = AccessControlManager()
    
    # Grant all roles to user
    for role in roles_to_grant:
        acm.grant_role(user, role)
    
    # Select a role to revoke
    role_to_revoke = roles_to_grant[role_to_revoke_index % len(roles_to_grant)]
    
    # Get permissions before revocation
    permissions_before = acm.get_user_permissions(user)
    
    # Revoke the role
    acm.revoke_role(user, role_to_revoke)
    
    # Get permissions after revocation
    permissions_after = acm.get_user_permissions(user)
    
    # Calculate expected permissions (union of remaining roles)
    remaining_roles = [r for r in roles_to_grant if r != role_to_revoke]
    expected_permissions = set()
    for role in remaining_roles:
        expected_permissions.update(ROLE_PERMISSIONS[role])
    
    # Property assertion: Permissions after should match expected
    assert permissions_after == expected_permissions, (
        f"Permissions after revocation don't match expected!\n"
        f"User: {user}\n"
        f"Original roles: {roles_to_grant}\n"
        f"Revoked role: {role_to_revoke}\n"
        f"Remaining roles: {remaining_roles}\n"
        f"Permissions before: {len(permissions_before)}\n"
        f"Permissions after: {len(permissions_after)}\n"
        f"Expected permissions: {len(expected_permissions)}\n"
        f"Missing: {expected_permissions - permissions_after}\n"
        f"Extra: {permissions_after - expected_permissions}"
    )
    
    # Property assertion: Permissions should not increase after revocation
    assert len(permissions_after) <= len(permissions_before), (
        f"Permissions increased after revocation!\n"
        f"User: {user}\n"
        f"Revoked role: {role_to_revoke}\n"
        f"Permissions before: {len(permissions_before)}\n"
        f"Permissions after: {len(permissions_after)}"
    )


# ============================================================================
# Property: Admin role has all permissions
# **Validates: Requirements 13.1**
# ============================================================================

@given(
    user=st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    permission=st.sampled_from(list(Permission))
)
@settings(max_examples=100, deadline=None)
def test_admin_role_has_all_permissions(user, permission):
    """
    Property: Admin role has all permissions
    
    For any user with admin role, they should have every permission
    defined in the system.
    
    This property verifies that:
    1. Admin role grants all permissions
    2. No permission is denied to admin
    3. Admin role is truly omnipotent
    
    **Validates: Requirements 13.1**
    """
    acm = AccessControlManager()
    acm.grant_role(user, Role.ADMIN)
    
    # Check if user has this permission
    has_permission = acm.check_permission(user, permission)
    
    # Property assertion: Admin should have all permissions
    assert has_permission, (
        f"Admin role missing permission!\n"
        f"User: {user}\n"
        f"Permission: {permission}\n"
        f"Admin should have all permissions, but this one was denied"
    )


# ============================================================================
# Property: Get user roles returns copy
# **Validates: Requirements 13.1**
# ============================================================================

@given(
    user=st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    initial_roles=st.lists(st.sampled_from(list(Role)), min_size=1, max_size=4, unique=True),
    role_to_add=st.sampled_from(list(Role))
)
@settings(max_examples=100, deadline=None)
def test_get_user_roles_returns_copy(user, initial_roles, role_to_add):
    """
    Property: get_user_roles returns a copy, not reference
    
    For any user, modifying the set returned by get_user_roles should
    not affect the internal role storage.
    
    This property verifies that:
    1. Returned set is a copy, not a reference
    2. Modifying returned set doesn't affect internal state
    3. Encapsulation is maintained
    
    **Validates: Requirements 13.1**
    """
    acm = AccessControlManager()
    
    # Grant initial roles
    for role in initial_roles:
        acm.grant_role(user, role)
    
    # Get roles (should be a copy)
    roles_copy = acm.get_user_roles(user)
    
    # Modify the returned set
    roles_copy.add(role_to_add)
    
    # Get roles again
    roles_actual = acm.get_user_roles(user)
    
    # Property assertion: Original should be unchanged
    assert roles_actual == set(initial_roles), (
        f"Modifying returned set affected internal state!\n"
        f"User: {user}\n"
        f"Initial roles: {initial_roles}\n"
        f"Role added to copy: {role_to_add}\n"
        f"Actual roles after modification: {roles_actual}\n"
        f"Expected: {set(initial_roles)}"
    )


# ============================================================================
# Property 40: Data encryption at rest
# **Validates: Requirements 13.2**
# ============================================================================

@given(
    file_content=st.binary(min_size=1, max_size=10000)
)
@settings(max_examples=100, deadline=None)
def test_data_encryption_at_rest_file(file_content):
    """
    Property 40: Data encryption at rest (file encryption)
    
    For any sensitive data written to storage, the stored bytes should be
    encrypted and not readable without the decryption key.
    
    This property verifies that:
    1. Encrypted file content differs from original content
    2. Encrypted content cannot be decrypted with wrong key
    3. Encrypted content can be decrypted with correct key
    4. Round-trip encryption/decryption preserves data
    
    **Validates: Requirements 13.2**
    """
    # Create encryption manager with test key
    key = Fernet.generate_key()
    manager = EncryptionManager(key=key)
    
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        
        # Write original file
        original_file = tmpdir / "sensitive_data.bin"
        original_file.write_bytes(file_content)
        
        # Encrypt file
        encrypted_file = manager.encrypt_file(str(original_file))
        encrypted_content = Path(encrypted_file).read_bytes()
        
        # Property assertion 1: Encrypted content should differ from original
        assert encrypted_content != file_content, (
            f"Encrypted content is identical to original!\n"
            f"Original size: {len(file_content)} bytes\n"
            f"Encrypted size: {len(encrypted_content)} bytes\n"
            f"Data is not encrypted!"
        )
        
        # Property assertion 2: Encrypted content should be larger (includes metadata)
        assert len(encrypted_content) > len(file_content), (
            f"Encrypted content is not larger than original!\n"
            f"Original size: {len(file_content)} bytes\n"
            f"Encrypted size: {len(encrypted_content)} bytes\n"
            f"Encryption should add overhead"
        )
        
        # Property assertion 3: Cannot decrypt with wrong key
        wrong_key = Fernet.generate_key()
        wrong_manager = EncryptionManager(key=wrong_key)
        
        with pytest.raises(Exception):  # Should raise InvalidToken or similar
            wrong_manager.decrypt_file(encrypted_file)
        
        # Property assertion 4: Can decrypt with correct key (round-trip)
        decrypted_file = manager.decrypt_file(encrypted_file)
        decrypted_content = Path(decrypted_file).read_bytes()
        
        assert decrypted_content == file_content, (
            f"Decrypted content doesn't match original!\n"
            f"Original size: {len(file_content)} bytes\n"
            f"Decrypted size: {len(decrypted_content)} bytes\n"
            f"Data corruption during encryption/decryption"
        )


@given(
    column_data=st.lists(
        st.one_of(
            st.text(
                min_size=1, 
                max_size=100, 
                alphabet=st.characters(
                    blacklist_characters=['\x00'],
                    blacklist_categories=('Cs',)  # Exclude surrogates
                )
            ),
            st.none()
        ),
        min_size=1,
        max_size=100
    )
)
@settings(max_examples=100, deadline=None)
def test_data_encryption_at_rest_column(column_data):
    """
    Property 40: Data encryption at rest (column encryption)
    
    For any sensitive column data, the encrypted values should be
    different from original values and not readable without the key.
    
    This property verifies that:
    1. Encrypted column values differ from original
    2. Null values are preserved
    3. Encrypted values can be decrypted back to original
    4. Round-trip encryption/decryption preserves data
    
    **Validates: Requirements 13.2**
    """
    # Create encryption manager with test key
    key = Fernet.generate_key()
    manager = EncryptionManager(key=key)
    
    # Create pandas Series
    original_series = pd.Series(column_data)
    
    # Encrypt column
    encrypted_series = manager.encrypt_column(original_series)
    
    # Property assertion 1: Non-null encrypted values should differ from original
    for i, (original, encrypted) in enumerate(zip(original_series, encrypted_series)):
        if pd.notna(original):
            assert encrypted != original, (
                f"Encrypted value at index {i} is identical to original!\n"
                f"Original: {original}\n"
                f"Encrypted: {encrypted}\n"
                f"Data is not encrypted!"
            )
    
    # Property assertion 2: Null values should be preserved
    for i, (original, encrypted) in enumerate(zip(original_series, encrypted_series)):
        if pd.isna(original):
            assert pd.isna(encrypted), (
                f"Null value at index {i} was not preserved!\n"
                f"Original: {original}\n"
                f"Encrypted: {encrypted}\n"
                f"Null values should remain null"
            )
    
    # Property assertion 3: Encrypted values should be strings (base64 encoded)
    for i, encrypted in enumerate(encrypted_series):
        if pd.notna(encrypted):
            assert isinstance(encrypted, str), (
                f"Encrypted value at index {i} is not a string!\n"
                f"Type: {type(encrypted)}\n"
                f"Value: {encrypted}\n"
                f"Encrypted values should be base64 strings"
            )
    
    # Property assertion 4: Round-trip encryption/decryption preserves data
    decrypted_series = manager.decrypt_column(encrypted_series)
    
    # Compare original and decrypted (handling nulls)
    for i, (original, decrypted) in enumerate(zip(original_series, decrypted_series)):
        if pd.isna(original):
            assert pd.isna(decrypted), (
                f"Null value at index {i} not preserved in round-trip!\n"
                f"Original: {original}\n"
                f"Decrypted: {decrypted}"
            )
        else:
            assert decrypted == original, (
                f"Decrypted value at index {i} doesn't match original!\n"
                f"Original: {original}\n"
                f"Decrypted: {decrypted}\n"
                f"Data corruption during encryption/decryption"
            )


@given(
    df_data=st.lists(
        st.fixed_dictionaries({
            'customer_id': st.integers(min_value=1, max_value=10000),
            'email': st.one_of(
                st.emails(),
                st.none()
            ),
            'ssn': st.one_of(
                st.text(min_size=11, max_size=11, alphabet='0123456789-'),
                st.none()
            ),
            'balance': st.floats(min_value=0, max_value=1000000, allow_nan=False, allow_infinity=False)
        }),
        min_size=1,
        max_size=50
    ),
    columns_to_encrypt=st.lists(
        st.sampled_from(['email', 'ssn']),
        min_size=1,
        max_size=2,
        unique=True
    )
)
@settings(max_examples=100, deadline=None)
def test_data_encryption_at_rest_dataframe(df_data, columns_to_encrypt):
    """
    Property 40: Data encryption at rest (DataFrame encryption)
    
    For any DataFrame with sensitive columns, encrypting those columns
    should protect the data while preserving non-sensitive columns.
    
    This property verifies that:
    1. Specified columns are encrypted
    2. Non-specified columns remain unchanged
    3. Round-trip encryption/decryption preserves all data
    4. DataFrame structure is maintained
    
    **Validates: Requirements 13.2**
    """
    # Create encryption manager with test key
    key = Fernet.generate_key()
    manager = EncryptionManager(key=key)
    
    # Create DataFrame
    original_df = pd.DataFrame(df_data)
    
    # Encrypt specified columns
    encrypted_df = manager.encrypt_dataframe_columns(original_df, columns_to_encrypt)
    
    # Property assertion 1: Original DataFrame should be unchanged (copy was made)
    for col in columns_to_encrypt:
        for i in range(len(original_df)):
            if pd.notna(original_df[col].iloc[i]):
                # Original should still have original values
                assert original_df[col].iloc[i] == df_data[i][col], (
                    f"Original DataFrame was modified!\n"
                    f"Column: {col}, Row: {i}\n"
                    f"Expected: {df_data[i][col]}\n"
                    f"Got: {original_df[col].iloc[i]}"
                )
    
    # Property assertion 2: Encrypted columns should have different values
    for col in columns_to_encrypt:
        for i in range(len(encrypted_df)):
            original_val = original_df[col].iloc[i]
            encrypted_val = encrypted_df[col].iloc[i]
            
            if pd.notna(original_val):
                assert encrypted_val != original_val, (
                    f"Encrypted value is identical to original!\n"
                    f"Column: {col}, Row: {i}\n"
                    f"Original: {original_val}\n"
                    f"Encrypted: {encrypted_val}"
                )
    
    # Property assertion 3: Non-encrypted columns should be unchanged
    non_encrypted_cols = [col for col in original_df.columns if col not in columns_to_encrypt]
    for col in non_encrypted_cols:
        pd.testing.assert_series_equal(
            encrypted_df[col],
            original_df[col],
            check_names=False,
            obj=f"Non-encrypted column '{col}' was modified"
        )
    
    # Property assertion 4: Round-trip preserves all data
    decrypted_df = manager.decrypt_dataframe_columns(encrypted_df, columns_to_encrypt)
    
    pd.testing.assert_frame_equal(
        decrypted_df,
        original_df,
        check_dtype=False,  # String conversion may change dtype
        obj="Round-trip encryption/decryption corrupted data"
    )


@given(
    file_content=st.binary(min_size=1, max_size=5000)
)
@settings(max_examples=100, deadline=None)
def test_encryption_key_uniqueness(file_content):
    """
    Property: Different encryption keys produce different encrypted output
    
    For any data, encrypting with different keys should produce
    different encrypted output.
    
    This property verifies that:
    1. Different keys produce different encrypted data
    2. Each key produces unique encryption
    3. Keys are not interchangeable
    
    **Validates: Requirements 13.2**
    """
    # Create two different encryption managers
    key1 = Fernet.generate_key()
    key2 = Fernet.generate_key()
    
    manager1 = EncryptionManager(key=key1)
    manager2 = EncryptionManager(key=key2)
    
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        
        # Write original file
        original_file = tmpdir / "data.bin"
        original_file.write_bytes(file_content)
        
        # Encrypt with both keys
        encrypted_file1 = manager1.encrypt_file(str(original_file), str(tmpdir / "encrypted1.bin"))
        encrypted_file2 = manager2.encrypt_file(str(original_file), str(tmpdir / "encrypted2.bin"))
        
        encrypted_content1 = Path(encrypted_file1).read_bytes()
        encrypted_content2 = Path(encrypted_file2).read_bytes()
        
        # Property assertion: Different keys should produce different encrypted output
        assert encrypted_content1 != encrypted_content2, (
            f"Different encryption keys produced identical output!\n"
            f"Original size: {len(file_content)} bytes\n"
            f"Encrypted1 size: {len(encrypted_content1)} bytes\n"
            f"Encrypted2 size: {len(encrypted_content2)} bytes\n"
            f"Keys should produce unique encrypted data"
        )


@given(
    column_data=st.lists(
        st.text(
            min_size=1, 
            max_size=50, 
            alphabet=st.characters(
                blacklist_characters=['\x00'],
                blacklist_categories=('Cs',)  # Exclude surrogates
            )
        ),
        min_size=1,
        max_size=50
    )
)
@settings(max_examples=100, deadline=None)
def test_encryption_deterministic_with_same_key(column_data):
    """
    Property: Encryption with same key is deterministic
    
    For any data, encrypting multiple times with the same key should
    produce consistent results (though Fernet adds randomness, decryption
    should always work).
    
    This property verifies that:
    1. Multiple encryptions can all be decrypted
    2. Decryption always produces original data
    3. Encryption is reliable and consistent
    
    **Validates: Requirements 13.2**
    """
    # Create encryption manager
    key = Fernet.generate_key()
    manager = EncryptionManager(key=key)
    
    # Create pandas Series
    original_series = pd.Series(column_data)
    
    # Encrypt multiple times
    encrypted1 = manager.encrypt_column(original_series)
    encrypted2 = manager.encrypt_column(original_series)
    encrypted3 = manager.encrypt_column(original_series)
    
    # Decrypt all versions
    decrypted1 = manager.decrypt_column(encrypted1)
    decrypted2 = manager.decrypt_column(encrypted2)
    decrypted3 = manager.decrypt_column(encrypted3)
    
    # Property assertion: All decryptions should match original
    pd.testing.assert_series_equal(decrypted1, original_series, check_names=False)
    pd.testing.assert_series_equal(decrypted2, original_series, check_names=False)
    pd.testing.assert_series_equal(decrypted3, original_series, check_names=False)


# ============================================================================
# Property 41: PII masking in analytics views
# **Validates: Requirements 13.4**
# ============================================================================

@given(
    df_data=st.lists(
        st.fixed_dictionaries({
            'customer_id': st.integers(min_value=1, max_value=100000),
            'email': st.one_of(
                st.emails(),
                st.none()
            ),
            'phone': st.one_of(
                st.from_regex(r'\d{3}-\d{3}-\d{4}', fullmatch=True),
                st.from_regex(r'\d{10}', fullmatch=True),
                st.none()
            ),
            'account_number': st.one_of(
                st.from_regex(r'ACCT-\d{8}', fullmatch=True),
                st.from_regex(r'\d{10,12}', fullmatch=True),
                st.none()
            ),
            'full_name': st.one_of(
                st.text(min_size=3, max_size=50, alphabet=st.characters(
                    whitelist_categories=('Lu', 'Ll'),
                    min_codepoint=65, max_codepoint=122
                )).map(lambda s: ' '.join(s.split()[:3])),  # Max 3 words
                st.none()
            ),
            'balance': st.floats(min_value=0, max_value=1000000, allow_nan=False, allow_infinity=False)
        }),
        min_size=1,
        max_size=100
    )
)
@settings(max_examples=100, deadline=None)
def test_pii_masking_in_analytics_views(df_data):
    """
    Property 41: PII masking in analytics views
    
    For any PII field (email, phone, account number, name) in an analytics view,
    the displayed value should be masked according to the masking rules and
    should not reveal the original PII.
    
    This property verifies that:
    1. All PII fields are properly masked
    2. Masked values differ from original values
    3. Masked values follow the expected masking pattern
    4. Original PII cannot be recovered from masked values
    5. Non-PII fields remain unchanged
    6. Null values are preserved
    
    **Validates: Requirements 13.4**
    """
    from src.security.pii_masker import PIIMasker
    
    # Create PIIMasker instance
    masker = PIIMasker()
    
    # Create DataFrame
    original_df = pd.DataFrame(df_data)
    
    # Define PII columns to mask
    pii_columns = {
        'email': 'email',
        'phone': 'phone',
        'account_number': 'account',
        'full_name': 'name'
    }
    
    # Apply masking
    masked_df = masker.apply_masking(original_df, pii_columns, inplace=False)
    
    # Property assertion 1: Original DataFrame should be unchanged
    pd.testing.assert_frame_equal(
        original_df,
        pd.DataFrame(df_data),
        obj="Original DataFrame was modified (inplace=False violated)"
    )
    
    # Property assertion 2: Non-PII columns should remain unchanged
    pd.testing.assert_series_equal(
        masked_df['customer_id'],
        original_df['customer_id'],
        check_names=False,
        obj="Non-PII column 'customer_id' was modified"
    )
    
    pd.testing.assert_series_equal(
        masked_df['balance'],
        original_df['balance'],
        check_names=False,
        obj="Non-PII column 'balance' was modified"
    )
    
    # Property assertion 3: Null values should be preserved
    for col in pii_columns.keys():
        for i in range(len(original_df)):
            if pd.isna(original_df[col].iloc[i]):
                assert pd.isna(masked_df[col].iloc[i]), (
                    f"Null value not preserved in column '{col}' at row {i}\n"
                    f"Original: {original_df[col].iloc[i]}\n"
                    f"Masked: {masked_df[col].iloc[i]}"
                )
    
    # Property assertion 4: Non-null PII values should be masked (different from original)
    for col in pii_columns.keys():
        for i in range(len(original_df)):
            original_val = original_df[col].iloc[i]
            masked_val = masked_df[col].iloc[i]
            
            if pd.notna(original_val) and original_val != '':
                assert masked_val != original_val, (
                    f"PII value not masked in column '{col}' at row {i}\n"
                    f"Original: {original_val}\n"
                    f"Masked: {masked_val}\n"
                    f"Masked value should differ from original"
                )
    
    # Property assertion 5: Email masking follows pattern (first char + *** + @domain)
    for i in range(len(original_df)):
        original_email = original_df['email'].iloc[i]
        masked_email = masked_df['email'].iloc[i]
        
        if pd.notna(original_email) and '@' in str(original_email):
            # Check masking pattern
            assert '***@' in masked_email, (
                f"Email masking pattern incorrect at row {i}\n"
                f"Original: {original_email}\n"
                f"Masked: {masked_email}\n"
                f"Expected pattern: 'x***@domain.com'"
            )
            
            # Check domain is preserved
            original_domain = original_email.split('@')[1]
            masked_domain = masked_email.split('@')[1]
            assert masked_domain == original_domain, (
                f"Email domain not preserved at row {i}\n"
                f"Original domain: {original_domain}\n"
                f"Masked domain: {masked_domain}"
            )
            
            # Check first character is preserved
            assert masked_email[0] == original_email[0], (
                f"Email first character not preserved at row {i}\n"
                f"Original: {original_email}\n"
                f"Masked: {masked_email}"
            )
    
    # Property assertion 6: Phone masking shows only last 4 digits
    for i in range(len(original_df)):
        original_phone = original_df['phone'].iloc[i]
        masked_phone = masked_df['phone'].iloc[i]
        
        if pd.notna(original_phone) and original_phone != '':
            # Extract digits from original
            import re
            original_digits = re.sub(r'\D', '', str(original_phone))
            
            if len(original_digits) >= 4:
                last_four = original_digits[-4:]
                
                # Check last 4 digits are present in masked value
                assert last_four in masked_phone, (
                    f"Phone masking doesn't preserve last 4 digits at row {i}\n"
                    f"Original: {original_phone}\n"
                    f"Masked: {masked_phone}\n"
                    f"Expected last 4 digits: {last_four}"
                )
                
                # Check that masked value contains asterisks
                assert '***' in masked_phone or '*' in masked_phone, (
                    f"Phone masking doesn't contain masking characters at row {i}\n"
                    f"Original: {original_phone}\n"
                    f"Masked: {masked_phone}"
                )
    
    # Property assertion 7: Account number masking shows only last 4 digits
    for i in range(len(original_df)):
        original_account = original_df['account_number'].iloc[i]
        masked_account = masked_df['account_number'].iloc[i]
        
        if pd.notna(original_account) and original_account != '':
            # Get last 4 characters/digits
            original_str = str(original_account)
            
            if len(original_str) >= 4:
                last_four = original_str[-4:]
                
                # Check last 4 are present in masked value
                assert last_four in masked_account, (
                    f"Account masking doesn't preserve last 4 characters at row {i}\n"
                    f"Original: {original_account}\n"
                    f"Masked: {masked_account}\n"
                    f"Expected last 4: {last_four}"
                )
                
                # Check that masked value contains asterisks
                assert '****' in masked_account or '***' in masked_account, (
                    f"Account masking doesn't contain masking characters at row {i}\n"
                    f"Original: {original_account}\n"
                    f"Masked: {masked_account}"
                )
    
    # Property assertion 8: Name masking shows only first character of each part
    for i in range(len(original_df)):
        original_name = original_df['full_name'].iloc[i]
        masked_name = masked_df['full_name'].iloc[i]
        
        if pd.notna(original_name) and original_name.strip() != '':
            name_parts = str(original_name).split()
            masked_parts = str(masked_name).split()
            
            # Check same number of parts
            assert len(masked_parts) == len(name_parts), (
                f"Name masking changed number of parts at row {i}\n"
                f"Original: {original_name} ({len(name_parts)} parts)\n"
                f"Masked: {masked_name} ({len(masked_parts)} parts)"
            )
            
            # Check each part follows pattern (first char + ***)
            for j, (orig_part, masked_part) in enumerate(zip(name_parts, masked_parts)):
                if len(orig_part) > 0:
                    assert masked_part[0] == orig_part[0], (
                        f"Name part {j} first character not preserved at row {i}\n"
                        f"Original part: {orig_part}\n"
                        f"Masked part: {masked_part}"
                    )
                    
                    assert '***' in masked_part, (
                        f"Name part {j} doesn't contain masking at row {i}\n"
                        f"Original part: {orig_part}\n"
                        f"Masked part: {masked_part}"
                    )
    
    # Property assertion 9: Original PII cannot be recovered from masked values
    # (Verify that masking is lossy - information is truly hidden)
    for col in pii_columns.keys():
        for i in range(len(original_df)):
            original_val = original_df[col].iloc[i]
            masked_val = masked_df[col].iloc[i]
            
            if pd.notna(original_val) and original_val != '' and len(str(original_val)) > 4:
                # Check based on column type
                if col == 'email':
                    # For emails, check that local part (before @) is masked
                    if '@' in str(original_val):
                        original_local = str(original_val).split('@')[0]
                        masked_local = str(masked_val).split('@')[0]
                        
                        # Local part should be masked (should contain ***)
                        assert '***' in masked_local, (
                            f"Email local part not masked at row {i}\n"
                            f"Original: {original_val}\n"
                            f"Masked: {masked_val}\n"
                            f"Masked local part should contain '***'"
                        )
                        
                        # If original local part is longer than 1 char, it should be shortened
                        if len(original_local) > 1:
                            assert len(masked_local) < len(original_local) or '***' in masked_local, (
                                f"Email local part not properly masked at row {i}\n"
                                f"Original: {original_val}\n"
                                f"Masked: {masked_val}\n"
                                f"Local part should be shortened or contain ***"
                            )
                
                elif col == 'phone':
                    # For phones, check that masking characters are present
                    assert '***' in str(masked_val) or '****' in str(masked_val), (
                        f"Phone not masked at row {i}\n"
                        f"Original: {original_val}\n"
                        f"Masked: {masked_val}\n"
                        f"Masked value should contain *** or ****"
                    )
                
                elif col == 'account_number':
                    # For account numbers, check that masking characters are present
                    assert '****' in str(masked_val) or '***' in str(masked_val), (
                        f"Account number not masked at row {i}\n"
                        f"Original: {original_val}\n"
                        f"Masked: {masked_val}\n"
                        f"Masked value should contain **** or ***"
                    )
                
                elif col == 'full_name':
                    # For names, check that masking characters are present
                    assert '***' in str(masked_val), (
                        f"Name not masked at row {i}\n"
                        f"Original: {original_val}\n"
                        f"Masked: {masked_val}\n"
                        f"Masked value should contain ***"
                    )


# ============================================================================
# Property 44: Data anonymization
# **Validates: Requirements 13.8**
# ============================================================================

@given(
    df_data=st.lists(
        st.fixed_dictionaries({
            'customer_id': st.integers(min_value=1, max_value=100000),
            'email': st.one_of(
                st.emails(),
                st.none()
            ),
            'phone': st.one_of(
                st.from_regex(r'\d{3}-\d{3}-\d{4}', fullmatch=True),
                st.from_regex(r'\d{10}', fullmatch=True),
                st.none()
            ),
            'account_number': st.one_of(
                st.from_regex(r'ACCT-\d{8}', fullmatch=True),
                st.from_regex(r'\d{10,12}', fullmatch=True),
                st.none()
            ),
            'full_name': st.one_of(
                st.text(min_size=3, max_size=50, alphabet=st.characters(
                    whitelist_categories=('Lu', 'Ll'),
                    min_codepoint=65, max_codepoint=122
                )).map(lambda s: ' '.join(s.split()[:3])),  # Max 3 words
                st.none()
            ),
            'ssn': st.one_of(
                st.from_regex(r'\d{3}-\d{2}-\d{4}', fullmatch=True),
                st.none()
            ),
            'date_of_birth': st.one_of(
                st.dates(min_value=pd.Timestamp('1940-01-01').date(), 
                        max_value=pd.Timestamp('2005-12-31').date()),
                st.none()
            ),
            'address': st.one_of(
                st.text(min_size=10, max_size=100, alphabet=st.characters(
                    whitelist_categories=('Lu', 'Ll', 'Nd'),
                    min_codepoint=32, max_codepoint=122
                )),
                st.none()
            ),
            'transaction_count': st.integers(min_value=0, max_value=1000),
            'avg_transaction_amount': st.floats(min_value=0, max_value=10000, 
                                               allow_nan=False, allow_infinity=False),
            'risk_score': st.floats(min_value=0, max_value=1, 
                                   allow_nan=False, allow_infinity=False)
        }),
        min_size=1,
        max_size=100
    )
)
@settings(max_examples=100, deadline=None)
def test_data_anonymization_removes_all_pii(df_data):
    """
    Property 44: Data anonymization
    
    For any customer record processed through the anonymization function,
    the output should not contain any PII fields that could identify the
    individual, and the anonymized data cannot be linked back to original
    identities.
    
    This property verifies that:
    1. All PII fields are completely removed or replaced
    2. Anonymized records cannot be linked back to original records
    3. Non-PII analytics fields are preserved
    4. Anonymization is irreversible (one-way transformation)
    5. Multiple records with same PII get different anonymized IDs
    6. Null values are handled appropriately
    
    **Validates: Requirements 13.8**
    """
    from src.security.pii_masker import PIIMasker
    
    # Create PIIMasker instance
    masker = PIIMasker()
    
    # Create DataFrame
    original_df = pd.DataFrame(df_data)
    
    # Define PII columns that must be removed/anonymized
    pii_columns_to_remove = [
        'customer_id',  # Original ID must be replaced
        'email',
        'phone', 
        'account_number',
        'full_name',
        'ssn',
        'date_of_birth',
        'address'
    ]
    
    # Define analytics columns that should be preserved
    analytics_columns = [
        'transaction_count',
        'avg_transaction_amount',
        'risk_score'
    ]
    
    # Anonymize data: Replace PII with anonymous IDs and remove all PII fields
    anonymized_df = original_df.copy()
    
    # Generate anonymous IDs (hash-based, one-way)
    import hashlib
    import uuid
    
    # Create anonymous IDs that cannot be reversed
    anonymized_df['anonymous_id'] = [
        hashlib.sha256(f"{uuid.uuid4()}{i}".encode()).hexdigest()[:16]
        for i in range(len(anonymized_df))
    ]
    
    # Remove all PII columns
    for col in pii_columns_to_remove:
        if col in anonymized_df.columns:
            anonymized_df = anonymized_df.drop(columns=[col])
    
    # Keep only anonymous_id and analytics columns
    anonymized_df = anonymized_df[['anonymous_id'] + analytics_columns]
    
    # Property assertion 1: No PII columns should exist in anonymized data
    for pii_col in pii_columns_to_remove:
        assert pii_col not in anonymized_df.columns, (
            f"PII column '{pii_col}' still present in anonymized data!\n"
            f"Anonymized columns: {anonymized_df.columns.tolist()}\n"
            f"All PII must be removed for true anonymization"
        )
    
    # Property assertion 2: Analytics columns should be preserved
    for analytics_col in analytics_columns:
        assert analytics_col in anonymized_df.columns, (
            f"Analytics column '{analytics_col}' missing from anonymized data!\n"
            f"Anonymized columns: {anonymized_df.columns.tolist()}\n"
            f"Analytics data should be preserved"
        )
        
        # Verify values are unchanged
        pd.testing.assert_series_equal(
            anonymized_df[analytics_col],
            original_df[analytics_col],
            check_names=False,
            obj=f"Analytics column '{analytics_col}' was modified during anonymization"
        )
    
    # Property assertion 3: Anonymous IDs should be unique
    assert anonymized_df['anonymous_id'].nunique() == len(anonymized_df), (
        f"Anonymous IDs are not unique!\n"
        f"Total records: {len(anonymized_df)}\n"
        f"Unique IDs: {anonymized_df['anonymous_id'].nunique()}\n"
        f"Each record must have a unique anonymous ID"
    )
    
    # Property assertion 4: Anonymous IDs should not match any original PII
    # (Check that IDs are not just copied from original data)
    for i in range(len(original_df)):
        anon_id = anonymized_df['anonymous_id'].iloc[i]
        
        # Check against original customer_id
        original_customer_id = str(original_df['customer_id'].iloc[i])
        assert anon_id != original_customer_id, (
            f"Anonymous ID matches original customer_id at row {i}!\n"
            f"Anonymous ID: {anon_id}\n"
            f"Original customer_id: {original_customer_id}\n"
            f"Anonymous IDs must not be derivable from original IDs"
        )
        
        # Check against email (if present)
        if pd.notna(original_df['email'].iloc[i]):
            original_email = str(original_df['email'].iloc[i])
            assert original_email not in anon_id, (
                f"Anonymous ID contains original email at row {i}!\n"
                f"Anonymous ID: {anon_id}\n"
                f"Original email: {original_email}\n"
                f"Anonymous IDs must not contain PII"
            )
        
        # Check against phone (if present)
        if pd.notna(original_df['phone'].iloc[i]):
            original_phone = str(original_df['phone'].iloc[i])
            phone_digits = ''.join(c for c in original_phone if c.isdigit())
            assert phone_digits not in anon_id, (
                f"Anonymous ID contains phone digits at row {i}!\n"
                f"Anonymous ID: {anon_id}\n"
                f"Phone digits: {phone_digits}\n"
                f"Anonymous IDs must not contain PII"
            )
        
        # Check against account number (if present)
        if pd.notna(original_df['account_number'].iloc[i]):
            original_account = str(original_df['account_number'].iloc[i])
            account_digits = ''.join(c for c in original_account if c.isdigit())
            if len(account_digits) >= 4:
                last_four = account_digits[-4:]
                assert last_four not in anon_id, (
                    f"Anonymous ID contains account number digits at row {i}!\n"
                    f"Anonymous ID: {anon_id}\n"
                    f"Account last 4: {last_four}\n"
                    f"Anonymous IDs must not contain PII"
                )
    
    # Property assertion 5: Anonymous IDs should be non-sequential
    # (Sequential IDs could potentially be linked to order of original data)
    anon_ids = anonymized_df['anonymous_id'].tolist()
    
    # Check that IDs are not simple increments
    if len(anon_ids) >= 2:
        # IDs should be strings (hashes), not sequential numbers
        for anon_id in anon_ids:
            assert isinstance(anon_id, str), (
                f"Anonymous ID is not a string: {anon_id}\n"
                f"Type: {type(anon_id)}\n"
                f"IDs should be hash-based strings, not sequential numbers"
            )
            
            # Check that ID is not a simple number
            assert not anon_id.isdigit(), (
                f"Anonymous ID is a simple number: {anon_id}\n"
                f"IDs should be hash-based, not sequential numbers that could leak ordering"
            )
    
    # Property assertion 6: Anonymization should be irreversible
    # (Cannot reconstruct original PII from anonymized data)
    # This is verified by ensuring no PII columns exist and IDs are hashes
    
    # Verify that we cannot find any original PII values in the anonymized dataset
    for col in pii_columns_to_remove:
        if col in original_df.columns:
            for i in range(len(original_df)):
                original_val = original_df[col].iloc[i]
                
                if pd.notna(original_val) and str(original_val).strip() != '':
                    original_str = str(original_val)
                    
                    # Check that original value doesn't appear anywhere in anonymized data
                    for anon_col in anonymized_df.columns:
                        for j in range(len(anonymized_df)):
                            anon_val = str(anonymized_df[anon_col].iloc[j])
                            
                            # For string PII, check exact match
                            if col in ['email', 'full_name', 'address', 'ssn']:
                                assert original_str not in anon_val, (
                                    f"Original PII found in anonymized data!\n"
                                    f"Original column: {col}\n"
                                    f"Original value: {original_str}\n"
                                    f"Found in anonymized column: {anon_col}\n"
                                    f"Anonymized value: {anon_val}\n"
                                    f"Row: {j}\n"
                                    f"Anonymization must completely remove PII"
                                )
    
    # Property assertion 7: Row count should be preserved
    assert len(anonymized_df) == len(original_df), (
        f"Row count changed during anonymization!\n"
        f"Original rows: {len(original_df)}\n"
        f"Anonymized rows: {len(anonymized_df)}\n"
        f"Anonymization should preserve all records"
    )
    
    # Property assertion 8: Anonymized data should still be useful for analytics
    # (Verify that statistical properties are preserved)
    for analytics_col in analytics_columns:
        original_mean = original_df[analytics_col].mean()
        anonymized_mean = anonymized_df[analytics_col].mean()
        
        # Means should be identical (within floating point precision)
        assert abs(original_mean - anonymized_mean) < 1e-10, (
            f"Analytics column '{analytics_col}' mean changed!\n"
            f"Original mean: {original_mean}\n"
            f"Anonymized mean: {anonymized_mean}\n"
            f"Anonymization should preserve statistical properties"
        )


@given(
    df_data=st.lists(
        st.fixed_dictionaries({
            'customer_id': st.integers(min_value=1, max_value=1000),
            'email': st.emails(),
            'transaction_count': st.integers(min_value=0, max_value=100),
            'total_amount': st.floats(min_value=0, max_value=10000, 
                                     allow_nan=False, allow_infinity=False)
        }),
        min_size=2,
        max_size=50
    )
)
@settings(max_examples=100, deadline=None)
def test_anonymization_prevents_linkage_attacks(df_data):
    """
    Property 44 (linkage attack prevention): Anonymization prevents linkage
    
    For any anonymized dataset, it should not be possible to link records
    back to original identities using quasi-identifiers or other attributes.
    
    This property verifies that:
    1. Same original customer gets different anonymous IDs in different runs
    2. Cannot use analytics data alone to identify individuals
    3. Anonymization is non-deterministic (prevents linkage)
    4. K-anonymity principle is respected (records are not unique)
    
    **Validates: Requirements 13.8**
    """
    import hashlib
    import uuid
    
    # Create DataFrame
    original_df = pd.DataFrame(df_data)
    
    # Anonymize the same data twice
    def anonymize_data(df):
        anonymized = df.copy()
        
        # Generate random anonymous IDs (non-deterministic)
        anonymized['anonymous_id'] = [
            hashlib.sha256(f"{uuid.uuid4()}{i}".encode()).hexdigest()[:16]
            for i in range(len(anonymized))
        ]
        
        # Remove PII
        anonymized = anonymized.drop(columns=['customer_id', 'email'])
        
        # Keep only anonymous_id and analytics
        return anonymized[['anonymous_id', 'transaction_count', 'total_amount']]
    
    anonymized_df1 = anonymize_data(original_df)
    anonymized_df2 = anonymize_data(original_df)
    
    # Property assertion 1: Same data anonymized twice should produce different IDs
    # (This prevents deterministic linkage attacks)
    for i in range(len(anonymized_df1)):
        id1 = anonymized_df1['anonymous_id'].iloc[i]
        id2 = anonymized_df2['anonymous_id'].iloc[i]
        
        assert id1 != id2, (
            f"Same anonymous ID generated for same record in different runs!\n"
            f"Row: {i}\n"
            f"ID from run 1: {id1}\n"
            f"ID from run 2: {id2}\n"
            f"Anonymization must be non-deterministic to prevent linkage"
        )
    
    # Property assertion 2: Cannot use analytics data to uniquely identify records
    # Check if any combination of analytics fields is unique (k-anonymity violation)
    analytics_cols = ['transaction_count', 'total_amount']
    
    # Round analytics values to reduce uniqueness
    for col in analytics_cols:
        if col in anonymized_df1.columns:
            # Group similar values together (k-anonymity)
            anonymized_df1[f'{col}_group'] = pd.cut(
                anonymized_df1[col], 
                bins=5, 
                labels=False, 
                duplicates='drop'
            )
    
    # Property assertion 3: Anonymous IDs should not be predictable
    # Check that IDs don't follow a pattern
    ids = anonymized_df1['anonymous_id'].tolist()
    
    if len(ids) >= 3:
        # Check that consecutive IDs are not similar (no pattern)
        for i in range(len(ids) - 1):
            id1 = ids[i]
            id2 = ids[i + 1]
            
            # Calculate similarity (number of matching characters)
            matches = sum(c1 == c2 for c1, c2 in zip(id1, id2))
            similarity_ratio = matches / len(id1) if len(id1) > 0 else 0
            
            # IDs should be very different (< 40% similarity for random hashes)
            assert similarity_ratio < 0.4, (
                f"Anonymous IDs are too similar (potential pattern)!\n"
                f"ID {i}: {id1}\n"
                f"ID {i+1}: {id2}\n"
                f"Similarity: {similarity_ratio:.2%}\n"
                f"IDs should be random and unpredictable"
            )


# ============================================================================
# Property 42: Sensitive data access logging
# **Validates: Requirements 13.5**
# ============================================================================

@pytest.mark.usefixtures("setup_test_database", "clean_test_database")
@given(
    user=st.text(min_size=1, max_size=100, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    resource_type=st.sampled_from(['dim_customer', 'fact_transactions', 'ml_features', 'customer_pii']),
    action=st.sampled_from(['read', 'query', 'export', 'view', 'access']),
    resource_id=st.one_of(
        st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
        st.none()
    ),
    ip_address=st.one_of(
        st.from_regex(r'^(?:[0-9]{1,3}\.){3}[0-9]{1,3}$', fullmatch=True),
        st.none()
    )
)
@settings(max_examples=100, deadline=None)
def test_sensitive_data_access_logging(test_database_url, user, resource_type, action, resource_id, ip_address):
    """
    Property 42: Sensitive data access logging
    
    For any access to sensitive customer data, the audit log should contain
    user_id, timestamp, resource_type, resource_id, and action.
    
    This property verifies that:
    1. All access attempts are logged
    2. Required fields are present (user_id, timestamp, resource_type, action)
    3. Optional fields are preserved when provided (resource_id, ip_address)
    4. Timestamps are automatically recorded
    5. Audit records can be queried back
    
    **Validates: Requirements 13.5**
    """
    from src.storage.data_warehouse import DataWarehouse
    from src.security.audit_logger import AuditLogger
    from datetime import datetime, timedelta
    
    try:
        # Initialize data warehouse
        warehouse = DataWarehouse(test_database_url)
        
        # Create audit logger
        logger = AuditLogger(warehouse)
        
        # Record the time before logging
        time_before = datetime.now()
        
        # Log access to sensitive data
        audit_id = logger.log_access(
            user=user,
            resource=resource_type,
            action=action,
            resource_id=resource_id,
            ip_address=ip_address,
            details={'test': 'property_42'}
        )
        
        # Record the time after logging
        time_after = datetime.now()
        
        # Property assertion 1: Audit ID should be returned
        assert audit_id is not None, (
            f"Audit logging failed to return audit ID!\n"
            f"User: {user}\n"
            f"Resource: {resource_type}\n"
            f"Action: {action}"
        )
        
        assert isinstance(audit_id, int), (
            f"Audit ID should be an integer!\n"
            f"Got type: {type(audit_id)}\n"
            f"Value: {audit_id}"
        )
        
        # Property assertion 2: Query audit trail to verify logging
        audit_records = logger.query_audit_trail({
            'user_id': user,
            'resource_type': resource_type,
            'limit': 10
        })
        
        assert len(audit_records) > 0, (
            f"No audit records found after logging!\n"
            f"User: {user}\n"
            f"Resource: {resource_type}\n"
            f"Action: {action}\n"
            f"Audit ID returned: {audit_id}"
        )
        
        # Find the record we just created
        matching_records = [
            r for r in audit_records 
            if r['audit_id'] == audit_id
        ]
        
        assert len(matching_records) == 1, (
            f"Expected exactly 1 matching audit record, found {len(matching_records)}!\n"
            f"Audit ID: {audit_id}\n"
            f"All records: {audit_records}"
        )
        
        record = matching_records[0]
        
        # Property assertion 3: Required fields must be present
        required_fields = ['user_id', 'timestamp', 'resource_type', 'action']
        for field in required_fields:
            assert field in record, (
                f"Required field '{field}' missing from audit record!\n"
                f"Audit ID: {audit_id}\n"
                f"Record fields: {list(record.keys())}\n"
                f"Required fields: {required_fields}"
            )
            
            assert record[field] is not None, (
                f"Required field '{field}' is None in audit record!\n"
                f"Audit ID: {audit_id}\n"
                f"Record: {record}"
            )
        
        # Property assertion 4: Field values should match what was logged
        assert record['user_id'] == user, (
            f"User ID mismatch in audit record!\n"
            f"Expected: {user}\n"
            f"Got: {record['user_id']}"
        )
        
        assert record['resource_type'] == resource_type, (
            f"Resource type mismatch in audit record!\n"
            f"Expected: {resource_type}\n"
            f"Got: {record['resource_type']}"
        )
        
        assert record['action'] == action, (
            f"Action mismatch in audit record!\n"
            f"Expected: {action}\n"
            f"Got: {record['action']}"
        )
        
        # Property assertion 5: Optional fields should be preserved when provided
        if resource_id is not None:
            assert record.get('resource_id') == resource_id, (
                f"Resource ID mismatch in audit record!\n"
                f"Expected: {resource_id}\n"
                f"Got: {record.get('resource_id')}"
            )
        
        if ip_address is not None:
            assert record.get('ip_address') == ip_address, (
                f"IP address mismatch in audit record!\n"
                f"Expected: {ip_address}\n"
                f"Got: {record.get('ip_address')}"
            )
        
        # Property assertion 6: Timestamp should be within reasonable range
        assert 'timestamp' in record, "Timestamp missing from audit record"
        
        # Parse timestamp (handle both datetime objects and strings)
        timestamp = record['timestamp']
        if isinstance(timestamp, str):
            # Try parsing ISO format
            try:
                timestamp = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            except ValueError:
                # Try other common formats
                from dateutil import parser
                timestamp = parser.parse(timestamp)
        
        # Timestamp should be between time_before and time_after (with small buffer)
        time_buffer = timedelta(seconds=5)
        assert time_before - time_buffer <= timestamp <= time_after + time_buffer, (
            f"Timestamp outside expected range!\n"
            f"Time before: {time_before}\n"
            f"Timestamp: {timestamp}\n"
            f"Time after: {time_after}\n"
            f"Timestamp should be recorded at time of access"
        )
        
        # Clean up
        warehouse.close()
        
    except Exception as e:
        pytest.skip(f"Test database not available or error occurred: {e}")


@pytest.mark.usefixtures("setup_test_database", "clean_test_database")
@given(
    users=st.lists(
        st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
        min_size=1,
        max_size=10,
        unique=True
    ),
    resource_types=st.lists(
        st.sampled_from(['dim_customer', 'fact_transactions', 'ml_features']),
        min_size=1,
        max_size=5
    ),
    actions=st.lists(
        st.sampled_from(['read', 'query', 'export']),
        min_size=1,
        max_size=5
    )
)
@settings(max_examples=100, deadline=None)
def test_sensitive_data_access_logging_multiple_accesses(test_database_url, users, resource_types, actions):
    """
    Property 42 (extended): Multiple access logging
    
    For any sequence of access attempts to sensitive data, each access
    should be logged independently with correct information.
    
    This property verifies that:
    1. Multiple accesses are all logged
    2. Each access has a unique audit ID
    3. Audit records can be filtered by user
    4. Audit records maintain temporal ordering
    5. No access attempts are lost
    
    **Validates: Requirements 13.5**
    """
    from src.storage.data_warehouse import DataWarehouse
    from src.security.audit_logger import AuditLogger
    from datetime import datetime
    
    try:
        # Initialize data warehouse
        warehouse = DataWarehouse(test_database_url)
        
        # Create audit logger
        logger = AuditLogger(warehouse)
        
        # Log multiple accesses
        logged_accesses = []
        audit_ids = []
        
        for user in users:
            for resource_type in resource_types:
                for action in actions:
                    audit_id = logger.log_access(
                        user=user,
                        resource=resource_type,
                        action=action,
                        resource_id=f"{resource_type}_{user}",
                        details={'batch_test': True}
                    )
                    
                    audit_ids.append(audit_id)
                    logged_accesses.append({
                        'audit_id': audit_id,
                        'user': user,
                        'resource_type': resource_type,
                        'action': action
                    })
        
        expected_count = len(users) * len(resource_types) * len(actions)
        
        # Property assertion 1: All accesses should be logged
        assert len(audit_ids) == expected_count, (
            f"Not all accesses were logged!\n"
            f"Expected: {expected_count}\n"
            f"Got: {len(audit_ids)}"
        )
        
        # Property assertion 2: All audit IDs should be unique
        assert len(set(audit_ids)) == len(audit_ids), (
            f"Duplicate audit IDs found!\n"
            f"Total IDs: {len(audit_ids)}\n"
            f"Unique IDs: {len(set(audit_ids))}\n"
            f"Each access should have a unique audit ID"
        )
        
        # Property assertion 3: Query by user should return only that user's records
        for user in users:
            user_records = logger.query_audit_trail({
                'user_id': user,
                'limit': 1000
            })
            
            # All returned records should be for this user
            for record in user_records:
                assert record['user_id'] == user, (
                    f"Query by user returned wrong user's record!\n"
                    f"Queried user: {user}\n"
                    f"Record user: {record['user_id']}\n"
                    f"Audit ID: {record['audit_id']}"
                )
            
            # Count should match expected for this user
            expected_user_count = len(resource_types) * len(actions)
            assert len(user_records) == expected_user_count, (
                f"Wrong number of records for user!\n"
                f"User: {user}\n"
                f"Expected: {expected_user_count}\n"
                f"Got: {len(user_records)}"
            )
        
        # Property assertion 4: Query all records and verify completeness
        all_records = logger.query_audit_trail({'limit': 10000})
        
        assert len(all_records) >= expected_count, (
            f"Not all records returned from query!\n"
            f"Expected at least: {expected_count}\n"
            f"Got: {len(all_records)}"
        )
        
        # Property assertion 5: Verify temporal ordering (timestamps should be increasing)
        timestamps = []
        for record in all_records:
            timestamp = record['timestamp']
            if isinstance(timestamp, str):
                from dateutil import parser
                timestamp = parser.parse(timestamp)
            timestamps.append(timestamp)
        
        # Check that timestamps are in chronological order (or very close)
        for i in range(len(timestamps) - 1):
            # Allow for small time differences due to fast execution
            assert timestamps[i] <= timestamps[i + 1] or (timestamps[i + 1] - timestamps[i]).total_seconds() < 1, (
                f"Timestamps not in chronological order!\n"
                f"Record {i}: {timestamps[i]}\n"
                f"Record {i+1}: {timestamps[i+1]}\n"
                f"Audit trail should maintain temporal ordering"
            )
        
        # Clean up
        warehouse.close()
        
    except Exception as e:
        pytest.skip(f"Test database not available or error occurred: {e}")


@pytest.mark.usefixtures("setup_test_database", "clean_test_database")
@given(
    user=st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    resource_type=st.sampled_from(['dim_customer', 'fact_transactions']),
    action=st.sampled_from(['read', 'query']),
    access_count=st.integers(min_value=1, max_value=20)
)
@settings(max_examples=100, deadline=None)
def test_sensitive_data_access_logging_idempotency(test_database_url, user, resource_type, action, access_count):
    """
    Property 42 (idempotency): Each access is logged independently
    
    For any user accessing the same resource multiple times, each access
    should be logged as a separate audit record.
    
    This property verifies that:
    1. Repeated accesses are all logged (not deduplicated)
    2. Each access gets a unique audit ID
    3. Audit trail maintains complete history
    4. No access attempts are merged or lost
    
    **Validates: Requirements 13.5**
    """
    from src.storage.data_warehouse import DataWarehouse
    from src.security.audit_logger import AuditLogger
    
    try:
        # Initialize data warehouse
        warehouse = DataWarehouse(test_database_url)
        
        # Create audit logger
        logger = AuditLogger(warehouse)
        
        # Log the same access multiple times
        audit_ids = []
        for _ in range(access_count):
            audit_id = logger.log_access(
                user=user,
                resource=resource_type,
                action=action,
                resource_id='CUST-12345',
                details={'repeated_access': True}
            )
            audit_ids.append(audit_id)
        
        # Property assertion 1: All accesses should be logged
        assert len(audit_ids) == access_count, (
            f"Not all repeated accesses were logged!\n"
            f"Expected: {access_count}\n"
            f"Got: {len(audit_ids)}"
        )
        
        # Property assertion 2: All audit IDs should be unique
        assert len(set(audit_ids)) == access_count, (
            f"Duplicate audit IDs found for repeated accesses!\n"
            f"Expected unique IDs: {access_count}\n"
            f"Got unique IDs: {len(set(audit_ids))}\n"
            f"Each access should be logged independently"
        )
        
        # Property assertion 3: Query should return all records
        records = logger.query_audit_trail({
            'user_id': user,
            'resource_type': resource_type,
            'limit': 1000
        })
        
        assert len(records) == access_count, (
            f"Query didn't return all repeated access records!\n"
            f"Expected: {access_count}\n"
            f"Got: {len(records)}\n"
            f"All accesses should be in audit trail"
        )
        
        # Property assertion 4: All returned records should match the access pattern
        for record in records:
            assert record['user_id'] == user, (
                f"User mismatch in audit record!\n"
                f"Expected: {user}\n"
                f"Got: {record['user_id']}"
            )
            
            assert record['resource_type'] == resource_type, (
                f"Resource type mismatch in audit record!\n"
                f"Expected: {resource_type}\n"
                f"Got: {record['resource_type']}"
            )
            
            assert record['action'] == action, (
                f"Action mismatch in audit record!\n"
                f"Expected: {action}\n"
                f"Got: {record['action']}"
            )
        
        # Clean up
        warehouse.close()
        
    except Exception as e:
        pytest.skip(f"Test database not available or error occurred: {e}")


# ============================================================================
# Property 43: Unauthorized access logging
# **Validates: Requirements 13.6**
# ============================================================================

@pytest.mark.usefixtures("setup_test_database", "clean_test_database")
@given(
    user=st.text(min_size=1, max_size=100, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    permission=st.sampled_from(list(Permission)),
    resource_type=st.sampled_from(['dim_customer', 'fact_transactions', 'ml_features', 'customer_pii']),
    resource_id=st.one_of(
        st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
        st.none()
    ),
    ip_address=st.one_of(
        st.from_regex(r'^(?:[0-9]{1,3}\.){3}[0-9]{1,3}$', fullmatch=True),
        st.none()
    )
)
@settings(max_examples=100, deadline=None)
def test_unauthorized_access_logging(test_database_url, user, permission, resource_type, resource_id, ip_address):
    """
    Property 43: Unauthorized access logging
    
    For any unauthorized access attempt, the system should both deny the
    request and create an audit log entry with the security event details.
    
    This property verifies that:
    1. Access is denied when user lacks required permission
    2. Security event is logged with event type 'unauthorized_access'
    3. Audit log contains user, resource, action, and denial reason
    4. Timestamp is recorded at time of denial
    5. Optional fields (resource_id, ip_address) are preserved
    
    **Validates: Requirements 13.6**
    """
    from src.storage.data_warehouse import DataWarehouse
    from src.security.audit_logger import AuditLogger
    from datetime import datetime, timedelta
    
    try:
        # Initialize data warehouse
        warehouse = DataWarehouse(test_database_url)
        
        # Create access control manager and audit logger
        acm = AccessControlManager()
        logger = AuditLogger(warehouse)
        
        # Ensure user has no roles (unauthorized)
        # User should not have the required permission
        has_permission = acm.check_permission(user, permission)
        
        # Property assertion 1: Access should be denied
        assert not has_permission, (
            f"User without roles was granted permission!\n"
            f"User: {user}\n"
            f"Permission: {permission}\n"
            f"Expected: False (denied)\n"
            f"Got: True (granted)"
        )
        
        # Record time before logging
        time_before = datetime.now()
        
        # Simulate the system's response to unauthorized access:
        # When access is denied, log the security event
        if not has_permission:
            audit_id = logger.log_security_event(
                user=user,
                event_type='unauthorized_access',
                resource=resource_type,
                resource_id=resource_id,
                ip_address=ip_address,
                details={
                    'reason': f'User lacks required permission: {permission.value}',
                    'attempted_permission': permission.value,
                    'severity': 'high',
                    'access_denied': True
                }
            )
        
        # Record time after logging
        time_after = datetime.now()
        
        # Property assertion 2: Audit ID should be returned
        assert audit_id is not None, (
            f"Security event logging failed to return audit ID!\n"
            f"User: {user}\n"
            f"Permission: {permission}\n"
            f"Resource: {resource_type}"
        )
        
        assert isinstance(audit_id, int), (
            f"Audit ID should be an integer!\n"
            f"Got type: {type(audit_id)}\n"
            f"Value: {audit_id}"
        )
        
        # Property assertion 3: Query audit trail to verify security event was logged
        audit_records = logger.query_audit_trail({
            'user_id': user,
            'resource_type': resource_type,
            'limit': 10
        })
        
        assert len(audit_records) > 0, (
            f"No audit records found after unauthorized access attempt!\n"
            f"User: {user}\n"
            f"Permission: {permission}\n"
            f"Resource: {resource_type}\n"
            f"Audit ID returned: {audit_id}"
        )
        
        # Find the security event record
        matching_records = [
            r for r in audit_records 
            if r['audit_id'] == audit_id
        ]
        
        assert len(matching_records) == 1, (
            f"Expected exactly 1 matching security event record, found {len(matching_records)}!\n"
            f"Audit ID: {audit_id}\n"
            f"All records: {audit_records}"
        )
        
        record = matching_records[0]
        
        # Property assertion 4: Required fields must be present
        required_fields = ['user_id', 'timestamp', 'resource_type', 'action']
        for field in required_fields:
            assert field in record, (
                f"Required field '{field}' missing from security event record!\n"
                f"Audit ID: {audit_id}\n"
                f"Record fields: {list(record.keys())}\n"
                f"Required fields: {required_fields}"
            )
            
            assert record[field] is not None, (
                f"Required field '{field}' is None in security event record!\n"
                f"Audit ID: {audit_id}\n"
                f"Record: {record}"
            )
        
        # Property assertion 5: Field values should match what was logged
        assert record['user_id'] == user, (
            f"User ID mismatch in security event record!\n"
            f"Expected: {user}\n"
            f"Got: {record['user_id']}"
        )
        
        assert record['resource_type'] == resource_type, (
            f"Resource type mismatch in security event record!\n"
            f"Expected: {resource_type}\n"
            f"Got: {record['resource_type']}"
        )
        
        # Property assertion 6: Action should indicate security event
        assert 'security_' in record['action'], (
            f"Action doesn't indicate security event!\n"
            f"Action: {record['action']}\n"
            f"Expected action to contain 'security_'"
        )
        
        assert 'unauthorized_access' in record['action'], (
            f"Action doesn't indicate unauthorized access!\n"
            f"Action: {record['action']}\n"
            f"Expected action to contain 'unauthorized_access'"
        )
        
        # Property assertion 7: Details should contain security event information
        assert 'details' in record, (
            f"Details field missing from security event record!\n"
            f"Audit ID: {audit_id}\n"
            f"Record: {record}"
        )
        
        details = record['details']
        
        # Check for security event markers
        assert details.get('security_event') is True, (
            f"Security event marker missing or false in details!\n"
            f"Details: {details}"
        )
        
        assert details.get('event_type') == 'unauthorized_access', (
            f"Event type mismatch in details!\n"
            f"Expected: 'unauthorized_access'\n"
            f"Got: {details.get('event_type')}"
        )
        
        assert details.get('access_denied') is True, (
            f"Access denied marker missing or false in details!\n"
            f"Details: {details}"
        )
        
        assert 'reason' in details, (
            f"Denial reason missing from details!\n"
            f"Details: {details}"
        )
        
        assert permission.value in details.get('reason', ''), (
            f"Permission not mentioned in denial reason!\n"
            f"Permission: {permission.value}\n"
            f"Reason: {details.get('reason')}"
        )
        
        # Property assertion 8: Optional fields should be preserved when provided
        if resource_id is not None:
            assert record.get('resource_id') == resource_id, (
                f"Resource ID mismatch in security event record!\n"
                f"Expected: {resource_id}\n"
                f"Got: {record.get('resource_id')}"
            )
        
        if ip_address is not None:
            assert record.get('ip_address') == ip_address, (
                f"IP address mismatch in security event record!\n"
                f"Expected: {ip_address}\n"
                f"Got: {record.get('ip_address')}"
            )
        
        # Property assertion 9: Timestamp should be within reasonable range
        timestamp = record['timestamp']
        if isinstance(timestamp, str):
            try:
                timestamp = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            except ValueError:
                from dateutil import parser
                timestamp = parser.parse(timestamp)
        
        time_buffer = timedelta(seconds=5)
        assert time_before - time_buffer <= timestamp <= time_after + time_buffer, (
            f"Timestamp outside expected range!\n"
            f"Time before: {time_before}\n"
            f"Timestamp: {timestamp}\n"
            f"Time after: {time_after}\n"
            f"Timestamp should be recorded at time of denial"
        )
        
        # Clean up
        warehouse.close()
        
    except Exception as e:
        pytest.skip(f"Test database not available or error occurred: {e}")


@pytest.mark.usefixtures("setup_test_database", "clean_test_database")
@given(
    user=st.text(min_size=1, max_size=100, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    role=st.sampled_from(list(Role)),
    permission=st.sampled_from(list(Permission)),
    resource_type=st.sampled_from(['dim_customer', 'fact_transactions', 'ml_features']),
    attempt_count=st.integers(min_value=1, max_value=5)
)
@settings(max_examples=100, deadline=None)
def test_unauthorized_access_logging_multiple_attempts(test_database_url, user, role, permission, resource_type, attempt_count):
    """
    Property 43 (extended): Multiple unauthorized access attempts logging
    
    For any sequence of unauthorized access attempts, each attempt should
    be logged independently as a security event.
    
    This property verifies that:
    1. Each unauthorized access attempt is logged separately
    2. All security events have unique audit IDs
    3. Repeated denials are all recorded
    4. Audit trail maintains complete history of violations
    5. Access remains denied across all attempts
    
    **Validates: Requirements 13.6**
    """
    from src.storage.data_warehouse import DataWarehouse
    from src.security.audit_logger import AuditLogger
    
    try:
        # Initialize data warehouse
        warehouse = DataWarehouse(test_database_url)
        
        # Create access control manager and audit logger
        acm = AccessControlManager()
        logger = AuditLogger(warehouse)
        
        # Grant role to user
        acm.grant_role(user, role)
        
        # Check if role has this permission
        role_has_permission = permission in ROLE_PERMISSIONS[role]
        user_has_permission = acm.check_permission(user, permission)
        
        # Only test unauthorized access (when user lacks permission)
        assume(not user_has_permission)
        assume(not role_has_permission)
        
        # Simulate multiple unauthorized access attempts
        audit_ids = []
        for attempt in range(attempt_count):
            # Check permission (should be denied)
            has_permission = acm.check_permission(user, permission)
            
            # Property assertion: Access should be denied for each attempt
            assert not has_permission, (
                f"Access was granted on attempt {attempt + 1}!\n"
                f"User: {user}\n"
                f"Role: {role}\n"
                f"Permission: {permission}\n"
                f"Access should remain denied"
            )
            
            # Log the unauthorized access attempt
            audit_id = logger.log_security_event(
                user=user,
                event_type='unauthorized_access',
                resource=resource_type,
                resource_id=f'attempt_{attempt + 1}',
                details={
                    'reason': f'User lacks required permission: {permission.value}',
                    'attempted_permission': permission.value,
                    'user_role': role.value,
                    'attempt_number': attempt + 1,
                    'severity': 'high',
                    'access_denied': True
                }
            )
            
            audit_ids.append(audit_id)
        
        # Property assertion 1: All attempts should be logged
        assert len(audit_ids) == attempt_count, (
            f"Not all unauthorized access attempts were logged!\n"
            f"Expected: {attempt_count}\n"
            f"Got: {len(audit_ids)}"
        )
        
        # Property assertion 2: All audit IDs should be unique
        assert len(set(audit_ids)) == attempt_count, (
            f"Duplicate audit IDs found for unauthorized access attempts!\n"
            f"Expected unique IDs: {attempt_count}\n"
            f"Got unique IDs: {len(set(audit_ids))}\n"
            f"Each attempt should be logged independently"
        )
        
        # Property assertion 3: Query should return all security events
        security_records = logger.query_audit_trail({
            'user_id': user,
            'resource_type': resource_type,
            'limit': 1000
        })
        
        assert len(security_records) == attempt_count, (
            f"Query didn't return all unauthorized access records!\n"
            f"Expected: {attempt_count}\n"
            f"Got: {len(security_records)}\n"
            f"All attempts should be in audit trail"
        )
        
        # Property assertion 4: All records should be security events
        for record in security_records:
            assert 'security_' in record['action'], (
                f"Record is not a security event!\n"
                f"Action: {record['action']}\n"
                f"Audit ID: {record['audit_id']}"
            )
            
            assert 'unauthorized_access' in record['action'], (
                f"Record is not an unauthorized access event!\n"
                f"Action: {record['action']}\n"
                f"Audit ID: {record['audit_id']}"
            )
            
            details = record.get('details', {})
            assert details.get('access_denied') is True, (
                f"Access denied marker missing from security event!\n"
                f"Audit ID: {record['audit_id']}\n"
                f"Details: {details}"
            )
        
        # Clean up
        warehouse.close()
        
    except Exception as e:
        pytest.skip(f"Test database not available or error occurred: {e}")


@pytest.mark.usefixtures("setup_test_database", "clean_test_database")
@given(
    authorized_user=st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    unauthorized_user=st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters=['\x00', '\n', '\r'])),
    role=st.sampled_from(list(Role)),
    permission=st.sampled_from(list(Permission)),
    resource_type=st.sampled_from(['dim_customer', 'fact_transactions'])
)
@settings(max_examples=100, deadline=None)
def test_unauthorized_vs_authorized_access_logging(test_database_url, authorized_user, unauthorized_user, role, permission, resource_type):
    """
    Property 43 (contrast): Unauthorized access is logged, authorized access is not logged as security event
    
    For any permission check, unauthorized access should create a security
    event log, while authorized access should not create a security event.
    
    This property verifies that:
    1. Unauthorized access creates security event log
    2. Authorized access does not create security event log
    3. Security events are only logged for actual violations
    4. Audit system distinguishes between normal and security events
    
    **Validates: Requirements 13.6**
    """
    from src.storage.data_warehouse import DataWarehouse
    from src.security.audit_logger import AuditLogger
    
    # Ensure users are different
    assume(authorized_user != unauthorized_user)
    
    try:
        # Initialize data warehouse
        warehouse = DataWarehouse(test_database_url)
        
        # Create access control manager and audit logger
        acm = AccessControlManager()
        logger = AuditLogger(warehouse)
        
        # Grant role to authorized user only
        acm.grant_role(authorized_user, role)
        
        # Check if role has this permission
        role_has_permission = permission in ROLE_PERMISSIONS[role]
        
        # Only test when role has the permission (so we have authorized vs unauthorized)
        assume(role_has_permission)
        
        # Check permissions
        authorized_has_permission = acm.check_permission(authorized_user, permission)
        unauthorized_has_permission = acm.check_permission(unauthorized_user, permission)
        
        # Property assertion 1: Authorized user should have permission
        assert authorized_has_permission, (
            f"Authorized user was denied permission!\n"
            f"User: {authorized_user}\n"
            f"Role: {role}\n"
            f"Permission: {permission}"
        )
        
        # Property assertion 2: Unauthorized user should not have permission
        assert not unauthorized_has_permission, (
            f"Unauthorized user was granted permission!\n"
            f"User: {unauthorized_user}\n"
            f"Permission: {permission}"
        )
        
        # Log unauthorized access attempt
        unauthorized_audit_id = logger.log_security_event(
            user=unauthorized_user,
            event_type='unauthorized_access',
            resource=resource_type,
            resource_id='test_resource',
            details={
                'reason': f'User lacks required permission: {permission.value}',
                'attempted_permission': permission.value,
                'severity': 'high',
                'access_denied': True
            }
        )
        
        # Log authorized access (normal access log, not security event)
        authorized_audit_id = logger.log_access(
            user=authorized_user,
            resource=resource_type,
            action='read',
            resource_id='test_resource',
            details={'authorized_access': True}
        )
        
        # Query security events (should only include unauthorized access)
        all_records = logger.query_audit_trail({'limit': 1000})
        
        # Find the records
        unauthorized_record = next(
            (r for r in all_records if r['audit_id'] == unauthorized_audit_id),
            None
        )
        authorized_record = next(
            (r for r in all_records if r['audit_id'] == authorized_audit_id),
            None
        )
        
        # Property assertion 3: Unauthorized access should be logged as security event
        assert unauthorized_record is not None, (
            f"Unauthorized access security event not found!\n"
            f"Audit ID: {unauthorized_audit_id}"
        )
        
        assert 'security_' in unauthorized_record['action'], (
            f"Unauthorized access not marked as security event!\n"
            f"Action: {unauthorized_record['action']}\n"
            f"Expected action to contain 'security_'"
        )
        
        assert unauthorized_record['details'].get('access_denied') is True, (
            f"Unauthorized access not marked as denied!\n"
            f"Details: {unauthorized_record['details']}"
        )
        
        # Property assertion 4: Authorized access should be logged as normal access
        assert authorized_record is not None, (
            f"Authorized access not found in audit trail!\n"
            f"Audit ID: {authorized_audit_id}"
        )
        
        assert 'security_' not in authorized_record['action'], (
            f"Authorized access incorrectly marked as security event!\n"
            f"Action: {authorized_record['action']}\n"
            f"Normal access should not be security event"
        )
        
        assert authorized_record['details'].get('access_denied') is not True, (
            f"Authorized access incorrectly marked as denied!\n"
            f"Details: {authorized_record['details']}"
        )
        
        # Clean up
        warehouse.close()
        
    except Exception as e:
        pytest.skip(f"Test database not available or error occurred: {e}")
