"""
Property-based tests for ETL pipeline components.

Feature: banking-transaction-monitoring
"""

import pytest
import pandas as pd
import numpy as np
from hypothesis import given, strategies as st, settings, assume
from src.etl.schema_validator import SchemaValidator


@st.composite
def schema_definition_strategy(draw):
    """Generate random but valid schema definitions.
    
    Creates schema definitions with:
    - Required columns (subset of all columns)
    - Column specifications with types and nullable constraints
    - Various data types: int64, float64, object, datetime64, bool
    """
    # Generate 1-10 columns
    num_columns = draw(st.integers(min_value=1, max_value=10))
    
    # Generate column names
    column_names = [f"col_{i}" for i in range(num_columns)]
    
    # Choose which columns are required (at least 1, at most all)
    num_required = draw(st.integers(min_value=1, max_value=num_columns))
    required_columns = draw(st.lists(
        st.sampled_from(column_names),
        min_size=num_required,
        max_size=num_required,
        unique=True
    ))
    
    # Generate column specifications
    columns_spec = {}
    for col_name in column_names:
        col_type = draw(st.sampled_from(['int64', 'float64', 'object', 'datetime64', 'bool']))
        nullable = draw(st.booleans())
        
        columns_spec[col_name] = {
            'type': col_type,
            'nullable': nullable,
            'description': f'Column {col_name}'
        }
    
    schema_name = draw(st.text(
        alphabet=st.characters(whitelist_categories=('Lu', 'Ll'), min_codepoint=ord('a'), max_codepoint=ord('z')),
        min_size=1,
        max_size=20
    ))
    
    return {
        'name': schema_name,
        'description': f'Test schema {schema_name}',
        'required_columns': required_columns,
        'columns': columns_spec
    }


@st.composite
def dataframe_with_violations_strategy(draw, schema_definition):
    """Generate dataframes that violate the given schema.
    
    Creates dataframes with one or more of:
    - Missing required columns
    - Incorrect data types
    - Null values in non-nullable columns
    """
    violation_type = draw(st.sampled_from([
        'missing_columns',
        'incorrect_types',
        'nullable_violations',
        'multiple_violations'
    ]))
    
    columns_spec = schema_definition['columns']
    required_columns = schema_definition['required_columns']
    
    # Generate number of rows
    num_rows = draw(st.integers(min_value=1, max_value=20))
    
    if violation_type == 'missing_columns':
        # Create dataframe missing at least one required column
        available_columns = list(columns_spec.keys())
        # Remove at least one required column
        num_to_remove = draw(st.integers(min_value=1, max_value=len(required_columns)))
        columns_to_remove = draw(st.lists(
            st.sampled_from(required_columns),
            min_size=num_to_remove,
            max_size=num_to_remove,
            unique=True
        ))
        
        columns_to_include = [col for col in available_columns if col not in columns_to_remove]
        assume(len(columns_to_include) > 0)  # Need at least one column
        
        # Generate data for included columns WITH CORRECT TYPES
        data = {}
        for col_name in columns_to_include:
            col_spec = columns_spec[col_name]
            # Generate data with CORRECT type (not wrong type)
            data[col_name] = _generate_column_data(draw, col_spec, num_rows)
        
        return pd.DataFrame(data), {'missing_columns': columns_to_remove}
    
    elif violation_type == 'incorrect_types':
        # Create dataframe with at least one column having incorrect type
        # Include all required columns but with wrong types for some
        data = {}
        columns_with_wrong_type = []
        
        # Choose which columns will have wrong types (at least 1)
        num_wrong_types = draw(st.integers(min_value=1, max_value=min(3, len(columns_spec))))
        columns_to_break = draw(st.lists(
            st.sampled_from(list(columns_spec.keys())),
            min_size=num_wrong_types,
            max_size=num_wrong_types,
            unique=True
        ))
        
        for col_name, col_spec in columns_spec.items():
            if col_name in columns_to_break:
                # Generate data with wrong type
                wrong_type = _get_wrong_type(col_spec['type'])
                wrong_spec = {'type': wrong_type, 'nullable': col_spec['nullable']}
                data[col_name] = _generate_column_data(draw, wrong_spec, num_rows)
                columns_with_wrong_type.append(col_name)
            else:
                # Generate data with correct type
                data[col_name] = _generate_column_data(draw, col_spec, num_rows)
        
        return pd.DataFrame(data), {'wrong_types': columns_with_wrong_type}
    
    elif violation_type == 'nullable_violations':
        # Create dataframe with nulls in non-nullable columns
        data = {}
        columns_with_nulls = []
        
        # Find non-nullable columns
        non_nullable_cols = [col for col, spec in columns_spec.items() if not spec['nullable']]
        
        if len(non_nullable_cols) == 0:
            # If all columns are nullable, we can't create this violation
            # Fall back to missing columns violation
            return draw(dataframe_with_violations_strategy(schema_definition))
        
        # Choose which non-nullable columns will have nulls (at least 1)
        num_null_violations = draw(st.integers(min_value=1, max_value=len(non_nullable_cols)))
        columns_to_null = draw(st.lists(
            st.sampled_from(non_nullable_cols),
            min_size=num_null_violations,
            max_size=num_null_violations,
            unique=True
        ))
        
        for col_name, col_spec in columns_spec.items():
            if col_name in columns_to_null:
                # Generate data with nulls
                data[col_name] = _generate_column_data_with_nulls(draw, col_spec, num_rows)
                columns_with_nulls.append(col_name)
            else:
                # Generate data without nulls (or with nulls if nullable)
                data[col_name] = _generate_column_data(draw, col_spec, num_rows)
        
        return pd.DataFrame(data), {'nullable_violations': columns_with_nulls}
    
    else:  # multiple_violations
        # Create dataframe with multiple types of violations
        # Combine missing columns + incorrect types
        available_columns = list(columns_spec.keys())
        
        # Remove some required columns
        if len(required_columns) > 1:
            num_to_remove = draw(st.integers(min_value=1, max_value=len(required_columns) - 1))
            columns_to_remove = draw(st.lists(
                st.sampled_from(required_columns),
                min_size=num_to_remove,
                max_size=num_to_remove,
                unique=True
            ))
        else:
            columns_to_remove = []
        
        columns_to_include = [col for col in available_columns if col not in columns_to_remove]
        assume(len(columns_to_include) > 0)
        
        # Add wrong types for some included columns
        if len(columns_to_include) > 1:
            num_wrong_types = draw(st.integers(min_value=1, max_value=min(2, len(columns_to_include))))
            columns_with_wrong_type = draw(st.lists(
                st.sampled_from(columns_to_include),
                min_size=num_wrong_types,
                max_size=num_wrong_types,
                unique=True
            ))
        else:
            columns_with_wrong_type = []
        
        data = {}
        for col_name in columns_to_include:
            col_spec = columns_spec[col_name]
            if col_name in columns_with_wrong_type:
                wrong_type = _get_wrong_type(col_spec['type'])
                wrong_spec = {'type': wrong_type, 'nullable': col_spec['nullable']}
                data[col_name] = _generate_column_data(draw, wrong_spec, num_rows)
            else:
                data[col_name] = _generate_column_data(draw, col_spec, num_rows)
        
        violations = {
            'missing_columns': columns_to_remove,
            'wrong_types': columns_with_wrong_type
        }
        return pd.DataFrame(data), violations


def _generate_column_data(draw, col_spec, num_rows):
    """Generate column data matching the specification."""
    col_type = col_spec['type']
    nullable = col_spec.get('nullable', True)
    
    if col_type == 'int64':
        values = draw(st.lists(
            st.integers(min_value=-1000000, max_value=1000000),
            min_size=num_rows,
            max_size=num_rows
        ))
        return pd.Series(values, dtype='int64')
    
    elif col_type == 'float64':
        values = draw(st.lists(
            st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
            min_size=num_rows,
            max_size=num_rows
        ))
        return pd.Series(values, dtype='float64')
    
    elif col_type == 'object':
        values = draw(st.lists(
            st.text(
                alphabet=st.characters(whitelist_categories=('Lu', 'Ll'), min_codepoint=ord('A'), max_codepoint=ord('z')),
                min_size=1,
                max_size=20
            ),
            min_size=num_rows,
            max_size=num_rows
        ))
        return pd.Series(values, dtype='object')
    
    elif col_type == 'datetime64':
        # Generate datetime values
        values = []
        for _ in range(num_rows):
            year = draw(st.integers(min_value=2020, max_value=2030))
            month = draw(st.integers(min_value=1, max_value=12))
            day = draw(st.integers(min_value=1, max_value=28))
            values.append(pd.Timestamp(year=year, month=month, day=day))
        return pd.Series(values, dtype='datetime64[ns]')
    
    elif col_type == 'bool':
        values = draw(st.lists(
            st.booleans(),
            min_size=num_rows,
            max_size=num_rows
        ))
        return pd.Series(values, dtype='bool')
    
    else:
        # Default to object type
        values = draw(st.lists(
            st.text(min_size=1, max_size=10),
            min_size=num_rows,
            max_size=num_rows
        ))
        return pd.Series(values, dtype='object')


