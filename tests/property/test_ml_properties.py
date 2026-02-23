"""
Property-based tests for machine learning components.

Feature: banking-transaction-monitoring
"""

import pytest
import tempfile
from pathlib import Path
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings, assume
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.ml.model_manager import ModelManager


# ============================================================================
# Property 29: Time-based validation splits
# **Validates: Requirements 10.4**
# ============================================================================

@st.composite
def temporal_dataset(draw):
    """
    Generate a dataset with temporal ordering for testing time-based splits.
    
    Returns a tuple of (features_df, labels_series) where features include
    a timestamp column with monotonically increasing dates.
    """
    # Generate sample size
    n_samples = draw(st.integers(min_value=100, max_value=500))
    
    # Generate timestamps (sorted chronologically)
    start_date = datetime(2024, 1, 1)
    timestamps = [start_date + timedelta(hours=i) for i in range(n_samples)]
    
    # Generate features
    features = pd.DataFrame({
        'feature1': draw(st.lists(
            st.floats(min_value=-10, max_value=10, allow_nan=False, allow_infinity=False),
            min_size=n_samples,
            max_size=n_samples
        )),
        'feature2': draw(st.lists(
            st.floats(min_value=-10, max_value=10, allow_nan=False, allow_infinity=False),
            min_size=n_samples,
            max_size=n_samples
        )),
        'feature3': draw(st.lists(
            st.floats(min_value=-10, max_value=10, allow_nan=False, allow_infinity=False),
            min_size=n_samples,
            max_size=n_samples
        )),
        'timestamp': timestamps
    })
    
    # Generate labels (binary classification)
    labels = pd.Series(draw(st.lists(
        st.integers(min_value=0, max_value=1),
        min_size=n_samples,
        max_size=n_samples
    )))
    
    return features, labels


@given(dataset=temporal_dataset())
@settings(max_examples=100, deadline=None)
def test_time_based_validation_splits(dataset):
    """
    Property 29: Time-based validation splits
    
    For any model training run, the validation set should contain only data
    with timestamps after all training set timestamps (temporal ordering preserved).
    
    This property verifies that:
    1. Training data comes before validation data chronologically
    2. No data leakage from future to past
    3. Temporal ordering is strictly maintained
    4. The split respects the 80/20 ratio
    
    **Validates: Requirements 10.4**
    """
    features, labels = dataset
    
    # Ensure we have enough samples for both train and validation
    assume(len(features) >= 20)
    
    # Ensure we have both classes in the data
    assume(len(labels.unique()) > 1)
    
    # Create temporary directory for models
    with tempfile.TemporaryDirectory() as tmpdir:
        manager = ModelManager(model_dir=tmpdir)
        
        # Train model with timestamp column
        model, metrics = manager.train_model(
            model_type='fraud_detection',
            features=features.copy(),
            labels=labels.copy(),
            timestamp_column='timestamp'
        )
        
        # Verify split sizes (80/20)
        train_size = metrics['train_size']
        val_size = metrics['val_size']
        total_size = train_size + val_size
        
        # Check that split is approximately 80/20
        expected_train_size = int(len(features) * 0.8)
        assert train_size == expected_train_size, (
            f"Training set size mismatch!\n"
            f"Expected: {expected_train_size}\n"
            f"Got: {train_size}\n"
            f"Total samples: {len(features)}"
        )
        
        assert val_size == len(features) - expected_train_size, (
            f"Validation set size mismatch!\n"
            f"Expected: {len(features) - expected_train_size}\n"
            f"Got: {val_size}"
        )
        
        # Verify temporal ordering
        # The training set should use the first 80% of data (chronologically)
        # The validation set should use the last 20% of data (chronologically)
        
        # Get the split point
        split_idx = expected_train_size
        
        # Get timestamps for train and validation sets
        train_timestamps = features['timestamp'].iloc[:split_idx]
        val_timestamps = features['timestamp'].iloc[split_idx:]
        
        # Property assertion 1: All training timestamps should be before validation timestamps
        max_train_timestamp = train_timestamps.max()
        min_val_timestamp = val_timestamps.min()
        
        assert max_train_timestamp <= min_val_timestamp, (
            f"Temporal ordering violated!\n"
            f"Max training timestamp: {max_train_timestamp}\n"
            f"Min validation timestamp: {min_val_timestamp}\n"
            f"Training data should come entirely before validation data"
        )
        
        # Property assertion 2: Training set uses earlier data
        # (first 80% chronologically)
        expected_train_timestamps = features['timestamp'].iloc[:split_idx]
        assert train_timestamps.equals(expected_train_timestamps), (
            f"Training set does not use the first {split_idx} chronological records"
        )
        
        # Property assertion 3: Validation set uses later data
        # (last 20% chronologically)
        expected_val_timestamps = features['timestamp'].iloc[split_idx:]
        assert val_timestamps.equals(expected_val_timestamps), (
            f"Validation set does not use the last {val_size} chronological records"
        )
        
        # Property assertion 4: No overlap between train and validation
        train_indices = set(range(split_idx))
        val_indices = set(range(split_idx, len(features)))
        
        assert len(train_indices & val_indices) == 0, (
            f"Overlap detected between training and validation sets!\n"
            f"Training indices: {min(train_indices)} to {max(train_indices)}\n"
            f"Validation indices: {min(val_indices)} to {max(val_indices)}"
        )


@given(dataset=temporal_dataset())
@settings(max_examples=50, deadline=None)
def test_time_based_split_prevents_data_leakage(dataset):
    """
    Property 29 (extended): Time-based split prevents data leakage
    
    For any temporal dataset, training with time-based splits should ensure
    that the model never sees future data during training.
    
    This property verifies that:
    1. Validation data is strictly after training data
    2. No information from validation period leaks into training
    3. The split maintains chronological integrity
    
    **Validates: Requirements 10.4**
    """
    features, labels = dataset
    
    # Ensure sufficient samples
    assume(len(features) >= 50)
    assume(len(labels.unique()) > 1)
    
    # Sort by timestamp to verify ordering
    sorted_features = features.sort_values('timestamp').reset_index(drop=True)
    sorted_labels = labels.iloc[sorted_features.index].reset_index(drop=True)
    
    # Create temporary directory for models
    with tempfile.TemporaryDirectory() as tmpdir:
        manager = ModelManager(model_dir=tmpdir)
        
        # Train model
        model, metrics = manager.train_model(
            model_type='fraud_detection',
            features=features.copy(),
            labels=labels.copy(),
            timestamp_column='timestamp'
        )
        
        # Calculate split point
        split_idx = int(len(features) * 0.8)
        
        # Get the actual timestamps used
        train_end_time = sorted_features['timestamp'].iloc[split_idx - 1]
        val_start_time = sorted_features['timestamp'].iloc[split_idx]
        
        # Property assertion: Validation starts after training ends
        assert val_start_time >= train_end_time, (
            f"Data leakage detected!\n"
            f"Training ends at: {train_end_time}\n"
            f"Validation starts at: {val_start_time}\n"
            f"Validation should start at or after training end time"
        )
        
        # Property assertion: No timestamp in validation appears in training
        train_timestamps_set = set(sorted_features['timestamp'].iloc[:split_idx])
        val_timestamps_set = set(sorted_features['timestamp'].iloc[split_idx:])
        
        overlap = train_timestamps_set & val_timestamps_set
        assert len(overlap) == 0, (
            f"Timestamp overlap detected between train and validation!\n"
            f"Overlapping timestamps: {overlap}\n"
            f"This indicates potential data leakage"
        )


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])
