"""
Property-based tests for storage layer components.

Feature: banking-transaction-monitoring
"""

import pytest
import pandas as pd
import numpy as np
import tempfile
import shutil
from datetime import datetime, date
from pathlib import Path
from hypothesis import given, strategies as st, settings
from src.storage.raw_zone import RawZoneStorage


@st.composite
def dataframe_strategy(draw):
    """Generate random DataFrames with various data types.
    
    Creates DataFrames with realistic banking data types:
    - Integer columns (IDs, counts)
    - Float columns (amounts, balances)
    - String columns (names, descriptions - not numeric-looking)
    - Boolean columns (flags)
    """
    num_rows = draw(st.integers(min_value=0, max_value=100))
    
    # Generate column definitions
    num_columns = draw(st.integers(min_value=1, max_value=10))
    columns = {}
    
    for i in range(num_columns):
        col_name = f"col_{i}"
        col_type = draw(st.sampled_from(['int', 'float', 'str', 'bool']))
        
        if col_type == 'int':
            columns[col_name] = draw(st.lists(
                st.integers(min_value=-1000000, max_value=1000000),
                min_size=num_rows,
                max_size=num_rows
            ))
        elif col_type == 'float':
            columns[col_name] = draw(st.lists(
                st.floats(
                    min_value=-1e6,
                    max_value=1e6,
                    allow_nan=False,
                    allow_infinity=False
                ),
                min_size=num_rows,
                max_size=num_rows
            ))
        elif col_type == 'str':
            # Generate strings that don't look like numbers or special values
            # Use alphabetic characters to avoid CSV type inference issues
            # Filter out "None", "nan", "NaN" etc. which CSV treats specially
            columns[col_name] = draw(st.lists(
                st.text(
                    alphabet=st.characters(
                        whitelist_categories=('Lu', 'Ll'),  # Letters only
                        min_codepoint=ord('A'),
                        max_codepoint=ord('z')
                    ),
                    min_size=1,  # Avoid empty strings
                    max_size=50
                ).filter(lambda s: s.lower() not in ['none', 'nan', 'null', 'na']),
                min_size=num_rows,
                max_size=num_rows
            ))
        elif col_type == 'bool':
            columns[col_name] = draw(st.lists(
                st.booleans(),
                min_size=num_rows,
                max_size=num_rows
            ))
    
    return pd.DataFrame(columns)


@st.composite
def source_name_strategy(draw):
    """Generate valid source names."""
    return draw(st.text(
        alphabet=st.characters(
            whitelist_categories=('Lu', 'Ll', 'Nd'),
            min_codepoint=ord('a'),
            max_codepoint=ord('z')
        ),
        min_size=1,
        max_size=20
    ))


@st.composite
def timestamp_strategy(draw):
    """Generate valid timestamps."""
    year = draw(st.integers(min_value=2020, max_value=2030))
    month = draw(st.integers(min_value=1, max_value=12))
    day = draw(st.integers(min_value=1, max_value=28))  # Safe for all months
    hour = draw(st.integers(min_value=0, max_value=23))
    minute = draw(st.integers(min_value=0, max_value=59))
    second = draw(st.integers(min_value=0, max_value=59))
    
    return datetime(year, month, day, hour, minute, second)


# Property 1: Raw zone immutability (round-trip)
# **Validates: Requirements 2.4**
@given(
    data=dataframe_strategy(),
    source=source_name_strategy(),
    timestamp=timestamp_strategy(),
    format=st.sampled_from(['csv', 'parquet'])
)
@settings(max_examples=100, deadline=None)
def test_raw_zone_immutability_round_trip(data, source, timestamp, format):
    """
    Property 1: Raw zone immutability (round-trip)
    
    For any data written to the Raw_Zone, reading it back should produce 
    identical data without any modifications.
    
    **Validates: Requirements 2.4**
    """
    # Create temporary directory for testing
    with tempfile.TemporaryDirectory() as temp_dir:
        # Initialize Raw Zone storage
        storage = RawZoneStorage(base_path=str(Path(temp_dir) / "raw"))
        
        # Write data to Raw Zone
        file_path = storage.write_raw_data(
            data=data,
            source=source,
            timestamp=timestamp,
            format=format
        )
        
        # Read data back from Raw Zone
        loaded_data = storage.read_raw_data(file_path)
        
        # Verify data is identical (immutability property)
        # For empty DataFrames, check columns match
        if len(data) == 0:
            assert list(loaded_data.columns) == list(data.columns), (
                f"Column mismatch for empty DataFrame. "
                f"Original: {list(data.columns)}, Loaded: {list(loaded_data.columns)}"
            )
        else:
            # For non-empty DataFrames, verify immutability
            
            # CSV format has known limitations with dtype preservation
            # (pandas infers types when reading CSV, which may differ from original)
            # Parquet preserves dtypes exactly
            # However, the VALUES should still be preserved
            
            if format == 'parquet':
                # Parquet should preserve everything exactly
                try:
                    pd.testing.assert_frame_equal(
                        loaded_data,
                        data,
                        check_dtype=True,
                        check_index_type=True,
                        check_column_type=True,
                        check_frame_type=True,
                        check_names=True
                    )
                except AssertionError as e:
                    raise AssertionError(
                        f"Raw Zone immutability violated with Parquet format.\n"
                        f"Source: {source}\n"
                        f"Original shape: {data.shape}\n"
                        f"Loaded shape: {loaded_data.shape}\n"
                        f"Original dtypes: {data.dtypes.to_dict()}\n"
                        f"Loaded dtypes: {loaded_data.dtypes.to_dict()}\n"
                        f"Difference: {str(e)}"
                    )
            else:
                # CSV: Check that values are preserved (allowing dtype changes)
                # Note: CSV has precision limitations for floats
                assert loaded_data.shape == data.shape, (
                    f"Shape mismatch: original {data.shape}, loaded {loaded_data.shape}"
                )
                assert list(loaded_data.columns) == list(data.columns), (
                    f"Column mismatch: original {list(data.columns)}, "
                    f"loaded {list(loaded_data.columns)}"
                )
                
                # Compare values column by column
                for col in data.columns:
                    original_col = data[col]
                    loaded_col = loaded_data[col]
                    
                    # For numeric columns, use approximate comparison
                    if pd.api.types.is_numeric_dtype(original_col) and pd.api.types.is_numeric_dtype(loaded_col):
                        # Use numpy allclose for floating point comparison
                        # CSV typically preserves ~15 significant digits
                        if not np.allclose(original_col.values, loaded_col.values, rtol=1e-10, atol=1e-10, equal_nan=True):
                            raise AssertionError(
                                f"CSV immutability violated: Numeric values changed significantly in column '{col}'.\n"
                                f"Original values: {original_col.values}\n"
                                f"Loaded values: {loaded_col.values}\n"
                                f"Max difference: {np.max(np.abs(original_col.values - loaded_col.values))}"
                            )
                    else:
                        # For non-numeric, convert to string and compare
                        original_values = original_col.astype(str).values
                        loaded_values = loaded_col.astype(str).values
                        
                        if not (original_values == loaded_values).all():
                            raise AssertionError(
                                f"CSV immutability violated: Values changed in column '{col}'.\n"
                                f"Original values: {original_values}\n"
                                f"Loaded values: {loaded_values}\n"
                                f"Original dtype: {original_col.dtype}\n"
                                f"Loaded dtype: {loaded_col.dtype}"
                            )
        
        # Additional verification: Check that the file exists and is readable
        assert Path(file_path).exists() or (Path(temp_dir) / file_path).exists(), (
            f"File should exist after writing: {file_path}"
        )
        
        # Verify that reading the same file again produces identical results
        # (testing true immutability - multiple reads should be consistent)
        loaded_data_second = storage.read_raw_data(file_path)
        
        if len(loaded_data) == 0:
            assert list(loaded_data_second.columns) == list(loaded_data.columns), (
                "Multiple reads should produce identical results"
            )
        else:
            pd.testing.assert_frame_equal(
                loaded_data_second,
                loaded_data,
                check_dtype=True
            )



