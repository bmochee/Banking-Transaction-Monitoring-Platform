# Serialization Utilities

This module provides utilities for serializing and deserializing various data types used throughout the Banking Transaction Monitoring Platform.

## Features

- **JSON Configuration Serialization**: Save and load configuration dictionaries
- **ML Model Serialization**: Persist and load trained machine learning models
- **DataFrame Serialization**: Save and load tabular data in CSV or Parquet format
- **Integrity Validation**: Optional checksum validation to detect data corruption

## Usage

### Configuration Serialization

```python
from src.utils.serialization import serialize_config, deserialize_config

# Serialize configuration
config = {
    "database": {"host": "localhost", "port": 5432},
    "etl": {"batch_size": 1000}
}
serialize_config(config, "config/settings.json")

# Deserialize configuration
loaded_config = deserialize_config("config/settings.json")
```

### Model Serialization

```python
from src.utils.serialization import serialize_model, deserialize_model
from sklearn.ensemble import RandomForestClassifier

# Train and serialize model
model = RandomForestClassifier()
model.fit(X_train, y_train)

metadata = {"version": "1.0", "accuracy": 0.95}
serialize_model(model, "models/fraud_model.joblib", metadata=metadata)

# Deserialize model
loaded_model, loaded_metadata = deserialize_model("models/fraud_model.joblib")
```

### DataFrame Serialization

```python
from src.utils.serialization import serialize_dataframe, deserialize_dataframe
import pandas as pd

# Serialize DataFrame
data = pd.DataFrame({"col1": [1, 2, 3], "col2": ["a", "b", "c"]})

# CSV format
serialize_dataframe(data, "data/output.csv", format="csv")

# Parquet format (recommended for large datasets)
serialize_dataframe(data, "data/output.parquet", format="parquet")

# Deserialize DataFrame (format auto-detected from extension)
loaded_data = deserialize_dataframe("data/output.parquet")
```

## Integrity Validation

All serialization functions support optional integrity validation using SHA256 checksums:

```python
# Enable integrity validation (default: True)
serialize_config(config, "config.json", validate_integrity=True)

# This creates two files:
# - config.json (the actual data)
# - config.json.checksum (SHA256 checksum)

# Deserialization validates the checksum
try:
    config = deserialize_config("config.json", validate_integrity=True)
except IntegrityError:
    print("File has been corrupted!")
```

## Error Handling

The module defines custom exceptions:

- `SerializationError`: Raised when serialization/deserialization fails
- `IntegrityError`: Raised when integrity validation detects corruption

```python
from src.utils.serialization import SerializationError, IntegrityError

try:
    config = deserialize_config("config.json")
except FileNotFoundError:
    print("Configuration file not found")
except IntegrityError:
    print("Configuration file is corrupted")
except SerializationError as e:
    print(f"Failed to load configuration: {e}")
```

## Requirements

This module validates the following requirements:
- **11.1**: JSON configuration serialization
- **11.2**: ML model serialization with versioning
- **11.3**: Tabular data format support (CSV and Parquet)
- **11.4**: Serialization integrity validation

## Testing

Run the unit tests:

```bash
python -m pytest tests/unit/test_serialization.py -v
```

All tests include:
- Round-trip serialization/deserialization
- Integrity validation
- Error handling
- Edge cases (empty data, null values, etc.)
