# ETL Pipeline Components

This module contains the core ETL (Extract, Transform, Load) pipeline components for the Banking Transaction Monitoring Platform.

## Components

### SchemaValidator

Validates dataframes against JSON schema definitions, checking:
- Required columns presence
- Data type correctness
- Nullable constraint enforcement

**Usage:**

```python
from src.etl.schema_validator import SchemaValidator

# Load schema from JSON file
validator = SchemaValidator.from_json_file('config/schemas/transactions_schema.json')

# Validate a dataframe
is_valid, errors = validator.validate(df)

if not is_valid:
    for error in errors:
        print(f"Validation error: {error}")
```

**Schema Definition Format:**

```json
{
  "name": "schema_name",
  "description": "Schema description",
  "required_columns": ["col1", "col2"],
  "columns": {
    "col1": {
      "type": "int64",
      "nullable": false,
      "description": "Column description"
    },
    "col2": {
      "type": "float64",
      "nullable": true,
      "description": "Optional column"
    }
  }
}
```

**Supported Data Types:**
- `int64` - Integer types (int8, int16, int32, int64, Int64)
- `float64` - Float types (float32, float64, Float64)
- `object` - String/text types (object, string)
- `datetime64` - Datetime types
- `bool` - Boolean types

## Schema Files

Schema definitions are stored in `config/schemas/`:
- `transactions_schema.json` - Transaction records
- `customers_schema.json` - Customer master data
- `accounts_schema.json` - Bank accounts
- `loans_schema.json` - Loan records

## Testing

Unit tests: `tests/unit/test_schema_validator.py`
Integration tests: `tests/integration/test_schema_validator_integration.py`

Run tests:
```bash
pytest tests/unit/test_schema_validator.py -v
pytest tests/integration/test_schema_validator_integration.py -v
```

## Requirements

Validates:
- Requirement 3.1: ETL Pipeline SHALL validate data against defined schemas
- Requirement 11.1: Platform SHALL serialize configuration data using JSON format