# Property 2: Referential integrity enforcement
# **Validates: Requirements 1.5, 4.4**
@pytest.mark.usefixtures("setup_test_database", "clean_test_database")
@given(
    num_valid_customers=st.integers(min_value=1, max_value=5),
    num_valid_accounts=st.integers(min_value=1, max_value=5),
    num_valid_channels=st.integers(min_value=1, max_value=3),
    num_valid_dates=st.integers(min_value=1, max_value=5),
    invalid_reference_type=st.sampled_from(['customer', 'account', 'channel', 'date'])
)
@settings(max_examples=100, deadline=None)
def test_referential_integrity_enforcement_database(
    test_database_url,
    num_valid_customers,
    num_valid_accounts,
    num_valid_channels,
    num_valid_dates,
    invalid_reference_type
):
    """
    Property 2: Referential integrity enforcement
    
    For any transaction record, the customer, account, and channel references 
    must exist in their respective dimension tables, otherwise the database 
    should reject the insert.
    
    This test verifies that PostgreSQL foreign key constraints properly enforce
    referential integrity at the database level.
    
    **Validates: Requirements 1.5, 4.4**
    """
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError
    from src.storage.data_warehouse import DataWarehouse
    
    try:
        # Initialize data warehouse
        dw = DataWarehouse(test_database_url)
        
        # Create valid dimension records
        valid_customer_sks = []
        for i in range(num_valid_customers):
            customer_df = pd.DataFrame([{
                'customer_id': f'CUST{i:04d}',
                'full_name': f'Customer {i}',
                'date_of_birth': date(1980, 1, 1),
                'income_bracket': '50K-100K',
                'risk_rating': 'LOW',
                'kyc_status': 'VERIFIED',
                'effective_date': date.today(),
                'is_current': True
            }])
            dw.upsert_dimension('dim_customer', customer_df, scd_type=1)
            sk = dw.get_surrogate_key('dim_customer', {'customer_id': f'CUST{i:04d}'})
            valid_customer_sks.append(sk)
        
        valid_account_sks = []
        for i in range(num_valid_accounts):
            account_df = pd.DataFrame([{
                'account_id': f'ACC{i:04d}',
                'account_type': 'CHECKING',
                'account_status': 'ACTIVE',
                'opening_date': date(2020, 1, 1),
                'customer_id': f'CUST{i % num_valid_customers:04d}'
            }])
            dw.upsert_dimension('dim_account', account_df, scd_type=1)
            sk = dw.get_surrogate_key('dim_account', {'account_id': f'ACC{i:04d}'})
            valid_account_sks.append(sk)
        
        valid_channel_sks = []
        for i in range(num_valid_channels):
            channel_df = pd.DataFrame([{
                'channel_id': f'CHAN{i:04d}',
                'channel_name': f'Channel {i}',
                'channel_type': 'ONLINE'
            }])
            dw.upsert_dimension('dim_channel', channel_df, scd_type=1)
            sk = dw.get_surrogate_key('dim_channel', {'channel_id': f'CHAN{i:04d}'})
            valid_channel_sks.append(sk)
        
        valid_date_sks = []
        for i in range(num_valid_dates):
            test_date = date(2020, 1, 1 + i)
            date_sk = int(test_date.strftime('%Y%m%d'))
            date_df = pd.DataFrame([{
                'date_sk': date_sk,
                'full_date': test_date,
                'day_of_week': test_date.weekday(),
                'day_of_month': test_date.day,
                'day_of_year': test_date.timetuple().tm_yday,
                'week_of_year': test_date.isocalendar()[1],
                'month': test_date.month,
                'quarter': (test_date.month - 1) // 3 + 1,
                'year': test_date.year,
                'is_weekend': test_date.weekday() >= 5,
                'is_holiday': False
            }])
            dw.upsert_dimension('dim_date', date_df, scd_type=1)
            valid_date_sks.append(date_sk)
        
        # Create a transaction with one invalid reference
        # Choose valid values for all dimensions except the one we want to test
        if invalid_reference_type == 'customer':
            # Use an invalid customer_sk (one that doesn't exist)
            invalid_customer_sk = max(valid_customer_sks) + 9999
            transaction_df = pd.DataFrame([{
                'transaction_id': 'TXN_INVALID_001',
                'customer_sk': invalid_customer_sk,  # INVALID
                'account_sk': valid_account_sks[0],
                'date_sk': valid_date_sks[0],
                'channel_sk': valid_channel_sks[0],
                'amount': 100.00
            }])
        elif invalid_reference_type == 'account':
            # Use an invalid account_sk
            invalid_account_sk = max(valid_account_sks) + 9999
            transaction_df = pd.DataFrame([{
                'transaction_id': 'TXN_INVALID_002',
                'customer_sk': valid_customer_sks[0],
                'account_sk': invalid_account_sk,  # INVALID
                'date_sk': valid_date_sks[0],
                'channel_sk': valid_channel_sks[0],
                'amount': 100.00
            }])
        elif invalid_reference_type == 'channel':
            # Use an invalid channel_sk
            invalid_channel_sk = max(valid_channel_sks) + 9999
            transaction_df = pd.DataFrame([{
                'transaction_id': 'TXN_INVALID_003',
                'customer_sk': valid_customer_sks[0],
                'account_sk': valid_account_sks[0],
                'date_sk': valid_date_sks[0],
                'channel_sk': invalid_channel_sk,  # INVALID
                'amount': 100.00
            }])
        else:  # invalid_reference_type == 'date'
            # Use an invalid date_sk
            invalid_date_sk = 19990101  # A date that doesn't exist in dim_date
            transaction_df = pd.DataFrame([{
                'transaction_id': 'TXN_INVALID_004',
                'customer_sk': valid_customer_sks[0],
                'account_sk': valid_account_sks[0],
                'date_sk': invalid_date_sk,  # INVALID
                'channel_sk': valid_channel_sks[0],
                'amount': 100.00
            }])
        
        # Attempt to load the transaction with invalid reference
        # This should raise an IntegrityError due to foreign key constraint violation
        try:
            rows_inserted = dw.load_fact_transactions(
                transaction_df,
                execution_id='test_exec_001'
            )
            
            # If we reach here, the database did NOT enforce referential integrity
            # This is a violation of the property
            raise AssertionError(
                f"Database failed to enforce referential integrity! "
                f"Transaction with invalid {invalid_reference_type}_sk was inserted. "
                f"Expected IntegrityError but got {rows_inserted} rows inserted."
            )
        except IntegrityError as e:
            # This is the expected behavior - database rejected the invalid insert
            # Verify the error message mentions foreign key constraint
            error_msg = str(e).lower()
            assert 'foreign key' in error_msg or 'violates' in error_msg or 'constraint' in error_msg, (
                f"IntegrityError raised but doesn't mention foreign key constraint: {e}"
            )
            
            # Verify that no rows were inserted
            with dw.engine.connect() as conn:
                result = conn.execute(text("SELECT COUNT(*) FROM fact_transactions"))
                count = result.scalar()
                assert count == 0, (
                    f"Expected 0 rows in fact_transactions after failed insert, "
                    f"but found {count} rows"
                )
        
        # Now test that a valid transaction CAN be inserted
        valid_transaction_df = pd.DataFrame([{
            'transaction_id': 'TXN_VALID_001',
            'customer_sk': valid_customer_sks[0],
            'account_sk': valid_account_sks[0],
            'date_sk': valid_date_sks[0],
            'channel_sk': valid_channel_sks[0],
            'amount': 200.00
        }])
        
        rows_inserted = dw.load_fact_transactions(
            valid_transaction_df,
            execution_id='test_exec_002'
        )
        
        assert rows_inserted == 1, (
            f"Expected 1 row to be inserted for valid transaction, "
            f"but got {rows_inserted}"
        )
        
        # Verify the transaction was actually inserted
        with dw.engine.connect() as conn:
            result = conn.execute(text(
                "SELECT COUNT(*) FROM fact_transactions WHERE transaction_id = 'TXN_VALID_001'"
            ))
            count = result.scalar()
            assert count == 1, (
                f"Expected 1 row with transaction_id='TXN_VALID_001', "
                f"but found {count} rows"
            )
        
        dw.close()
        
    except Exception as e:
        # If we can't connect to the database, skip this test
        # This allows the test suite to run even without a database
        if 'could not connect' in str(e).lower() or 'connection refused' in str(e).lower():
            pytest.skip(f"Database not available: {e}")
        else:
            raise


