"""
Property-based tests for data loading and referential integrity.

Feature: banking-transaction-monitoring
"""

import pytest
import pandas as pd
import tempfile
from pathlib import Path
from hypothesis import given, strategies as st, settings
from src.data_loading.dataset_loader import DatasetLoader


@st.composite
def customer_dataframe(draw):
    """Generate a DataFrame with customer data."""
    size = draw(st.integers(min_value=1, max_value=50))
    customer_ids_list = draw(st.lists(
        st.integers(min_value=1, max_value=1000),
        min_size=size,
        max_size=size,
        unique=True
    ))
    
    return pd.DataFrame({
        'CustomerID': customer_ids_list,
        'FirstName': [f'Customer{i}' for i in customer_ids_list],
        'CustomerTypeID': draw(st.lists(
            st.integers(min_value=1, max_value=5),
            min_size=size,
            max_size=size
        )),
        'AddressID': draw(st.lists(
            st.integers(min_value=1, max_value=100),
            min_size=size,
            max_size=size
        ))
    })


@st.composite
def account_dataframe(draw, valid_customer_ids):
    """Generate a DataFrame with account data that references customers."""
    size = draw(st.integers(min_value=1, max_value=50))
    account_ids_list = draw(st.lists(
        st.integers(min_value=1, max_value=1000),
        min_size=size,
        max_size=size,
        unique=True
    ))
    
    include_invalid = draw(st.booleans())
    
    if include_invalid and len(valid_customer_ids) > 0:
        max_valid_id = max(valid_customer_ids)
        customer_refs = draw(st.lists(
            st.one_of(
                st.sampled_from(valid_customer_ids),
                st.integers(min_value=max_valid_id + 1, max_value=max_valid_id + 100)
            ),
            min_size=size,
            max_size=size
        ))
    else:
        if len(valid_customer_ids) > 0:
            customer_refs = draw(st.lists(
                st.sampled_from(valid_customer_ids),
                min_size=size,
                max_size=size
            ))
        else:
            customer_refs = [1] * size
    
    return pd.DataFrame({
        'AccountID': account_ids_list,
        'CustomerID': customer_refs,
        'AccountTypeID': draw(st.lists(
            st.integers(min_value=1, max_value=5),
            min_size=size,
            max_size=size
        )),
        'AccountStatusID': draw(st.lists(
            st.integers(min_value=1, max_value=3),
            min_size=size,
            max_size=size
        )),
        'Balance': draw(st.lists(
            st.floats(min_value=0, max_value=100000, allow_nan=False, allow_infinity=False),
            min_size=size,
            max_size=size
        ))
    })


@st.composite
def transaction_dataframe(draw, valid_account_ids):
    """Generate a DataFrame with transaction data that references accounts."""
    size = draw(st.integers(min_value=1, max_value=50))
    transaction_ids_list = draw(st.lists(
        st.integers(min_value=1, max_value=10000),
        min_size=size,
        max_size=size,
        unique=True
    ))
    
    include_invalid = draw(st.booleans())
    
    if include_invalid and len(valid_account_ids) > 0:
        max_valid_id = max(valid_account_ids)
        origin_refs = draw(st.lists(
            st.one_of(
                st.sampled_from(valid_account_ids),
                st.integers(min_value=max_valid_id + 1, max_value=max_valid_id + 100)
            ),
            min_size=size,
            max_size=size
        ))
        dest_refs = draw(st.lists(
            st.one_of(
                st.sampled_from(valid_account_ids),
                st.integers(min_value=max_valid_id + 1, max_value=max_valid_id + 100)
            ),
            min_size=size,
            max_size=size
        ))
    else:
        if len(valid_account_ids) > 0:
            origin_refs = draw(st.lists(
                st.sampled_from(valid_account_ids),
                min_size=size,
                max_size=size
            ))
            dest_refs = draw(st.lists(
                st.sampled_from(valid_account_ids),
                min_size=size,
                max_size=size
            ))
        else:
            origin_refs = [1] * size
            dest_refs = [1] * size
    
    return pd.DataFrame({
        'TransactionID': transaction_ids_list,
        'AccountOriginID': origin_refs,
        'AccountDestinationID': dest_refs,
        'TransactionTypeID': draw(st.lists(
            st.integers(min_value=1, max_value=5),
            min_size=size,
            max_size=size
        )),
        'BranchID': draw(st.lists(
            st.integers(min_value=1, max_value=10),
            min_size=size,
            max_size=size
        )),
        'Amount': draw(st.lists(
            st.floats(min_value=0.01, max_value=10000, allow_nan=False, allow_infinity=False),
            min_size=size,
            max_size=size
        ))
    })


@st.composite
def reference_dataframe(draw, id_column, min_id=1, max_id=100):
    """Generate a reference table DataFrame."""
    # Generate all possible IDs
    all_possible_ids = list(range(min_id, max_id + 1))
    available_count = len(all_possible_ids)
    
    # Draw a size that doesn't exceed available IDs
    max_size = min(20, available_count)
    size = draw(st.integers(min_value=1, max_value=max_size))
    
    # Use Python's random.sample directly (not wrapped in Hypothesis strategy)
    import random
    rng = draw(st.randoms(use_true_random=False))
    ids = rng.sample(all_possible_ids, size)

    return pd.DataFrame({
        id_column: ids,
        'Name': [f'{id_column}_{i}' for i in ids]
    })