def _generate_column_data_with_nulls(draw, col_spec, num_rows):
    """Generate column data with at least one null value."""
    # Generate base data
    data = _generate_column_data(draw, col_spec, num_rows)
    
    # Replace at least one value with null
    num_nulls = draw(st.integers(min_value=1, max_value=max(1, num_rows // 2)))
    null_indices = draw(st.lists(
        st.integers(min_value=0, max_value=num_rows - 1),
        min_size=num_nulls,
        max_size=num_nulls,
        unique=True
    ))
    
    for idx in null_indices:
        data.iloc[idx] = None
    
    return data


def _get_wrong_type(correct_type):
    """Get a different type than the correct one."""
    type_options = ['int64', 'float64', 'object', 'datetime64', 'bool']
    wrong_types = [t for t in type_options if t != correct_type]
    return wrong_types[0] if wrong_types else 'object'


@st.composite
def schema_and_violations_strategy(draw):
    """Generate a schema and a dataframe that violates it."""
    schema_def = draw(schema_definition_strategy())
    df_with_violations, violation_info = draw(dataframe_with_violations_strategy(schema_def))
    return schema_def, df_with_violations, violation_info


# Property 4: Schema validation detects violations
# **Validates: Requirements 3.1**
@given(
    test_data=schema_and_violations_strategy()
)
@settings(max_examples=100, deadline=None)
def test_schema_validation_detects_violations(test_data):
    """
    Property 4: Schema validation detects violations
    
    For any data with missing required columns or incorrect data types, 
    the schema validator should identify and report the specific violations.
    
    This property verifies that:
    1. Missing required columns are detected and reported
    2. Incorrect data types are detected and reported
    3. Nullable constraint violations are detected and reported
    4. The validator returns is_valid=False when violations exist
    5. The error messages contain specific information about violations
    
    **Validates: Requirements 3.1**
    """
    schema_def, df_with_violations, violation_info = test_data
    
    # Create validator with the schema
    validator = SchemaValidator(schema_def)
    
    # Validate the dataframe
    is_valid, errors = validator.validate(df_with_violations)
    
    # Property assertion: Validator should detect violations
    assert not is_valid, (
        f"Schema validator failed to detect violations!\n"
        f"Schema: {schema_def['name']}\n"
        f"Violations: {violation_info}\n"
        f"DataFrame columns: {list(df_with_violations.columns)}\n"
        f"Expected is_valid=False, got is_valid=True"
    )
    
    # Property assertion: Errors list should not be empty
    assert len(errors) > 0, (
        f"Schema validator returned is_valid=False but provided no error messages!\n"
        f"Schema: {schema_def['name']}\n"
        f"Violations: {violation_info}\n"
        f"Expected at least one error message"
    )
    
    # Verify specific violations are reported based on violation type
    if 'missing_columns' in violation_info:
        # Missing columns violation
        for missing_col in violation_info['missing_columns']:
            # Check that the missing column is mentioned in errors
            assert any(missing_col in error for error in errors), (
                f"Missing required column '{missing_col}' not reported in errors!\n"
                f"Errors: {errors}"
            )
            # Check that "missing" or "required" is mentioned
            assert any(
                ('missing' in error.lower() or 'required' in error.lower()) 
                and missing_col in error 
                for error in errors
            ), (
                f"Error message for missing column '{missing_col}' doesn't mention 'missing' or 'required'!\n"
                f"Errors: {errors}"
            )
    
    if 'wrong_types' in violation_info:
        # Type errors
        for wrong_col in violation_info['wrong_types']:
            assert any(wrong_col in error for error in errors), (
                f"Column '{wrong_col}' with incorrect type not reported in errors!\n"
                f"Errors: {errors}"
            )
            # Check that "type" or "incorrect" is mentioned
            assert any(
                ('type' in error.lower() or 'incorrect' in error.lower()) 
                and wrong_col in error 
                for error in errors
            ), (
                f"Error message for incorrect type in column '{wrong_col}' doesn't mention 'type' or 'incorrect'!\n"
                f"Errors: {errors}"
            )
    
    if 'nullable_violations' in violation_info:
        # Nullable violations
        for null_col in violation_info['nullable_violations']:
            assert any(null_col in error for error in errors), (
                f"Column '{null_col}' with null violation not reported in errors!\n"
                f"Errors: {errors}"
            )
            # Check that "null" is mentioned
            assert any(
                'null' in error.lower() and null_col in error 
                for error in errors
            ), (
                f"Error message for null violation in column '{null_col}' doesn't mention 'null'!\n"
                f"Errors: {errors}"
            )
    
    # Additional property: Error messages should be descriptive
    for error in errors:
        assert len(error) > 10, (
            f"Error message too short to be descriptive: '{error}'"
        )
        assert isinstance(error, str), (
            f"Error message should be a string, got {type(error)}"
        )


# Additional test: Valid data should pass validation
@given(
    schema_def=schema_definition_strategy()
)
@settings(max_examples=100, deadline=None)
def test_schema_validation_accepts_valid_data(schema_def):
    """
    Property: Valid data should pass schema validation
    
    For any data that conforms to the schema (has all required columns,
    correct data types, and respects nullable constraints), the schema
    validator should return is_valid=True with no errors.
    
    This is the complementary property to Property 4, ensuring the
    validator doesn't produce false positives.
    """
    # Create validator with the schema
    validator = SchemaValidator(schema_def)
    
    # Generate a valid dataframe
    columns_spec = schema_def['columns']
    num_rows = 5  # Small number for efficiency
    
    data = {}
    for col_name, col_spec in columns_spec.items():
        # Generate data respecting nullable constraints
        if col_spec['nullable']:
            # Can include nulls
            data[col_name] = _generate_column_data_with_optional_nulls(col_spec, num_rows)
        else:
            # Must not include nulls
            data[col_name] = _generate_column_data_no_nulls(col_spec, num_rows)
    
    df_valid = pd.DataFrame(data)
    
    # Validate the dataframe
    is_valid, errors = validator.validate(df_valid)
    
    # Property assertion: Valid data should pass validation
    assert is_valid, (
        f"Schema validator rejected valid data!\n"
        f"Schema: {schema_def['name']}\n"
        f"DataFrame shape: {df_valid.shape}\n"
        f"DataFrame columns: {list(df_valid.columns)}\n"
        f"DataFrame dtypes: {df_valid.dtypes.to_dict()}\n"
        f"Errors: {errors}"
    )
    
    # Property assertion: No errors should be reported
    assert len(errors) == 0, (
        f"Schema validator reported errors for valid data!\n"
        f"Schema: {schema_def['name']}\n"
        f"Errors: {errors}"
    )


def _generate_column_data_with_optional_nulls(col_spec, num_rows):
    """Generate column data that may or may not include nulls."""
    col_type = col_spec['type']
    nullable = col_spec.get('nullable', True)
    
    if col_type == 'int64':
        # Use nullable integer type to allow None values
        if nullable:
            values = [np.random.randint(-1000, 1000) if np.random.random() > 0.2 else None 
                      for _ in range(num_rows)]
            return pd.Series(values, dtype='Int64')  # Nullable integer
        else:
            values = [np.random.randint(-1000, 1000) for _ in range(num_rows)]
            return pd.Series(values, dtype='int64')
    
    elif col_type == 'float64':
        if nullable:
            values = [np.random.uniform(-1000, 1000) if np.random.random() > 0.2 else None 
                      for _ in range(num_rows)]
        else:
            values = [np.random.uniform(-1000, 1000) for _ in range(num_rows)]
        return pd.Series(values, dtype='float64')
    
    elif col_type == 'object':
        if nullable:
            values = [f"value_{i}" if np.random.random() > 0.2 else None 
                      for i in range(num_rows)]
        else:
            values = [f"value_{i}" for i in range(num_rows)]
        return pd.Series(values, dtype='object')
    
    elif col_type == 'datetime64':
        if nullable:
            values = [pd.Timestamp('2024-01-01') if np.random.random() > 0.2 else pd.NaT 
                      for _ in range(num_rows)]
        else:
            values = [pd.Timestamp('2024-01-01') + pd.Timedelta(days=i) for i in range(num_rows)]
        return pd.Series(values, dtype='datetime64[ns]')
    
    elif col_type == 'bool':
        if nullable:
            # For nullable booleans, we need to use a special dtype or avoid nulls
            # Since pandas bool doesn't support None well, just don't add nulls for now
            values = [bool(np.random.randint(0, 2)) for _ in range(num_rows)]
            return pd.Series(values, dtype='bool')
        else:
            values = [bool(np.random.randint(0, 2)) for _ in range(num_rows)]
            return pd.Series(values, dtype='bool')
    
    else:
        values = [f"value_{i}" for i in range(num_rows)]
        return pd.Series(values, dtype='object')


def _generate_column_data_no_nulls(col_spec, num_rows):
    """Generate column data without any null values."""
    col_type = col_spec['type']
    
    if col_type == 'int64':
        values = [np.random.randint(-1000, 1000) for _ in range(num_rows)]
        return pd.Series(values, dtype='int64')
    
    elif col_type == 'float64':
        values = [np.random.uniform(-1000, 1000) for _ in range(num_rows)]
        return pd.Series(values, dtype='float64')
    
    elif col_type == 'object':
        values = [f"value_{i}" for i in range(num_rows)]
        return pd.Series(values, dtype='object')
    
    elif col_type == 'datetime64':
        values = [pd.Timestamp('2024-01-01') + pd.Timedelta(days=i) for i in range(num_rows)]
        return pd.Series(values, dtype='datetime64[ns]')
    
    elif col_type == 'bool':
        values = [bool(i % 2) for i in range(num_rows)]
        return pd.Series(values, dtype='bool')
    
    else:
        values = [f"value_{i}" for i in range(num_rows)]
        return pd.Series(values, dtype='object')


# Property 32: Configuration JSON round-trip
# **Validates: Requirements 11.1**
@given(
    schema_def=schema_definition_strategy()
)
@settings(max_examples=100, deadline=None)
def test_configuration_json_round_trip(schema_def):
    """
    Property 32: Configuration JSON round-trip
    
    For any configuration object, serializing it to JSON and deserializing 
    should produce an equivalent configuration object.
    
    This property verifies that:
    1. Configuration can be serialized to JSON format
    2. JSON can be deserialized back to configuration
    3. The deserialized configuration is equivalent to the original
    4. All nested structures are preserved
    5. Data types are preserved correctly
    
    **Validates: Requirements 11.1**
    """
    import json
    import tempfile
    from pathlib import Path
    
    # Serialize configuration to JSON
    with tempfile.TemporaryDirectory() as temp_dir:
        config_path = Path(temp_dir) / "test_schema.json"
        
        # Write configuration to JSON file
        with open(config_path, 'w') as f:
            json.dump(schema_def, f, indent=2)
        
        # Read configuration back from JSON file
        with open(config_path, 'r') as f:
            deserialized_config = json.load(f)
        
        # Property assertion: Deserialized config should equal original
        assert deserialized_config == schema_def, (
            f"Configuration JSON round-trip failed!\n"
            f"Original config: {schema_def}\n"
            f"Deserialized config: {deserialized_config}\n"
            f"Differences found after serialization/deserialization"
        )
        
        # Verify specific fields are preserved
        assert deserialized_config['name'] == schema_def['name'], (
            f"Schema name not preserved: expected '{schema_def['name']}', "
            f"got '{deserialized_config['name']}'"
        )
        
        assert deserialized_config['required_columns'] == schema_def['required_columns'], (
            f"Required columns not preserved: expected {schema_def['required_columns']}, "
            f"got {deserialized_config['required_columns']}"
        )
        
        assert deserialized_config['columns'] == schema_def['columns'], (
            f"Column specifications not preserved"
        )
        
        # Verify nested structures (column specifications)
        for col_name, col_spec in schema_def['columns'].items():
            assert col_name in deserialized_config['columns'], (
                f"Column '{col_name}' missing after deserialization"
            )
            
            deserialized_col_spec = deserialized_config['columns'][col_name]
            
            assert deserialized_col_spec['type'] == col_spec['type'], (
                f"Column '{col_name}' type not preserved: "
                f"expected '{col_spec['type']}', got '{deserialized_col_spec['type']}'"
            )
            
            assert deserialized_col_spec['nullable'] == col_spec['nullable'], (
                f"Column '{col_name}' nullable constraint not preserved: "
                f"expected {col_spec['nullable']}, got {deserialized_col_spec['nullable']}"
            )
        
        # Test that SchemaValidator can be created from the deserialized config
        try:
            validator_original = SchemaValidator(schema_def)
            validator_deserialized = SchemaValidator(deserialized_config)
            
            # Both validators should have identical schema info
            info_original = validator_original.get_schema_info()
            info_deserialized = validator_deserialized.get_schema_info()
            
            assert info_original == info_deserialized, (
                f"SchemaValidator instances created from original and deserialized "
                f"configs produce different schema info"
            )
        except Exception as e:
            raise AssertionError(
                f"Failed to create SchemaValidator from deserialized config: {e}"
            )
        
        # Test that SchemaValidator can be created from JSON file directly
        try:
            validator_from_file = SchemaValidator.from_json_file(str(config_path))
            info_from_file = validator_from_file.get_schema_info()
            
            assert info_from_file == validator_original.get_schema_info(), (
                f"SchemaValidator created from JSON file produces different schema info"
            )
        except Exception as e:
            raise AssertionError(
                f"Failed to create SchemaValidator from JSON file: {e}"
            )
        
        # Additional property: Multiple round-trips should be idempotent
        # Serialize and deserialize again
        config_path_2 = Path(temp_dir) / "test_schema_2.json"
        with open(config_path_2, 'w') as f:
            json.dump(deserialized_config, f, indent=2)
        
        with open(config_path_2, 'r') as f:
            deserialized_config_2 = json.load(f)
        
        assert deserialized_config_2 == schema_def, (
            f"Multiple JSON round-trips are not idempotent!\n"
            f"Original: {schema_def}\n"
            f"After 2 round-trips: {deserialized_config_2}"
        )


# ============================================================================
# Data Cleanser Property Tests
# ============================================================================

from src.etl.data_cleanser import DataCleanser


@st.composite
def dataframe_with_nulls_strategy(draw):
    """Generate a dataframe with nulls and a corresponding null handling strategy.
    
    Creates:
    - A dataframe with 3-10 columns
    - Some columns have null values
    - A strategy dict specifying how to handle nulls in each column
    """
    # Generate 3-10 columns
    num_columns = draw(st.integers(min_value=3, max_value=10))
    num_rows = draw(st.integers(min_value=5, max_value=20))
    
    column_names = [f"col_{i}" for i in range(num_columns)]
    
    # Generate data with some nulls
    data = {}
    null_strategy = {}
    
    for col_name in column_names:
        # Choose column type
        col_type = draw(st.sampled_from(['int', 'float', 'string']))
        
        # Generate base values
        if col_type == 'int':
            values = [draw(st.integers(min_value=-1000, max_value=1000)) for _ in range(num_rows)]
        elif col_type == 'float':
            values = [draw(st.floats(min_value=-1000.0, max_value=1000.0, allow_nan=False, allow_infinity=False)) 
                      for _ in range(num_rows)]
        else:  # string
            values = [draw(st.text(min_size=1, max_size=20)) for _ in range(num_rows)]
        
        # Decide if this column should have nulls
        has_nulls = draw(st.booleans())
        
        if has_nulls:
            # Add some null values
            num_nulls = draw(st.integers(min_value=1, max_value=max(1, num_rows // 2)))
            null_indices = draw(st.lists(
                st.integers(min_value=0, max_value=num_rows - 1),
                min_size=num_nulls,
                max_size=num_nulls,
                unique=True
            ))
            for idx in null_indices:
                values[idx] = None
            
            # Choose a strategy for this column
            strategy_type = draw(st.sampled_from(['drop', 'fill', 'keep']))
            
            if strategy_type == 'fill':
                # Choose appropriate fill value based on type
                if col_type == 'int':
                    fill_value = draw(st.integers(min_value=-100, max_value=100))
                elif col_type == 'float':
                    fill_value = draw(st.floats(min_value=-100.0, max_value=100.0, allow_nan=False, allow_infinity=False))
                else:
                    fill_value = draw(st.text(min_size=1, max_size=10))
                
                null_strategy[col_name] = {'strategy': strategy_type, 'fill_value': fill_value}
            else:
                null_strategy[col_name] = {'strategy': strategy_type}
        else:
            # No nulls, but we can still specify a strategy (should have no effect)
            strategy_type = draw(st.sampled_from(['drop', 'fill', 'keep']))
            if strategy_type == 'fill':
                if col_type == 'int':
                    fill_value = 0
                elif col_type == 'float':
                    fill_value = 0.0
                else:
                    fill_value = "default"
                null_strategy[col_name] = {'strategy': strategy_type, 'fill_value': fill_value}
            else:
                null_strategy[col_name] = {'strategy': strategy_type}
        
        data[col_name] = values
    
    df = pd.DataFrame(data)
    return df, null_strategy


# Property 5: Null handling consistency
# **Validates: Requirements 3.2**
@given(
    test_data=dataframe_with_nulls_strategy()
)
@settings(max_examples=100, deadline=None)
def test_null_handling_consistency(test_data):
    """
    Property 5: Null handling consistency
    
    For any field with a defined null handling strategy, all null values in 
    that field should be handled according to the configured rule (drop, fill, or keep).
    
    This property verifies that:
    1. 'drop' strategy removes all rows with nulls in that column
    2. 'fill' strategy replaces all nulls with the specified fill_value
    3. 'keep' strategy leaves nulls unchanged
    4. The strategy is applied consistently to all null values
    5. Non-null values are preserved unchanged
    
    **Validates: Requirements 3.2**
    """
    df_original, null_strategy = test_data
    
    # Create cleanser
    cleanser = DataCleanser()
    
    # Apply null handling
    df_cleaned = cleanser.handle_nulls(df_original, null_strategy)
    
    # Verify each column's null handling
    for col_name, strategy_config in null_strategy.items():
        if col_name not in df_original.columns:
            continue
        
        strategy = strategy_config['strategy']
        original_col = df_original[col_name]
        had_nulls = original_col.isna().any()
        
        if strategy == 'drop':
            # Property: No rows should remain where this column had nulls
            if had_nulls:
                # The cleaned dataframe should have fewer rows (or same if no nulls)
                assert len(df_cleaned) <= len(df_original), (
                    f"'drop' strategy for column '{col_name}' should not increase row count"
                )
                
                # No nulls should remain in this column
                if col_name in df_cleaned.columns:
                    assert not df_cleaned[col_name].isna().any(), (
                        f"'drop' strategy for column '{col_name}' failed: nulls still present\n"
                        f"Original nulls: {original_col.isna().sum()}\n"
                        f"Cleaned nulls: {df_cleaned[col_name].isna().sum()}"
                    )
        
        elif strategy == 'fill':
            # Property: All nulls should be replaced with fill_value
            fill_value = strategy_config['fill_value']
            
            if col_name in df_cleaned.columns:
                cleaned_col = df_cleaned[col_name]
                
                # No nulls should remain in this column
                assert not cleaned_col.isna().any(), (
                    f"'fill' strategy for column '{col_name}' failed: nulls still present\n"
                    f"Original nulls: {original_col.isna().sum()}\n"
                    f"Cleaned nulls: {cleaned_col.isna().sum()}\n"
                    f"Fill value: {fill_value}"
                )
                
                # Verify that positions that were null now have the fill_value
                if had_nulls:
                    # Get indices that were null in original
                    null_mask = original_col.isna()
                    
                    # In cleaned data, those positions should have fill_value
                    # Need to align indices since 'drop' in other columns may have removed rows
                    common_indices = df_original.index.intersection(df_cleaned.index)
                    
                    for idx in common_indices:
                        if null_mask.loc[idx]:
                            # This position was null, should now be fill_value
                            actual_value = cleaned_col.loc[idx]
                            assert actual_value == fill_value or (pd.isna(actual_value) and pd.isna(fill_value)), (
                                f"'fill' strategy for column '{col_name}' at index {idx}: "
                                f"expected {fill_value}, got {actual_value}"
                            )
        
        elif strategy == 'keep':
            # Property: Null pattern should be unchanged
            if col_name in df_cleaned.columns:
                # The null pattern should be the same for rows that remain
                common_indices = df_original.index.intersection(df_cleaned.index)
                
                original_nulls = original_col.loc[common_indices].isna()
                cleaned_nulls = df_cleaned[col_name].loc[common_indices].isna()
                
                assert original_nulls.equals(cleaned_nulls), (
                    f"'keep' strategy for column '{col_name}' failed: null pattern changed\n"
                    f"Original null count: {original_nulls.sum()}\n"
                    f"Cleaned null count: {cleaned_nulls.sum()}"
                )
    
    # Additional property: Non-null values should be preserved
    # For columns with 'fill' or 'keep' strategy, non-null values should remain unchanged
    for col_name, strategy_config in null_strategy.items():
        if col_name not in df_original.columns or col_name not in df_cleaned.columns:
            continue
        
        strategy = strategy_config['strategy']
        
        if strategy in ['fill', 'keep']:
            # Check that non-null values are preserved
            common_indices = df_original.index.intersection(df_cleaned.index)
            
            original_col = df_original[col_name].loc[common_indices]
            cleaned_col = df_cleaned[col_name].loc[common_indices]
            
            # For non-null values in original, they should be unchanged in cleaned
            non_null_mask = ~original_col.isna()
            
            if non_null_mask.any():
                original_non_null = original_col[non_null_mask]
                cleaned_non_null = cleaned_col[non_null_mask]
                
                # Use pandas testing for comparison (handles floating point)
                pd.testing.assert_series_equal(
                    original_non_null,
                    cleaned_non_null,
                    check_names=False,
                    obj=f"Non-null values in column '{col_name}' should be preserved"
                )


@st.composite
def dataframe_with_duplicates_strategy(draw):
    """Generate a dataframe with duplicate rows and key columns for deduplication.
    
    Creates:
    - A dataframe with 3-8 columns
    - Some duplicate rows based on a subset of key columns
    - A list of key columns to use for duplicate detection
    """
    # Generate 3-8 columns
    num_columns = draw(st.integers(min_value=3, max_value=8))
    column_names = [f"col_{i}" for i in range(num_columns)]
    
    # Choose 1-3 columns as key columns for duplicate detection
    num_key_cols = draw(st.integers(min_value=1, max_value=min(3, num_columns)))
    key_columns = draw(st.lists(
        st.sampled_from(column_names),
        min_size=num_key_cols,
        max_size=num_key_cols,
        unique=True
    ))
    
    # Generate base unique rows
    num_unique_rows = draw(st.integers(min_value=2, max_value=10))
    
    data = {col: [] for col in column_names}
    
    # Generate unique rows
    for _ in range(num_unique_rows):
        for col_name in column_names:
            if col_name in key_columns:
                # Key columns: use limited value space to allow duplicates
                value = draw(st.integers(min_value=1, max_value=5))
            else:
                # Non-key columns: can have any value
                value = draw(st.integers(min_value=1, max_value=100))
            data[col_name].append(value)
    
    # Add some duplicate rows (duplicate key columns, different non-key columns)
    num_duplicates = draw(st.integers(min_value=1, max_value=5))
    
    for _ in range(num_duplicates):
        # Pick a random existing row to duplicate (based on key columns)
        source_idx = draw(st.integers(min_value=0, max_value=num_unique_rows - 1))
        
        for col_name in column_names:
            if col_name in key_columns:
                # Copy key column value (creates duplicate)
                value = data[col_name][source_idx]
            else:
                # Non-key columns can be different
                value = draw(st.integers(min_value=1, max_value=100))
            data[col_name].append(value)
    
    df = pd.DataFrame(data)
    
    # Shuffle rows to mix duplicates
    df = df.sample(frac=1.0).reset_index(drop=True)
    
    return df, key_columns


# Property 6: Duplicate removal
# **Validates: Requirements 3.3**
@given(
    test_data=dataframe_with_duplicates_strategy()
)
@settings(max_examples=100, deadline=None)
def test_duplicate_removal(test_data):
    """
    Property 6: Duplicate removal
    
    For any dataset with duplicate records based on key columns, the deduplication 
    process should remove duplicates leaving only unique records.
    
    This property verifies that:
    1. All duplicate rows (based on key columns) are removed
    2. Only the first occurrence of each duplicate is kept
    3. The resulting dataframe has no duplicates based on key columns
    4. Non-key columns are preserved for kept rows
    5. The row count decreases by the number of duplicates removed
    
    **Validates: Requirements 3.3**
    """
    df_original, key_columns = test_data
    
    # Create cleanser
    cleanser = DataCleanser()
    
    # Count duplicates before
    duplicates_before = df_original.duplicated(subset=key_columns, keep='first').sum()
    original_row_count = len(df_original)
    
    # Remove duplicates
    df_deduplicated = cleanser.remove_duplicates(df_original, key_columns)
    
    deduplicated_row_count = len(df_deduplicated)
    
    # Property 1: No duplicates should remain based on key columns
    duplicates_after = df_deduplicated.duplicated(subset=key_columns, keep=False).sum()
    
    assert duplicates_after == 0, (
        f"Duplicate removal failed: {duplicates_after} duplicates remain\n"
        f"Key columns: {key_columns}\n"
        f"Original rows: {original_row_count}\n"
        f"Deduplicated rows: {deduplicated_row_count}\n"
        f"Duplicates before: {duplicates_before}"
    )
    
    # Property 2: Row count should decrease by number of duplicates
    expected_row_count = original_row_count - duplicates_before
    
    assert deduplicated_row_count == expected_row_count, (
        f"Row count mismatch after deduplication\n"
        f"Original rows: {original_row_count}\n"
        f"Duplicates removed: {duplicates_before}\n"
        f"Expected rows: {expected_row_count}\n"
        f"Actual rows: {deduplicated_row_count}"
    )
    
    # Property 3: All rows in deduplicated dataframe should be unique based on key columns
    unique_combinations = df_deduplicated[key_columns].drop_duplicates()
    
    assert len(unique_combinations) == len(df_deduplicated), (
        f"Deduplicated dataframe still contains duplicate key combinations\n"
        f"Unique key combinations: {len(unique_combinations)}\n"
        f"Total rows: {len(df_deduplicated)}"
    )
    
    # Property 4: First occurrence should be kept
    # For each unique key combination in deduplicated data, verify it matches
    # the first occurrence in original data
    for _, row in df_deduplicated.iterrows():
        # Find all rows in original with same key values
        mask = pd.Series([True] * len(df_original))
        for key_col in key_columns:
            mask &= (df_original[key_col] == row[key_col])
        
        matching_rows = df_original[mask]
        
        if len(matching_rows) > 0:
            # The first matching row should be identical to the deduplicated row
            first_match = matching_rows.iloc[0]
            
            # Compare all columns
            for col in df_deduplicated.columns:
                assert row[col] == first_match[col] or (pd.isna(row[col]) and pd.isna(first_match[col])), (
                    f"Deduplicated row doesn't match first occurrence\n"
                    f"Key columns: {key_columns}\n"
                    f"Key values: {[row[k] for k in key_columns]}\n"
                    f"Column '{col}': expected {first_match[col]}, got {row[col]}"
                )
    
    # Property 5: All columns should be preserved
    assert list(df_deduplicated.columns) == list(df_original.columns), (
        f"Column set changed after deduplication\n"
        f"Original columns: {list(df_original.columns)}\n"
        f"Deduplicated columns: {list(df_deduplicated.columns)}"
    )


@st.composite
def dataframe_with_financial_fields_strategy(draw):
    """Generate a dataframe with financial fields that need standardization.
    
    Creates:
    - Amount columns with varying precision
    - Date columns with various formats
    - Currency columns with mixed case and whitespace
    """
    num_rows = draw(st.integers(min_value=3, max_value=15))
    
    data = {}
    
    # Add amount columns with varying precision
    num_amount_cols = draw(st.integers(min_value=1, max_value=3))
    for i in range(num_amount_cols):
        col_name = f"amount_{i}" if i > 0 else "amount"
        
        # Generate amounts with varying decimal places (0-5 decimals)
        amounts = []
        for _ in range(num_rows):
            base_amount = draw(st.floats(min_value=0.0, max_value=10000.0, allow_nan=False, allow_infinity=False))
            # Randomly vary precision
            decimals = draw(st.integers(min_value=0, max_value=5))
            amount = round(base_amount, decimals)
            amounts.append(amount)
        
        data[col_name] = amounts
    
    # Add date columns with various formats
    num_date_cols = draw(st.integers(min_value=1, max_value=2))
    for i in range(num_date_cols):
        col_name = f"transaction_date_{i}" if i > 0 else "transaction_date"
        
        # Generate dates in various formats (strings and timestamps)
        dates = []
        for _ in range(num_rows):
            year = draw(st.integers(min_value=2020, max_value=2024))
            month = draw(st.integers(min_value=1, max_value=12))
            day = draw(st.integers(min_value=1, max_value=28))
            
            # Randomly choose format
            format_choice = draw(st.integers(min_value=0, max_value=2))
            
            if format_choice == 0:
                # ISO format string
                date_str = f"{year}-{month:02d}-{day:02d}"
                dates.append(date_str)
            elif format_choice == 1:
                # US format string
                date_str = f"{month}/{day}/{year}"
                dates.append(date_str)
            else:
                # Timestamp object
                dates.append(pd.Timestamp(year=year, month=month, day=day))
        
        data[col_name] = dates
    
    # Add currency columns with mixed case and whitespace
    num_currency_cols = draw(st.integers(min_value=1, max_value=2))
    for i in range(num_currency_cols):
        col_name = f"currency_{i}" if i > 0 else "currency"
        
        currencies = []
        for _ in range(num_rows):
            # Choose a currency code
            currency_code = draw(st.sampled_from(['USD', 'EUR', 'GBP', 'JPY', 'CAD']))
            
            # Randomly vary case and add whitespace
            case_choice = draw(st.integers(min_value=0, max_value=2))
            
            if case_choice == 0:
                currency_code = currency_code.lower()
            elif case_choice == 1:
                currency_code = currency_code.title()
            
            # Randomly add whitespace
            if draw(st.booleans()):
                currency_code = f"  {currency_code}  "
            
            currencies.append(currency_code)
        
        data[col_name] = currencies
    
    # Add some non-financial columns (should not be modified)
    data['id'] = list(range(num_rows))
    data['description'] = [f"Transaction {i}" for i in range(num_rows)]
    
    df = pd.DataFrame(data)
    return df


# Property 7: Financial field standardization
# **Validates: Requirements 3.4**
@given(
    df_original=dataframe_with_financial_fields_strategy()
)
@settings(max_examples=100, deadline=None)
def test_financial_field_standardization(df_original):
    """
    Property 7: Financial field standardization
    
    For any financial amount field, all values should be standardized to the same 
    precision (e.g., 2 decimal places) and format after transformation.
    
    This property verifies that:
    1. Amount fields are rounded to exactly 2 decimal places
    2. Date fields are converted to datetime64 format
    3. Currency fields are uppercase and stripped of whitespace
    4. Non-financial fields are preserved unchanged
    5. Null values are handled appropriately
    
    **Validates: Requirements 3.4**
    """
    # Create cleanser
    cleanser = DataCleanser()
    
    # Standardize financial fields
    df_standardized = cleanser.standardize_financial_fields(df_original)
    
    # Verify amount columns are standardized to 2 decimal places
    for col_name in df_standardized.columns:
        if 'amount' in col_name.lower():
            amount_col = df_standardized[col_name]
            
            # Property 1: All non-null amounts should have at most 2 decimal places
            for idx, value in amount_col.items():
                if pd.notna(value):
                    # Check that value has at most 2 decimal places
                    # Multiply by 100, round, divide by 100 should give same value
                    expected = round(value, 2)
                    
                    assert abs(value - expected) < 1e-10, (
                        f"Amount in column '{col_name}' at index {idx} not standardized to 2 decimals\n"
                        f"Value: {value}\n"
                        f"Expected: {expected}"
                    )
                    
                    # Additional check: string representation should have at most 2 decimals
                    # (accounting for floating point representation)
                    decimal_places = len(str(value).split('.')[-1]) if '.' in str(value) else 0
                    assert decimal_places <= 2 or abs(value - round(value, 2)) < 1e-10, (
                        f"Amount in column '{col_name}' at index {idx} has more than 2 decimal places\n"
                        f"Value: {value}\n"
                        f"Decimal places: {decimal_places}"
                    )
            
            # Property 2: Column should be numeric type
            assert pd.api.types.is_numeric_dtype(amount_col), (
                f"Amount column '{col_name}' is not numeric type after standardization\n"
                f"Type: {amount_col.dtype}"
            )
    
    # Verify date columns are standardized to datetime64
    for col_name in df_standardized.columns:
        if 'date' in col_name.lower() or 'timestamp' in col_name.lower():
            date_col = df_standardized[col_name]
            
            # Property 3: Column should be datetime64 type
            assert pd.api.types.is_datetime64_any_dtype(date_col), (
                f"Date column '{col_name}' is not datetime64 type after standardization\n"
                f"Type: {date_col.dtype}"
            )
            
            # Property 4: All non-null values should be valid timestamps
            for idx, value in date_col.items():
                if pd.notna(value):
                    assert isinstance(value, pd.Timestamp), (
                        f"Date value in column '{col_name}' at index {idx} is not a Timestamp\n"
                        f"Value: {value}\n"
                        f"Type: {type(value)}"
                    )
    
    # Verify currency columns are standardized to uppercase
    for col_name in df_standardized.columns:
        if 'currency' in col_name.lower():
            currency_col = df_standardized[col_name]
            
            # Property 5: All non-null values should be uppercase and stripped
            for idx, value in currency_col.items():
                if pd.notna(value):
                    # Should be uppercase
                    assert value == value.upper(), (
                        f"Currency in column '{col_name}' at index {idx} is not uppercase\n"
                        f"Value: '{value}'"
                    )
                    
                    # Should have no leading/trailing whitespace
                    assert value == value.strip(), (
                        f"Currency in column '{col_name}' at index {idx} has whitespace\n"
                        f"Value: '{value}'"
                    )
                    
                    # Should be a valid string
                    assert isinstance(value, str), (
                        f"Currency in column '{col_name}' at index {idx} is not a string\n"
                        f"Value: {value}\n"
                        f"Type: {type(value)}"
                    )
    
    # Property 6: Non-financial columns should be unchanged
    non_financial_cols = [col for col in df_standardized.columns 
                          if 'amount' not in col.lower() 
                          and 'date' not in col.lower() 
                          and 'timestamp' not in col.lower()
                          and 'currency' not in col.lower()]
    
    for col_name in non_financial_cols:
        if col_name in df_original.columns:
            # Values should be identical
            pd.testing.assert_series_equal(
                df_original[col_name],
                df_standardized[col_name],
                check_names=False,
                obj=f"Non-financial column '{col_name}' should be unchanged"
            )
    
    # Property 7: All columns should be preserved
    assert list(df_standardized.columns) == list(df_original.columns), (
        f"Column set changed after standardization\n"
        f"Original columns: {list(df_original.columns)}\n"
        f"Standardized columns: {list(df_standardized.columns)}"
    )
    
    # Property 8: Row count should be unchanged
    assert len(df_standardized) == len(df_original), (
        f"Row count changed after standardization\n"
        f"Original rows: {len(df_original)}\n"
        f"Standardized rows: {len(df_standardized)}"
    )


# ============================================================================
# Incremental Loader Property Tests
# ============================================================================

from src.etl.incremental_loader import IncrementalLoader
from src.etl.state_store import StateStore
import tempfile
from pathlib import Path


@st.composite
def transaction_dataframe_strategy(draw):
    """Generate a realistic transaction dataframe with timestamps.
    
    Creates:
    - Transaction records with timestamps
    - Varying number of records (5-50)
    - Timestamps spread across a time range
    - Additional transaction fields (amount, customer_id, etc.)
    """
    num_rows = draw(st.integers(min_value=5, max_value=50))
    
    # Generate base timestamp
    base_year = draw(st.integers(min_value=2020, max_value=2024))
    base_month = draw(st.integers(min_value=1, max_value=12))
    base_day = draw(st.integers(min_value=1, max_value=28))
    base_timestamp = pd.Timestamp(year=base_year, month=base_month, day=base_day)
    
    # Generate timestamps spread across days
    timestamps = []
    for i in range(num_rows):
        # Add random hours offset to create temporal spread
        hours_offset = draw(st.integers(min_value=0, max_value=24 * 30))  # Up to 30 days
        timestamp = base_timestamp + pd.Timedelta(hours=hours_offset)
        timestamps.append(timestamp)
    
    # Sort timestamps to simulate realistic data
    timestamps.sort()
    
    # Generate transaction data
    data = {
        'transaction_id': [f"TXN_{i:06d}" for i in range(num_rows)],
        'timestamp': timestamps,
        'amount': [draw(st.floats(min_value=1.0, max_value=10000.0, allow_nan=False, allow_infinity=False)) 
                   for _ in range(num_rows)],
        'customer_id': [f"CUST_{draw(st.integers(min_value=1, max_value=100)):04d}" 
                        for _ in range(num_rows)],
        'account_id': [f"ACC_{draw(st.integers(min_value=1, max_value=50)):04d}" 
                       for _ in range(num_rows)]
    }
    
    df = pd.DataFrame(data)
    return df


# Property 9: Idempotent incremental loading
# **Validates: Requirements 3.6, 3.7**
@given(
    df_original=transaction_dataframe_strategy()
)
@settings(max_examples=100, deadline=None)
def test_idempotent_incremental_loading(df_original):
    """
    Property 9: Idempotent incremental loading
    
    For any dataset, processing it multiple times with the same execution 
    parameters should produce identical results in the target zone.
    
    This property verifies that:
    1. First load processes all records (full load)
    2. Second load with same data processes no new records (idempotent)
    3. Third load with same data still processes no new records
    4. State is correctly maintained across loads
    5. Adding new records after initial load only processes the new records
    6. Multiple loads of the same data produce identical filtered results
    
    **Validates: Requirements 3.6, 3.7**
    """
    # Create temporary state store for this test
    with tempfile.TemporaryDirectory() as temp_dir:
        state_file = Path(temp_dir) / "state.json"
        state_store = StateStore(str(state_file))
        loader = IncrementalLoader(state_store)
        
        source = "transactions"
        timestamp_column = "timestamp"
        
        # ===== FIRST LOAD: Full load (no previous state) =====
        execution_id_1 = "exec_001"
        
        # Filter new records (should return all records on first load)
        new_records_1 = loader.filter_new_records(
            df_original, 
            source, 
            timestamp_column
        )
        
        # Property 1: First load should process all records
        assert len(new_records_1) == len(df_original), (
            f"First load should process all records\n"
            f"Original records: {len(df_original)}\n"
            f"Filtered records: {len(new_records_1)}"
        )
        
        # Verify all records are present
        pd.testing.assert_frame_equal(
            new_records_1.reset_index(drop=True),
            df_original.reset_index(drop=True),
            obj="First load should return all original records"
        )
        
        # Mark records as processed
        if not new_records_1.empty:
            max_timestamp_1 = loader.get_max_timestamp(new_records_1, timestamp_column)
            loader.mark_processed(source, max_timestamp_1, execution_id_1, len(new_records_1))
        
        # ===== SECOND LOAD: Same data (should be idempotent) =====
        execution_id_2 = "exec_002"
        
        # Filter new records with same data
        new_records_2 = loader.filter_new_records(
            df_original, 
            source, 
            timestamp_column
        )
        
        # Property 2: Second load with same data should process no records (idempotent)
        assert len(new_records_2) == 0, (
            f"Second load with same data should process no records (idempotent)\n"
            f"Original records: {len(df_original)}\n"
            f"Filtered records on second load: {len(new_records_2)}\n"
            f"Last processed timestamp: {loader.get_last_processed_timestamp(source)}\n"
            f"Max timestamp in data: {df_original[timestamp_column].max()}"
        )
        
        # ===== THIRD LOAD: Same data again (verify continued idempotency) =====
        execution_id_3 = "exec_003"
        
        new_records_3 = loader.filter_new_records(
            df_original, 
            source, 
            timestamp_column
        )
        
        # Property 3: Third load should also process no records
        assert len(new_records_3) == 0, (
            f"Third load with same data should still process no records\n"
            f"Filtered records on third load: {len(new_records_3)}"
        )
        
        # Property 4: State should be maintained correctly
        last_timestamp = loader.get_last_processed_timestamp(source)
        expected_last_timestamp = df_original[timestamp_column].max()
        
        assert last_timestamp == expected_last_timestamp, (
            f"Last processed timestamp not maintained correctly\n"
            f"Expected: {expected_last_timestamp}\n"
            f"Actual: {last_timestamp}"
        )
        
        # Verify execution ID is from first load
        last_execution_id = state_store.get_execution_id(source)
        assert last_execution_id == execution_id_1, (
            f"Last execution ID should be from first load\n"
            f"Expected: {execution_id_1}\n"
            f"Actual: {last_execution_id}"
        )
        
        # ===== FOURTH LOAD: Add new records =====
        # Create new records with timestamps after the last processed timestamp
        num_new_records = 5
        last_timestamp_dt = df_original[timestamp_column].max()
        
        new_timestamps = []
        for i in range(num_new_records):
            # Add records with timestamps after the last one
            new_timestamp = last_timestamp_dt + pd.Timedelta(hours=i + 1)
            new_timestamps.append(new_timestamp)
        
        new_data = {
            'transaction_id': [f"TXN_NEW_{i:06d}" for i in range(num_new_records)],
            'timestamp': new_timestamps,
            'amount': [100.0 * (i + 1) for i in range(num_new_records)],
            'customer_id': [f"CUST_NEW_{i:04d}" for i in range(num_new_records)],
            'account_id': [f"ACC_NEW_{i:04d}" for i in range(num_new_records)]
        }
        
        df_with_new_records = pd.concat([df_original, pd.DataFrame(new_data)], ignore_index=True)
        
        execution_id_4 = "exec_004"
        
        # Filter new records
        new_records_4 = loader.filter_new_records(
            df_with_new_records,
            source,
            timestamp_column
        )
        
        # Property 5: Should only process the newly added records
        assert len(new_records_4) == num_new_records, (
            f"Fourth load should only process new records\n"
            f"Expected new records: {num_new_records}\n"
            f"Actual filtered records: {len(new_records_4)}\n"
            f"Total records in dataset: {len(df_with_new_records)}"
        )
        
        # Verify the filtered records are the new ones
        for idx, row in new_records_4.iterrows():
            assert row['transaction_id'].startswith('TXN_NEW_'), (
                f"Filtered record should be a new record\n"
                f"Transaction ID: {row['transaction_id']}"
            )
            
            # Verify timestamp is after last processed timestamp
            assert row[timestamp_column] > last_timestamp_dt, (
                f"Filtered record timestamp should be after last processed timestamp\n"
                f"Record timestamp: {row[timestamp_column]}\n"
                f"Last processed: {last_timestamp_dt}"
            )
        
        # Mark new records as processed
        if not new_records_4.empty:
            max_timestamp_4 = loader.get_max_timestamp(new_records_4, timestamp_column)
            loader.mark_processed(source, max_timestamp_4, execution_id_4, len(new_records_4))
        
        # ===== FIFTH LOAD: Same data with new records (verify idempotency again) =====
        execution_id_5 = "exec_005"
        
        new_records_5 = loader.filter_new_records(
            df_with_new_records,
            source,
            timestamp_column
        )
        
        # Property 6: Should process no records (idempotent after new records added)
        assert len(new_records_5) == 0, (
            f"Fifth load with same data should process no records\n"
            f"Filtered records: {len(new_records_5)}"
        )
        
        # ===== PROPERTY 7: Multiple loads produce identical results =====
        # Reset state and run the same load twice
        loader.reset_source(source)
        
        # First run
        new_records_run1 = loader.filter_new_records(df_original, source, timestamp_column)
        max_ts_run1 = loader.get_max_timestamp(new_records_run1, timestamp_column)
        loader.mark_processed(source, max_ts_run1, "run1", len(new_records_run1))
        
        # Reset and run again
        loader.reset_source(source)
        new_records_run2 = loader.filter_new_records(df_original, source, timestamp_column)
        max_ts_run2 = loader.get_max_timestamp(new_records_run2, timestamp_column)
        loader.mark_processed(source, max_ts_run2, "run2", len(new_records_run2))
        
        # Property 7: Both runs should produce identical results
        pd.testing.assert_frame_equal(
            new_records_run1.reset_index(drop=True),
            new_records_run2.reset_index(drop=True),
            obj="Multiple loads of same data should produce identical results"
        )
        
        assert max_ts_run1 == max_ts_run2, (
            f"Maximum timestamps should be identical across runs\n"
            f"Run 1: {max_ts_run1}\n"
            f"Run 2: {max_ts_run2}"
        )


# Additional property test: Idempotency with process_incremental method
@given(
    df_original=transaction_dataframe_strategy()
)
@settings(max_examples=100, deadline=None)
def test_process_incremental_idempotency(df_original):
    """
    Property: process_incremental method maintains idempotency
    
    The convenience method process_incremental should also maintain
    idempotent behavior when called multiple times with the same data.
    
    This verifies that the high-level API maintains the same guarantees
    as the low-level filter_new_records + mark_processed workflow.
    """
    with tempfile.TemporaryDirectory() as temp_dir:
        state_file = Path(temp_dir) / "state.json"
        state_store = StateStore(str(state_file))
        loader = IncrementalLoader(state_store)
        
        source = "transactions"
        timestamp_column = "timestamp"
        
        # First call to process_incremental
        result_1 = loader.process_incremental(
            df_original,
            source,
            timestamp_column,
            "exec_001"
        )
        
        # Property: First call should process all records
        assert len(result_1) == len(df_original), (
            f"First process_incremental should process all records\n"
            f"Expected: {len(df_original)}\n"
            f"Actual: {len(result_1)}"
        )
        
        # Second call with same data
        result_2 = loader.process_incremental(
            df_original,
            source,
            timestamp_column,
            "exec_002"
        )
        
        # Property: Second call should process no records (idempotent)
        assert len(result_2) == 0, (
            f"Second process_incremental with same data should process no records\n"
            f"Filtered records: {len(result_2)}"
        )
        
        # Third call with same data
        result_3 = loader.process_incremental(
            df_original,
            source,
            timestamp_column,
            "exec_003"
        )
        
        # Property: Third call should also process no records
        assert len(result_3) == 0, (
            f"Third process_incremental should still process no records\n"
            f"Filtered records: {len(result_3)}"
        )
        
        # Verify state is correct
        last_timestamp = loader.get_last_processed_timestamp(source)
        expected_timestamp = df_original[timestamp_column].max()
        
        assert last_timestamp == expected_timestamp, (
            f"State not maintained correctly\n"
            f"Expected: {expected_timestamp}\n"
            f"Actual: {last_timestamp}"
        )



# ============================================================================
# Error Handler Property Tests
# ============================================================================

from src.etl.error_handler import ErrorHandler, ErrorType, ErrorSeverity


@st.composite
def error_scenario_strategy(draw):
    """Generate random error scenarios for testing error logging.
    
    Creates:
    - Error type (data, business rule, system, security)
    - Error message
    - Execution ID
    - Optional record ID
    - Optional context information
    - Optional exception
    """
    error_type = draw(st.sampled_from(list(ErrorType)))
    
    # Generate error message
    error_message = draw(st.text(
        alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd', 'Zs'), min_codepoint=32, max_codepoint=126),
        min_size=10,
        max_size=200
    ))
    
    # Generate execution ID
    execution_id = draw(st.text(
        alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), min_codepoint=ord('a'), max_codepoint=ord('z')),
        min_size=5,
        max_size=20
    ))
    
    # Optional record ID
    has_record_id = draw(st.booleans())
    record_id = None
    if has_record_id:
        record_id = draw(st.text(
            alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), min_codepoint=ord('A'), max_codepoint=ord('Z')),
            min_size=5,
            max_size=20
        ))
    
    # Optional context
    has_context = draw(st.booleans())
    context = None
    if has_context:
        # Generate 1-5 context key-value pairs
        num_context_items = draw(st.integers(min_value=1, max_value=5))
        context = {}
        for i in range(num_context_items):
            key = f"context_key_{i}"
            value = draw(st.one_of(
                st.text(min_size=1, max_size=50),
                st.integers(min_value=-1000, max_value=1000),
                st.floats(min_value=-1000.0, max_value=1000.0, allow_nan=False, allow_infinity=False)
            ))
            context[key] = value
    
    # Optional exception
    has_exception = draw(st.booleans())
    exception = None
    if has_exception:
        exception_type = draw(st.sampled_from([ValueError, TypeError, KeyError, RuntimeError]))
        exception_message = draw(st.text(min_size=5, max_size=100))
        try:
            raise exception_type(exception_message)
        except exception_type as e:
            exception = e
    
    # Severity
    severity = draw(st.sampled_from(list(ErrorSeverity)))
    
    return {
        'error_type': error_type,
        'message': error_message,
        'execution_id': execution_id,
        'record_id': record_id,
        'context': context,
        'exception': exception,
        'severity': severity
    }


# Property 8: Error logging completeness
# **Validates: Requirements 3.5**
@given(
    error_scenario=error_scenario_strategy()
)
@settings(max_examples=100, deadline=None)
def test_error_logging_completeness(error_scenario):
    """
    Property 8: Error logging completeness
    
    For any error that occurs during ETL processing, the error log should 
    contain timestamp, record identifier, and error type.
    
    This property verifies that:
    1. Every logged error has a timestamp
    2. Every logged error has an error type
    3. Record identifier is included when provided
    4. Execution ID is always present
    5. Error message is always present
    6. Stack trace is included when exception is provided
    7. Context information is preserved when provided
    8. Severity level is recorded
    9. All required fields are non-null and properly formatted
    
    **Validates: Requirements 3.5**
    """
    import json
    import tempfile
    from datetime import datetime
    from pathlib import Path
    
    # Create error handler with temporary error zone
    with tempfile.TemporaryDirectory() as tmp_dir:
        error_handler = ErrorHandler(error_zone_path=str(Path(tmp_dir) / "error"))
        
        try:
            # Log the error
            result = error_handler.log_error(
                error_type=error_scenario['error_type'],
                message=error_scenario['message'],
                execution_id=error_scenario['execution_id'],
                record_id=error_scenario['record_id'],
                severity=error_scenario['severity'],
                exception=error_scenario['exception'],
                context=error_scenario['context']
            )
            
            # Property assertion 1: Result should contain timestamp
            assert 'timestamp' in result, (
            f"Error log missing timestamp field!\n"
            f"Error type: {error_scenario['error_type']}\n"
            f"Result keys: {result.keys()}"
        )
        assert result['timestamp'] is not None, (
            f"Error log timestamp is None!"
        )
        assert isinstance(result['timestamp'], str), (
            f"Error log timestamp should be string, got {type(result['timestamp'])}"
        )
        
        # Verify timestamp is valid ISO format
        try:
            parsed_timestamp = datetime.fromisoformat(result['timestamp'].replace('Z', '+00:00'))
            assert parsed_timestamp is not None
        except ValueError as e:
            raise AssertionError(
                f"Error log timestamp is not valid ISO format: {result['timestamp']}\n"
                f"Parse error: {e}"
            )
        
        # Property assertion 2: Result should contain error_type
        assert 'error_type' in result, (
            f"Error log missing error_type field!\n"
            f"Result keys: {result.keys()}"
        )
        assert result['error_type'] is not None, (
            f"Error log error_type is None!"
        )
        assert result['error_type'] == error_scenario['error_type'].value, (
            f"Error log error_type mismatch!\n"
            f"Expected: {error_scenario['error_type'].value}\n"
            f"Actual: {result['error_type']}"
        )
        
        # Property assertion 3: Result should contain execution_id
        assert 'execution_id' in result, (
            f"Error log missing execution_id field!\n"
            f"Result keys: {result.keys()}"
        )
        assert result['execution_id'] is not None, (
            f"Error log execution_id is None!"
        )
        assert result['execution_id'] == error_scenario['execution_id'], (
            f"Error log execution_id mismatch!\n"
            f"Expected: {error_scenario['execution_id']}\n"
            f"Actual: {result['execution_id']}"
        )
        
        # Property assertion 4: Result should contain message
        assert 'message' in result, (
            f"Error log missing message field!\n"
            f"Result keys: {result.keys()}"
        )
        assert result['message'] is not None, (
            f"Error log message is None!"
        )
        assert result['message'] == error_scenario['message'], (
            f"Error log message mismatch!\n"
            f"Expected: {error_scenario['message']}\n"
            f"Actual: {result['message']}"
        )
        
        # Property assertion 5: Result should contain severity
        assert 'severity' in result, (
            f"Error log missing severity field!\n"
            f"Result keys: {result.keys()}"
        )
        assert result['severity'] is not None, (
            f"Error log severity is None!"
        )
        assert result['severity'] == error_scenario['severity'].value, (
            f"Error log severity mismatch!\n"
            f"Expected: {error_scenario['severity'].value}\n"
            f"Actual: {result['severity']}"
        )
        
        # Property assertion 6: Record ID should match when provided
        assert 'record_id' in result, (
            f"Error log missing record_id field!\n"
            f"Result keys: {result.keys()}"
        )
        if error_scenario['record_id'] is not None:
            assert result['record_id'] == error_scenario['record_id'], (
                f"Error log record_id mismatch!\n"
                f"Expected: {error_scenario['record_id']}\n"
                f"Actual: {result['record_id']}"
            )
        else:
            # record_id can be None if not provided
            assert result['record_id'] is None, (
                f"Error log record_id should be None when not provided!\n"
                f"Actual: {result['record_id']}"
            )
        
        # Property assertion 7: Stack trace should be present when exception provided
        assert 'stack_trace' in result, (
            f"Error log missing stack_trace field!\n"
            f"Result keys: {result.keys()}"
        )
        if error_scenario['exception'] is not None:
            assert result['stack_trace'] is not None, (
                f"Error log stack_trace is None when exception was provided!"
            )
            assert isinstance(result['stack_trace'], list), (
                f"Error log stack_trace should be list, got {type(result['stack_trace'])}"
            )
            assert len(result['stack_trace']) > 0, (
                f"Error log stack_trace is empty when exception was provided!"
            )
            # Verify exception type is in stack trace
            stack_trace_str = ''.join(result['stack_trace'])
            exception_type_name = type(error_scenario['exception']).__name__
            assert exception_type_name in stack_trace_str, (
                f"Exception type '{exception_type_name}' not found in stack trace!\n"
                f"Stack trace: {stack_trace_str}"
            )
        else:
            # stack_trace should be None if no exception
            assert result['stack_trace'] is None, (
                f"Error log stack_trace should be None when no exception provided!\n"
                f"Actual: {result['stack_trace']}"
            )
        
        # Property assertion 8: Context should be preserved when provided
        assert 'context' in result, (
            f"Error log missing context field!\n"
            f"Result keys: {result.keys()}"
        )
        if error_scenario['context'] is not None:
            assert result['context'] == error_scenario['context'], (
                f"Error log context mismatch!\n"
                f"Expected: {error_scenario['context']}\n"
                f"Actual: {result['context']}"
            )
        else:
            # context should be empty dict if not provided
            assert result['context'] == {}, (
                f"Error log context should be empty dict when not provided!\n"
                f"Actual: {result['context']}"
            )
        
        # Property assertion 9: Error log should be persisted to file
        log_file = Path(tmp_dir) / "error" / "error_log.json"
        assert log_file.exists(), (
            f"Error log file not created!\n"
            f"Expected path: {log_file}"
        )
        
        # Read and verify log file content
        with open(log_file, 'r') as f:
            log_lines = f.readlines()
        
        assert len(log_lines) > 0, (
            f"Error log file is empty!"
        )
        
        # Parse last log entry (should be our error)
        last_entry = json.loads(log_lines[-1].strip())
        
        # Verify all fields are present in persisted log
        assert last_entry['timestamp'] == result['timestamp'], (
            f"Persisted log timestamp mismatch"
        )
        assert last_entry['execution_id'] == result['execution_id'], (
            f"Persisted log execution_id mismatch"
        )
        assert last_entry['error_type'] == result['error_type'], (
            f"Persisted log error_type mismatch"
        )
        assert last_entry['message'] == result['message'], (
            f"Persisted log message mismatch"
        )
        assert last_entry['severity'] == result['severity'], (
            f"Persisted log severity mismatch"
        )
        assert last_entry['record_id'] == result['record_id'], (
            f"Persisted log record_id mismatch"
        )
        
        # Property assertion 10: Error summary should include this error
        summary = error_handler.get_error_summary(error_scenario['execution_id'])
        
        assert summary['execution_id'] == error_scenario['execution_id'], (
            f"Error summary execution_id mismatch"
        )
        assert summary['total_errors'] > 0, (
            f"Error summary shows no errors after logging one!"
        )
        assert summary['by_type'][error_scenario['error_type'].value] > 0, (
            f"Error summary doesn't count error of type {error_scenario['error_type'].value}"
        )
        assert summary['by_severity'][error_scenario['severity'].value] > 0, (
            f"Error summary doesn't count error of severity {error_scenario['severity'].value}"
        )
        
        # Verify the error appears in the summary's error list
        assert len(summary['errors']) > 0, (
            f"Error summary errors list is empty!"
        )
        
        # Find our error in the summary
        found_error = False
        for error_entry in summary['errors']:
            if (error_entry['execution_id'] == error_scenario['execution_id'] and
                error_entry['message'] == error_scenario['message']):
                found_error = True
                break
        
            assert found_error, (
                f"Logged error not found in error summary!\n"
                f"Expected message: {error_scenario['message']}\n"
                f"Summary errors: {summary['errors']}"
            )
        finally:
            # Close logger handlers to release file locks
            for handler in error_handler.logger.handlers[:]:
                handler.close()
                error_handler.logger.removeHandler(handler)