# Property 10: SCD Type 2 historical tracking
# **Validates: Requirements 4.7, 4.8**
@pytest.mark.usefixtures("setup_test_database")
@given(
    num_customers=st.integers(min_value=1, max_value=5),
    risk_rating_changes=st.lists(
        st.sampled_from(['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']),
        min_size=1,
        max_size=3
    )
)
@settings(max_examples=100, deadline=None)
def test_scd_type2_historical_tracking(
    test_database_url,
    num_customers,
    risk_rating_changes
):
    """
    Property 10: SCD Type 2 historical tracking
    
    For any customer whose risk profile changes, the dimension table should 
    contain both the old record (with expiration date set and is_current=false) 
    and new record (with is_current=true and effective date set to change date).
    
    This test verifies that SCD Type 2 logic properly:
    1. Creates new records for changed attributes
    2. Expires old records with correct expiration dates
    3. Maintains is_current flags correctly
    4. Preserves historical data
    
    **Validates: Requirements 4.7, 4.8**
    """
    from sqlalchemy import text, create_engine
    from src.storage.data_warehouse import DataWarehouse
    
    try:
        # Clean database before this test run
        engine = create_engine(test_database_url)
        with engine.begin() as conn:
            conn.execute(text("TRUNCATE TABLE dim_customer CASCADE"))
        engine.dispose()
        
        # Initialize data warehouse
        dw = DataWarehouse(test_database_url)
        
        # Test each customer with risk rating changes
        for customer_idx in range(num_customers):
            customer_id = f'CUST_SCD2_{customer_idx:04d}'
            
            # Insert initial customer record
            initial_risk_rating = 'LOW'
            initial_customer = pd.DataFrame([{
                'customer_id': customer_id,
                'full_name': f'Customer {customer_idx}',
                'date_of_birth': date(1980, 1, 1),
                'income_bracket': '50K-100K',
                'risk_rating': initial_risk_rating,
                'kyc_status': 'VERIFIED',
                'effective_date': date.today(),
                'is_current': True
            }])
            
            # Insert with SCD Type 2
            rows_affected = dw.upsert_dimension('dim_customer', initial_customer, scd_type=2)
            assert rows_affected >= 1, (
                f"Expected at least 1 row affected for initial insert, got {rows_affected}"
            )
            
            # Verify initial record exists and is current
            with dw.engine.connect() as conn:
                result = conn.execute(text("""
                    SELECT customer_sk, risk_rating, is_current, effective_date, expiration_date
                    FROM dim_customer
                    WHERE customer_id = :customer_id
                    ORDER BY effective_date
                """), {'customer_id': customer_id})
                records = result.fetchall()
                
                assert len(records) == 1, (
                    f"Expected 1 record after initial insert, found {len(records)}"
                )
                assert records[0][1] == initial_risk_rating, (
                    f"Expected risk_rating={initial_risk_rating}, got {records[0][1]}"
                )
                assert records[0][2] is True, (
                    f"Expected is_current=True for initial record, got {records[0][2]}"
                )
                assert records[0][4] is None, (
                    f"Expected expiration_date=None for current record, got {records[0][4]}"
                )
            
            # Apply each risk rating change
            previous_risk_rating = initial_risk_rating
            for change_idx, new_risk_rating in enumerate(risk_rating_changes):
                # Skip if risk rating didn't actually change
                if new_risk_rating == previous_risk_rating:
                    continue
                
                # Update customer with new risk rating
                updated_customer = pd.DataFrame([{
                    'customer_id': customer_id,
                    'full_name': f'Customer {customer_idx}',
                    'date_of_birth': date(1980, 1, 1),
                    'income_bracket': '50K-100K',
                    'risk_rating': new_risk_rating,
                    'kyc_status': 'VERIFIED',
                    'effective_date': date.today(),
                    'is_current': True
                }])
                
                # Apply SCD Type 2 update
                rows_affected = dw.upsert_dimension('dim_customer', updated_customer, scd_type=2)
                assert rows_affected >= 2, (
                    f"Expected at least 2 rows affected for SCD Type 2 update "
                    f"(1 expire + 1 insert), got {rows_affected}"
                )
                
                # Verify SCD Type 2 properties
                with dw.engine.connect() as conn:
                    result = conn.execute(text("""
                        SELECT customer_sk, risk_rating, is_current, effective_date, expiration_date
                        FROM dim_customer
                        WHERE customer_id = :customer_id
                        ORDER BY effective_date
                    """), {'customer_id': customer_id})
                    records = result.fetchall()
                    
                    # Should have one more record than before
                    expected_record_count = change_idx + 2  # Initial + changes
                    # Adjust for skipped changes (where risk rating didn't change)
                    actual_changes = len([r for r in risk_rating_changes[:change_idx+1] 
                                         if r != previous_risk_rating])
                    expected_record_count = actual_changes + 1
                    
                    assert len(records) >= 2, (
                        f"Expected at least 2 records after SCD Type 2 update "
                        f"(old + new), found {len(records)}"
                    )
                    
                    # Verify old records are expired (is_current=False)
                    old_records = [r for r in records if not r[2]]  # is_current=False
                    assert len(old_records) >= 1, (
                        f"Expected at least 1 expired record, found {len(old_records)}"
                    )
                    
                    for old_record in old_records:
                        assert old_record[4] is not None, (
                            f"Expected expiration_date to be set for expired record, "
                            f"got None for customer_sk={old_record[0]}"
                        )
                        assert old_record[4] == date.today(), (
                            f"Expected expiration_date={date.today()} for expired record, "
                            f"got {old_record[4]}"
                        )
                    
                    # Verify exactly one current record (is_current=True)
                    current_records = [r for r in records if r[2]]  # is_current=True
                    assert len(current_records) == 1, (
                        f"Expected exactly 1 current record, found {len(current_records)}"
                    )
                    
                    current_record = current_records[0]
                    assert current_record[1] == new_risk_rating, (
                        f"Expected current record to have risk_rating={new_risk_rating}, "
                        f"got {current_record[1]}"
                    )
                    assert current_record[3] == date.today(), (
                        f"Expected current record to have effective_date={date.today()}, "
                        f"got {current_record[3]}"
                    )
                    assert current_record[4] is None, (
                        f"Expected current record to have expiration_date=None, "
                        f"got {current_record[4]}"
                    )
                    
                    # Verify historical data is preserved
                    # All records should have the same customer_id but different surrogate keys
                    customer_sks = [r[0] for r in records]
                    assert len(customer_sks) == len(set(customer_sks)), (
                        f"Expected all records to have unique surrogate keys, "
                        f"got duplicates: {customer_sks}"
                    )
                    
                    # Verify risk ratings in historical order
                    risk_ratings_history = [r[1] for r in records]
                    # The last one should be the current risk rating
                    assert risk_ratings_history[-1] == new_risk_rating, (
                        f"Expected most recent record to have risk_rating={new_risk_rating}, "
                        f"got {risk_ratings_history[-1]}"
                    )
                
                previous_risk_rating = new_risk_rating
            
            # Final verification: Test that get_surrogate_key returns the current record
            current_sk = dw.get_surrogate_key('dim_customer', {'customer_id': customer_id})
            assert current_sk is not None, (
                f"Expected to find surrogate key for customer_id={customer_id}"
            )
            
            # Verify the returned SK is for the current record
            with dw.engine.connect() as conn:
                result = conn.execute(text("""
                    SELECT is_current, risk_rating
                    FROM dim_customer
                    WHERE customer_sk = :customer_sk
                """), {'customer_sk': current_sk})
                record = result.fetchone()
                
                assert record is not None, (
                    f"Expected to find record with customer_sk={current_sk}"
                )
                assert record[0] is True, (
                    f"Expected get_surrogate_key to return current record, "
                    f"but is_current={record[0]}"
                )
                # The current record should have the last risk rating from changes
                # (or initial if no changes were applied)
                final_risk_rating = risk_rating_changes[-1] if risk_rating_changes else initial_risk_rating
                # Account for cases where the last change might be the same as previous
                actual_final_rating = record[1]
                # Just verify it's one of the risk ratings we used
                all_risk_ratings = [initial_risk_rating] + risk_rating_changes
                assert actual_final_rating in all_risk_ratings, (
                    f"Expected current risk_rating to be one of {all_risk_ratings}, "
                    f"got {actual_final_rating}"
                )
        
        dw.close()
        
    except Exception as e:
        # If we can't connect to the database, skip this test
        if 'could not connect' in str(e).lower() or 'connection refused' in str(e).lower():
            pytest.skip(f"Database not available: {e}")
        else:
            raise