# Property 2: Referential integrity enforcement
# **Validates: Requirements 1.5**
@given(st.data())
@settings(max_examples=100, deadline=None)
def test_referential_integrity_enforcement(data):
    """
    Property 2: Referential integrity enforcement
    
    For any transaction record, the customer, account, and channel references 
    must exist in their respective dimension tables, otherwise validation should 
    detect the violation.
    
    **Validates: Requirements 1.5**
    """
    customers_df = data.draw(customer_dataframe())
    valid_customer_ids = customers_df['CustomerID'].tolist()
    
    accounts_df = data.draw(account_dataframe(valid_customer_ids))
    valid_account_ids = accounts_df['AccountID'].tolist()
    
    transactions_df = data.draw(transaction_dataframe(valid_account_ids))
    
    customer_types_df = data.draw(reference_dataframe('CustomerTypeID', 1, 5))
    account_types_df = data.draw(reference_dataframe('AccountTypeID', 1, 5))
    account_statuses_df = data.draw(reference_dataframe('AccountStatusID', 1, 3))
    transaction_types_df = data.draw(reference_dataframe('TransactionTypeID', 1, 5))
    branches_df = data.draw(reference_dataframe('BranchID', 1, 10))
    addresses_df = data.draw(reference_dataframe('AddressID', 1, 100))
    
    with tempfile.TemporaryDirectory() as temp_dir:
        dataset_path = Path(temp_dir) / "Dataset"
        dataset_path.mkdir()
        
        customers_df.to_csv(dataset_path / "customers.csv", index=False)
        accounts_df.to_csv(dataset_path / "accounts.csv", index=False)
        transactions_df.to_csv(dataset_path / "transactions.csv", index=False)
        customer_types_df.to_csv(dataset_path / "customer_types.csv", index=False)
        account_types_df.to_csv(dataset_path / "account_types.csv", index=False)
        account_statuses_df.to_csv(dataset_path / "account_statuses.csv", index=False)
        transaction_types_df.to_csv(dataset_path / "transaction_types.csv", index=False)
        branches_df.to_csv(dataset_path / "branches.csv", index=False)
        addresses_df.to_csv(dataset_path / "addresses.csv", index=False)
        
        pd.DataFrame(columns=['LoanID', 'AccountID', 'LoanStatusID']).to_csv(
            dataset_path / "loans.csv", index=False
        )
        pd.DataFrame(columns=['LoanStatusID', 'Name']).to_csv(
            dataset_path / "loan_statuses.csv", index=False
        )
        
        loader = DatasetLoader(dataset_path=str(dataset_path))
        loader.load_all_files()
        is_valid, errors = loader.validate_referential_integrity()
        
        expected_violations = []
        
        valid_customer_type_ids = set(customer_types_df['CustomerTypeID'])
        invalid_customer_types = sum(
            ~customers_df['CustomerTypeID'].isin(valid_customer_type_ids)
        )
        if invalid_customer_types > 0:
            expected_violations.append('customers.CustomerTypeID')
        
        valid_address_ids = set(addresses_df['AddressID'])
        invalid_addresses = sum(
            ~customers_df['AddressID'].isin(valid_address_ids)
        )
        if invalid_addresses > 0:
            expected_violations.append('customers.AddressID')
        
        valid_customer_ids_set = set(customers_df['CustomerID'])
        invalid_account_customers = sum(
            ~accounts_df['CustomerID'].isin(valid_customer_ids_set)
        )
        if invalid_account_customers > 0:
            expected_violations.append('accounts.CustomerID')
        
        valid_account_type_ids = set(account_types_df['AccountTypeID'])
        invalid_account_types = sum(
            ~accounts_df['AccountTypeID'].isin(valid_account_type_ids)
        )
        if invalid_account_types > 0:
            expected_violations.append('accounts.AccountTypeID')
        
        valid_account_status_ids = set(account_statuses_df['AccountStatusID'])
        invalid_account_statuses = sum(
            ~accounts_df['AccountStatusID'].isin(valid_account_status_ids)
        )
        if invalid_account_statuses > 0:
            expected_violations.append('accounts.AccountStatusID')
        
        valid_account_ids_set = set(accounts_df['AccountID'])
        invalid_origin_accounts = sum(
            ~transactions_df['AccountOriginID'].isin(valid_account_ids_set)
        )
        if invalid_origin_accounts > 0:
            expected_violations.append('transactions.AccountOriginID')
        
        invalid_dest_accounts = sum(
            ~transactions_df['AccountDestinationID'].isin(valid_account_ids_set)
        )
        if invalid_dest_accounts > 0:
            expected_violations.append('transactions.AccountDestinationID')
        
        valid_transaction_type_ids = set(transaction_types_df['TransactionTypeID'])
        invalid_transaction_types = sum(
            ~transactions_df['TransactionTypeID'].isin(valid_transaction_type_ids)
        )
        if invalid_transaction_types > 0:
            expected_violations.append('transactions.TransactionTypeID')
        
        valid_branch_ids = set(branches_df['BranchID'])
        invalid_branches = sum(
            ~transactions_df['BranchID'].isin(valid_branch_ids)
        )
        if invalid_branches > 0:
            expected_violations.append('transactions.BranchID')
        
        if len(expected_violations) > 0:
            assert not is_valid, (
                f"Expected referential integrity to fail with violations in "
                f"{expected_violations}, but validation passed"
            )
            assert len(errors) > 0, "Expected error messages but got none"
            
            for violation in expected_violations:
                assert any(violation in error for error in errors), (
                    f"Expected violation '{violation}' not found in errors: {errors}"
                )
        else:
            assert is_valid, f"Expected validation to pass but got errors: {errors}"
            assert len(errors) == 0, f"Expected no errors but got: {errors}"
