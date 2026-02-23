"""Schema Validator Component - Validates data against defined schemas.

This module implements schema validation for dataframes, checking required columns,
data types, and nullable constraints against JSON schema definitions.

Requirements: 3.1, 11.1
"""

import json
from pathlib import Path
from typing import Dict, List, Tuple
import pandas as pd
import numpy as np


class SchemaValidator:
    """Validates data against defined schemas.
    
    The SchemaValidator loads schema definitions from JSON configuration files
    and validates dataframes against these schemas, checking for missing columns,
    incorrect data types, and nullable constraint violations.
    
    Attributes:
        schema: Dictionary containing the schema definition
    """
    
    def __init__(self, schema_definition: Dict):
        """Initialize SchemaValidator with a schema definition.
        
        Args:
            schema_definition: Dictionary containing schema definition with keys:
                - name: Schema name
                - required_columns: List of required column names
                - columns: Dict mapping column names to their specifications
                    - type: Expected pandas dtype (e.g., 'int64', 'float64', 'object', 'datetime64')
                    - nullable: Boolean indicating if nulls are allowed
                    - description: Column description
        
        Raises:
            ValueError: If schema_definition is missing required keys
        """
        if not isinstance(schema_definition, dict):
            raise ValueError("schema_definition must be a dictionary")
        
        required_keys = ['name', 'required_columns', 'columns']
        missing_keys = [key for key in required_keys if key not in schema_definition]
        if missing_keys:
            raise ValueError(f"schema_definition missing required keys: {missing_keys}")
        
        self.schema = schema_definition
    
    @classmethod
    def from_json_file(cls, schema_path: str) -> 'SchemaValidator':
        """Create SchemaValidator from a JSON schema file.
        
        Args:
            schema_path: Path to JSON schema file
            
        Returns:
            SchemaValidator: Initialized validator instance
            
        Raises:
            FileNotFoundError: If schema file does not exist
            json.JSONDecodeError: If schema file is not valid JSON
            ValueError: If schema is invalid
        """
        path = Path(schema_path)
        if not path.exists():
            raise FileNotFoundError(f"Schema file not found: {schema_path}")
        
        try:
            with open(path, 'r') as f:
                schema_definition = json.load(f)
        except json.JSONDecodeError as e:
            raise json.JSONDecodeError(
                f"Invalid JSON in schema file {schema_path}: {e.msg}",
                e.doc,
                e.pos
            )
        
        return cls(schema_definition)
    
    def validate(self, data: pd.DataFrame) -> Tuple[bool, List[str]]:
        """Validate dataframe against schema.
        
        Performs comprehensive validation including:
        - Required columns presence
        - Data type correctness
        - Nullable constraint enforcement
        
        Args:
            data: DataFrame to validate
            
        Returns:
            Tuple[bool, List[str]]: (is_valid, list of validation errors)
                - is_valid: True if all validations pass, False otherwise
                - errors: List of error messages describing validation failures
        """
        errors = []
        
        # Check required columns
        missing_columns = self.check_required_columns(data)
        if missing_columns:
            errors.extend([f"Missing required column: {col}" for col in missing_columns])
        
        # Check data types (only for columns that exist)
        type_errors = self.check_data_types(data)
        if type_errors:
            errors.extend(type_errors)
        
        # Check nullable constraints (only for columns that exist and have correct types)
        nullable_errors = self._check_nullable_constraints(data)
        if nullable_errors:
            errors.extend(nullable_errors)
        
        is_valid = len(errors) == 0
        return is_valid, errors
    
    def check_required_columns(self, data: pd.DataFrame) -> List[str]:
        """Check for missing required columns.
        
        Args:
            data: DataFrame to check
            
        Returns:
            List[str]: List of missing required column names (empty if all present)
        """
        required_columns = set(self.schema['required_columns'])
        actual_columns = set(data.columns)
        missing_columns = required_columns - actual_columns
        return sorted(list(missing_columns))
    
    def check_data_types(self, data: pd.DataFrame) -> List[str]:
        """Validate column data types.
        
        Checks that each column in the dataframe matches the expected type
        defined in the schema. Handles pandas dtype variations and conversions.
        
        Args:
            data: DataFrame to check
            
        Returns:
            List[str]: List of data type error messages (empty if all correct)
        """
        errors = []
        columns_spec = self.schema['columns']
        
        for col_name, col_spec in columns_spec.items():
            # Skip columns not in dataframe
            if col_name not in data.columns:
                continue
            
            expected_type = col_spec['type']
            actual_dtype = data[col_name].dtype
            
            # Check type compatibility
            if not self._is_type_compatible(actual_dtype, expected_type):
                errors.append(
                    f"Column '{col_name}' has incorrect type: "
                    f"expected {expected_type}, got {actual_dtype}"
                )
        
        return errors
    
    def _is_type_compatible(self, actual_dtype: np.dtype, expected_type: str) -> bool:
        """Check if actual dtype is compatible with expected type.
        
        Args:
            actual_dtype: Actual pandas dtype
            expected_type: Expected type string from schema
            
        Returns:
            bool: True if types are compatible, False otherwise
        """
        actual_str = str(actual_dtype)
        
        # Integer types
        if expected_type == 'int64':
            return actual_str in ['int64', 'int32', 'int16', 'int8', 'Int64']
        
        # Float types
        elif expected_type == 'float64':
            return actual_str in ['float64', 'float32', 'Float64']
        
        # String/object types
        elif expected_type == 'object':
            return actual_str in ['object', 'string']
        
        # Datetime types
        elif expected_type == 'datetime64':
            return 'datetime64' in actual_str
        
        # Boolean types
        elif expected_type == 'bool':
            return actual_str in ['bool', 'boolean']
        
        # Exact match fallback
        return actual_str == expected_type
    
    def _check_nullable_constraints(self, data: pd.DataFrame) -> List[str]:
        """Check nullable constraints for columns.
        
        Args:
            data: DataFrame to check
            
        Returns:
            List[str]: List of nullable constraint violation messages
        """
        errors = []
        columns_spec = self.schema['columns']
        
        for col_name, col_spec in columns_spec.items():
            # Skip columns not in dataframe
            if col_name not in data.columns:
                continue
            
            nullable = col_spec.get('nullable', True)
            
            # If column is not nullable, check for null values
            if not nullable:
                null_count = data[col_name].isna().sum()
                if null_count > 0:
                    errors.append(
                        f"Column '{col_name}' contains {null_count} null value(s) "
                        f"but is marked as non-nullable"
                    )
        
        return errors
    
    def get_schema_info(self) -> Dict:
        """Get schema information summary.
        
        Returns:
            Dict: Schema information including name, required columns, and column specs
        """
        return {
            'name': self.schema['name'],
            'description': self.schema.get('description', ''),
            'required_columns': self.schema['required_columns'],
            'total_columns': len(self.schema['columns']),
            'columns': self.schema['columns']
        }