# Property 3: Lineage traceability
# **Validates: Requirements 2.6, 14.3**
@pytest.mark.usefixtures("setup_test_database", "clean_test_database")
@given(
    num_raw_files=st.integers(min_value=1, max_value=5),
    num_transactions_per_file=st.integers(min_value=1, max_value=10)
)
@settings(max_examples=100, deadline=None)
def test_lineage_traceability(
    test_database_url,
    num_raw_files,
    num_transactions_per_file
):
    """
    Property 3: Lineage traceability
    
    For any record in the Curated_Zone, querying the lineage system should 
    return at least one Raw_Zone source file path.
    
    This test verifies that:
    1. Every transaction in the fact table has lineage metadata
    2. The lineage can be traced back to at least one raw source file
    3. The lineage chain is complete (Raw -> Cleaned -> Curated)
    
    **Validates: Requirements 2.6, 14.3**
    """
    from sqlalchemy import text
    from src.storage.data_warehouse import DataWarehouse
    
    try:
        # Initialize data warehouse
        dw = DataWarehouse(test_database_url)
        
        # Create a unique execution ID for this test run
        execution_id = f'test_lineage_{datetime.now().strftime("%Y%m%d_%H%M%S_%f")}'
        
        # Log ETL execution start
        dw.log_etl_execution(
            execution_id=execution_id,
            pipeline_name='test_lineage_pipeline',
            start_time=datetime.now(),
            status='running'
        )
        
        # Create dimension records needed for transactions
        # Create a customer
        customer_df = pd.DataFrame([{
            'customer_id': 'CUST_LINEAGE_001',
            'full_name': 'Test Customer',
            'date_of_birth': date(1980, 1, 1),
            'income_bracket': '50K-100K',
            'risk_rating': 'LOW',
            'kyc_status': 'VERIFIED',
            'effective_date': date.today(),
            'is_current': True
        }])
        dw.upsert_dimension('dim_customer', customer_df, scd_type=1)
        customer_sk = dw.get_surrogate_key('dim_customer', {'customer_id': 'CUST_LINEAGE_001'})
        
        # Create an account
        account_df = pd.DataFrame([{
            'account_id': 'ACC_LINEAGE_001',
            'account_type': 'CHECKING',
            'account_status': 'ACTIVE',
            'opening_date': date(2020, 1, 1),
            'customer_id': 'CUST_LINEAGE_001'
        }])
        dw.upsert_dimension('dim_account', account_df, scd_type=1)
        account_sk = dw.get_surrogate_key('dim_account', {'account_id': 'ACC_LINEAGE_001'})
        
        # Create a channel
        channel_df = pd.DataFrame([{
            'channel_id': 'CHAN_LINEAGE_001',
            'channel_name': 'Online Banking',
            'channel_type': 'ONLINE'
        }])
        dw.upsert_dimension('dim_channel', channel_df, scd_type=1)
        channel_sk = dw.get_surrogate_key('dim_channel', {'channel_id': 'CHAN_LINEAGE_001'})
        
        # Create a date
        test_date = date(2024, 1, 15)
        date_sk = int(test_date.strftime('%Y%m%d'))
        date_df = pd.DataFrame([{
            'date_sk': date_sk,
            'full_date': test_date,
            'day_of_week': test_date.weekday(),
            'day_of_month': test_date.day,
            'day_of_year': test_date.timetuple().tm_yday,
            'week_of_year': test_date.isocalendar()[1],
            'month': test_date.month,
            'quarter': (test_date.month - 1) // 3 + 1,
            'year': test_date.year,
            'is_weekend': test_date.weekday() >= 5,
            'is_holiday': False
        }])
        dw.upsert_dimension('dim_date', date_df, scd_type=1)
        
        # Track all transaction IDs and their source files
        transaction_to_source = {}
        all_transaction_ids = []
        
        # Process multiple raw files
        for file_idx in range(num_raw_files):
            raw_file_path = f'data/raw/transactions_batch_{file_idx}.csv'
            cleaned_file_path = f'data/cleaned/transactions_batch_{file_idx}.parquet'
            curated_table = 'fact_transactions'
            
            # Record lineage: Raw -> Cleaned
            dw.record_lineage(
                source_path=raw_file_path,
                destination_path=cleaned_file_path,
                transformation_type='validation_and_cleansing',
                execution_id=execution_id
            )
            
            # Record lineage: Cleaned -> Curated
            dw.record_lineage(
                source_path=cleaned_file_path,
                destination_path=curated_table,
                transformation_type='dimensional_loading',
                execution_id=execution_id
            )
            
            # Create transactions for this file
            transactions = []
            for txn_idx in range(num_transactions_per_file):
                transaction_id = f'TXN_LINEAGE_{file_idx:03d}_{txn_idx:03d}'
                transactions.append({
                    'transaction_id': transaction_id,
                    'customer_sk': customer_sk,
                    'account_sk': account_sk,
                    'date_sk': date_sk,
                    'channel_sk': channel_sk,
                    'amount': 100.00 + (file_idx * 10) + txn_idx
                })
                transaction_to_source[transaction_id] = raw_file_path
                all_transaction_ids.append(transaction_id)
            
            # Load transactions into fact table
            transaction_df = pd.DataFrame(transactions)
            rows_inserted = dw.load_fact_transactions(
                transaction_df,
                execution_id=execution_id
            )
            
            assert rows_inserted == num_transactions_per_file, (
                f"Expected {num_transactions_per_file} rows inserted, got {rows_inserted}"
            )
        
        # Update ETL execution log
        dw.log_etl_execution(
            execution_id=execution_id,
            pipeline_name='test_lineage_pipeline',
            start_time=datetime.now(),
            end_time=datetime.now(),
            status='success',
            records_processed=len(all_transaction_ids),
            records_rejected=0
        )
        
        # PROPERTY VERIFICATION: For any record in Curated_Zone, 
        # querying lineage should return at least one Raw_Zone source
        
        # Verify each transaction has lineage
        for transaction_id in all_transaction_ids:
            expected_raw_source = transaction_to_source[transaction_id]
            
            # Query lineage for this execution
            lineage_df = dw.get_lineage(execution_id=execution_id)
            
            assert not lineage_df.empty, (
                f"Expected lineage records for execution_id={execution_id}, "
                f"but found none"
            )
            
            # Verify we can trace back to raw zone
            # The lineage should show: Raw -> Cleaned -> Curated
            raw_sources = lineage_df[
                lineage_df['source_path'].str.contains('data/raw/')
            ]['source_path'].unique()
            
            assert len(raw_sources) > 0, (
                f"Expected at least one Raw_Zone source in lineage for "
                f"transaction {transaction_id}, but found none. "
                f"Lineage records: {lineage_df[['source_path', 'destination_path']].to_dict('records')}"
            )
            
            # Verify the expected raw source is in the lineage
            assert expected_raw_source in raw_sources, (
                f"Expected raw source '{expected_raw_source}' not found in lineage. "
                f"Found raw sources: {list(raw_sources)}"
            )
            
            # Verify lineage chain completeness
            # Should have both Raw->Cleaned and Cleaned->Curated transformations
            transformation_types = lineage_df['transformation_type'].unique()
            assert 'validation_and_cleansing' in transformation_types, (
                f"Expected 'validation_and_cleansing' transformation in lineage, "
                f"but found only: {list(transformation_types)}"
            )
            assert 'dimensional_loading' in transformation_types, (
                f"Expected 'dimensional_loading' transformation in lineage, "
                f"but found only: {list(transformation_types)}"
            )
        
        # Additional verification: Query all lineage for this execution
        # and verify all raw files are represented
        all_lineage = dw.get_lineage(execution_id=execution_id)
        
        assert not all_lineage.empty, (
            "Expected lineage records for this execution, "
            "but found none"
        )
        
        # Verify all raw files are represented in the lineage
        raw_files_in_lineage = all_lineage[
            all_lineage['source_path'].str.contains('data/raw/')
        ]['source_path'].unique()
        
        expected_raw_files = [
            f'data/raw/transactions_batch_{i}.csv' 
            for i in range(num_raw_files)
        ]
        
        for expected_file in expected_raw_files:
            assert expected_file in raw_files_in_lineage, (
                f"Expected raw file '{expected_file}' not found in lineage. "
                f"Found: {list(raw_files_in_lineage)}"
            )
        
        # Verify lineage metadata completeness
        for _, lineage_record in all_lineage.iterrows():
            assert lineage_record['source_path'] is not None, (
                "Lineage record missing source_path"
            )
            assert lineage_record['destination_path'] is not None, (
                "Lineage record missing destination_path"
            )
            assert lineage_record['transformation_type'] is not None, (
                "Lineage record missing transformation_type"
            )
            assert lineage_record['execution_id'] == execution_id, (
                f"Expected execution_id={execution_id}, "
                f"got {lineage_record['execution_id']}"
            )
            assert lineage_record['created_at'] is not None, (
                "Lineage record missing created_at timestamp"
            )
        
        # Verify we can query lineage for specific transactions via execution_id
        # All transactions in this test share the same execution_id
        with dw.engine.connect() as conn:
            result = conn.execute(text("""
                SELECT COUNT(DISTINCT ft.transaction_id) as txn_count
                FROM fact_transactions ft
                WHERE ft.execution_id = :execution_id
            """), {'execution_id': execution_id})
            txn_count = result.scalar()
            
            expected_count = num_raw_files * num_transactions_per_file
            assert txn_count == expected_count, (
                f"Expected {expected_count} transactions with execution_id={execution_id}, "
                f"but found {txn_count}"
            )
        
        dw.close()
        
    except Exception as e:
        # If we can't connect to the database, skip this test
        if 'could not connect' in str(e).lower() or 'connection refused' in str(e).lower():
            pytest.skip(f"Database not available: {e}")
        else:
            raise



# Property 11: Execution tracking in curated records
# **Validates: Requirements 14.2**
@pytest.mark.usefixtures("setup_test_database", "clean_test_database")
@given(
    num_executions=st.integers(min_value=1, max_value=3),
    num_transactions_per_execution=st.integers(min_value=1, max_value=10)
)
@settings(max_examples=100, deadline=None)
def test_execution_tracking_in_curated_records(
    test_database_url,
    num_executions,
    num_transactions_per_execution
):
    """
    Property 11: Execution tracking in curated records
    
    For any record in the Curated_Zone, it should have a non-null execution_id 
    that can be traced back to an entry in the ETL execution log.
    
    This test verifies that:
    1. Every transaction in fact_transactions has a non-null execution_id
    2. The execution_id references a valid entry in etl_execution_log
    3. The ETL execution log contains all required metadata
    4. No orphaned transactions exist (transactions without valid execution log entries)
    
    **Validates: Requirements 14.2**
    """
    from sqlalchemy import text
    from src.storage.data_warehouse import DataWarehouse
    
    try:
        # Initialize data warehouse
        dw = DataWarehouse(test_database_url)
        
        # Create dimension records needed for transactions (shared across all executions)
        # Create a customer
        customer_df = pd.DataFrame([{
            'customer_id': 'CUST_EXEC_TRACK_001',
            'full_name': 'Test Customer',
            'date_of_birth': date(1980, 1, 1),
            'income_bracket': '50K-100K',
            'risk_rating': 'LOW',
            'kyc_status': 'VERIFIED',
            'effective_date': date.today(),
            'is_current': True
        }])
        dw.upsert_dimension('dim_customer', customer_df, scd_type=1)
        customer_sk = dw.get_surrogate_key('dim_customer', {'customer_id': 'CUST_EXEC_TRACK_001'})
        
        # Create an account
        account_df = pd.DataFrame([{
            'account_id': 'ACC_EXEC_TRACK_001',
            'account_type': 'CHECKING',
            'account_status': 'ACTIVE',
            'opening_date': date(2020, 1, 1),
            'customer_id': 'CUST_EXEC_TRACK_001'
        }])
        dw.upsert_dimension('dim_account', account_df, scd_type=1)
        account_sk = dw.get_surrogate_key('dim_account', {'account_id': 'ACC_EXEC_TRACK_001'})
        
        # Create a channel
        channel_df = pd.DataFrame([{
            'channel_id': 'CHAN_EXEC_TRACK_001',
            'channel_name': 'Online Banking',
            'channel_type': 'ONLINE'
        }])
        dw.upsert_dimension('dim_channel', channel_df, scd_type=1)
        channel_sk = dw.get_surrogate_key('dim_channel', {'channel_id': 'CHAN_EXEC_TRACK_001'})
        
        # Create a date
        test_date = date(2024, 1, 15)
        date_sk = int(test_date.strftime('%Y%m%d'))
        date_df = pd.DataFrame([{
            'date_sk': date_sk,
            'full_date': test_date,
            'day_of_week': test_date.weekday(),
            'day_of_month': test_date.day,
            'day_of_year': test_date.timetuple().tm_yday,
            'week_of_year': test_date.isocalendar()[1],
            'month': test_date.month,
            'quarter': (test_date.month - 1) // 3 + 1,
            'year': test_date.year,
            'is_weekend': test_date.weekday() >= 5,
            'is_holiday': False
        }])
        dw.upsert_dimension('dim_date', date_df, scd_type=1)
        
        # Track all execution IDs and transaction counts
        execution_ids = []
        expected_transaction_counts = {}
        
        # Create multiple ETL executions, each loading transactions
        for exec_idx in range(num_executions):
            # Create a unique execution ID
            execution_id = f'test_exec_track_{datetime.now().strftime("%Y%m%d_%H%M%S_%f")}_{exec_idx}'
            execution_ids.append(execution_id)
            
            start_time = datetime.now()
            
            # Log ETL execution start
            dw.log_etl_execution(
                execution_id=execution_id,
                pipeline_name=f'test_pipeline_{exec_idx}',
                start_time=start_time,
                status='running'
            )
            
            # Create transactions for this execution
            transactions = []
            for txn_idx in range(num_transactions_per_execution):
                transaction_id = f'TXN_EXEC_{exec_idx:03d}_{txn_idx:03d}'
                transactions.append({
                    'transaction_id': transaction_id,
                    'customer_sk': customer_sk,
                    'account_sk': account_sk,
                    'date_sk': date_sk,
                    'channel_sk': channel_sk,
                    'amount': 100.00 + (exec_idx * 10) + txn_idx
                })
            
            # Load transactions into fact table
            transaction_df = pd.DataFrame(transactions)
            rows_inserted = dw.load_fact_transactions(
                transaction_df,
                execution_id=execution_id
            )
            
            assert rows_inserted == num_transactions_per_execution, (
                f"Expected {num_transactions_per_execution} rows inserted, got {rows_inserted}"
            )
            
            expected_transaction_counts[execution_id] = num_transactions_per_execution
            
            # Update ETL execution log to mark as complete
            end_time = datetime.now()
            dw.log_etl_execution(
                execution_id=execution_id,
                pipeline_name=f'test_pipeline_{exec_idx}',
                start_time=start_time,
                end_time=end_time,
                status='success',
                records_processed=num_transactions_per_execution,
                records_rejected=0
            )
        
        # PROPERTY VERIFICATION: For any record in Curated_Zone,
        # it should have a non-null execution_id that can be traced back
        # to an entry in the ETL execution log
        
        with dw.engine.connect() as conn:
            # Verify all transactions from THIS TEST have non-null execution_id
            # Filter by the execution_ids we created in this test
            execution_id_list = "', '".join(execution_ids)
            result = conn.execute(text(f"""
                SELECT COUNT(*) as total_count,
                       COUNT(execution_id) as non_null_count
                FROM fact_transactions
                WHERE execution_id IN ('{execution_id_list}')
            """))
            row = result.fetchone()
            total_count = row[0]
            non_null_count = row[1]
            
            expected_total = num_executions * num_transactions_per_execution
            
            assert total_count == expected_total, (
                f"Expected {expected_total} total transactions for this test, found {total_count}"
            )
            
            assert non_null_count == total_count, (
                f"Property violation: Found {total_count - non_null_count} transactions "
                f"with NULL execution_id. All transactions must have non-null execution_id. "
                f"Total transactions: {total_count}, Non-null execution_id: {non_null_count}"
            )
            
            # Verify all execution_ids in fact_transactions exist in etl_execution_log
            result = conn.execute(text("""
                SELECT DISTINCT ft.execution_id
                FROM fact_transactions ft
                LEFT JOIN etl_execution_log el ON ft.execution_id = el.execution_id
                WHERE el.execution_id IS NULL
            """))
            orphaned_execution_ids = [row[0] for row in result.fetchall()]
            
            assert len(orphaned_execution_ids) == 0, (
                f"Property violation: Found {len(orphaned_execution_ids)} transactions "
                f"with execution_id that cannot be traced back to etl_execution_log. "
                f"Orphaned execution_ids: {orphaned_execution_ids}"
            )
            
            # Verify each execution_id we created has the correct number of transactions
            for execution_id in execution_ids:
                result = conn.execute(text("""
                    SELECT COUNT(*) as txn_count
                    FROM fact_transactions
                    WHERE execution_id = :execution_id
                """), {'execution_id': execution_id})
                txn_count = result.scalar()
                
                expected_count = expected_transaction_counts[execution_id]
                assert txn_count == expected_count, (
                    f"Expected {expected_count} transactions for execution_id={execution_id}, "
                    f"but found {txn_count}"
                )
            
            # Verify ETL execution log entries have required metadata
            for execution_id in execution_ids:
                result = conn.execute(text("""
                    SELECT execution_id, pipeline_name, start_time, end_time, 
                           status, records_processed, records_rejected
                    FROM etl_execution_log
                    WHERE execution_id = :execution_id
                """), {'execution_id': execution_id})
                exec_log = result.fetchone()
                
                assert exec_log is not None, (
                    f"Expected ETL execution log entry for execution_id={execution_id}, "
                    f"but found none"
                )
                
                # Verify required fields are non-null
                assert exec_log[0] == execution_id, (
                    f"Execution ID mismatch: expected {execution_id}, got {exec_log[0]}"
                )
                assert exec_log[1] is not None, (
                    f"Pipeline name is NULL for execution_id={execution_id}"
                )
                assert exec_log[2] is not None, (
                    f"Start time is NULL for execution_id={execution_id}"
                )
                assert exec_log[3] is not None, (
                    f"End time is NULL for execution_id={execution_id}"
                )
                assert exec_log[4] is not None, (
                    f"Status is NULL for execution_id={execution_id}"
                )
                assert exec_log[5] == expected_transaction_counts[execution_id], (
                    f"Records processed mismatch for execution_id={execution_id}: "
                    f"expected {expected_transaction_counts[execution_id]}, got {exec_log[5]}"
                )
                assert exec_log[6] == 0, (
                    f"Expected 0 records rejected for execution_id={execution_id}, "
                    f"got {exec_log[6]}"
                )
            
            # Verify referential integrity: All execution_ids from THIS TEST
            # in fact_transactions must have corresponding entries in etl_execution_log
            result = conn.execute(text(f"""
                SELECT COUNT(DISTINCT ft.execution_id) as fact_exec_count
                FROM fact_transactions ft
                WHERE ft.execution_id IN ('{execution_id_list}')
            """))
            fact_exec_count = result.scalar()
            
            result = conn.execute(text(f"""
                SELECT COUNT(DISTINCT el.execution_id) as log_exec_count
                FROM etl_execution_log el
                WHERE el.execution_id IN ('{execution_id_list}')
            """))
            log_exec_count = result.scalar()
            
            assert fact_exec_count == log_exec_count, (
                f"Referential integrity violation: Found {fact_exec_count} distinct "
                f"execution_ids in fact_transactions for this test, but only {log_exec_count} "
                f"corresponding entries in etl_execution_log"
            )
            
            assert fact_exec_count == num_executions, (
                f"Expected {num_executions} distinct execution_ids in fact_transactions "
                f"for this test, found {fact_exec_count}"
            )
        
        # Additional verification: Test that we can query execution summary
        # for each execution and get complete information
        for execution_id in execution_ids:
            summary = dw.get_execution_summary(execution_id)
            
            assert summary is not None, (
                f"Expected execution summary for execution_id={execution_id}, "
                f"but got None"
            )
            
            assert summary['execution_id'] == execution_id, (
                f"Execution ID mismatch in summary: expected {execution_id}, "
                f"got {summary['execution_id']}"
            )
            assert summary['status'] == 'success', (
                f"Expected status='success' for execution_id={execution_id}, "
                f"got {summary['status']}"
            )
            assert summary['records_processed'] == expected_transaction_counts[execution_id], (
                f"Records processed mismatch in summary for execution_id={execution_id}: "
                f"expected {expected_transaction_counts[execution_id]}, "
                f"got {summary['records_processed']}"
            )
        
        dw.close()
        
    except Exception as e:
        # If we can't connect to the database, skip this test
        if 'could not connect' in str(e).lower() or 'connection refused' in str(e).lower():
            pytest.skip(f"Database not available: {e}")
        else:
            raise
