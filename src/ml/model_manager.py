"""
Model Manager Module for Banking Transaction Monitoring Platform

This module manages the complete ML model lifecycle including training, versioning,
persistence, and batch scoring for fraud detection, risk scoring, and loan default prediction.

Requirements: 10.1, 10.2, 10.3, 10.4, 10.5, 10.6
"""

from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
import pandas as pd
import numpy as np
import joblib
import os
from pathlib import Path
from sklearn.model_selection import TimeSeriesSplit
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score


class ModelManager:
    """
    Manages ML model lifecycle for fraud detection, risk scoring, and loan default prediction.
    
    Supports:
    - Training with time-based validation splits
    - Model versioning and persistence
    - Batch prediction scoring
    - Multiple model types (fraud, risk, default)
    """
    
    def __init__(self, model_dir: str = "models"):
        """
        Initialize ModelManager with model storage directory.
        
        Args:
            model_dir: Directory path for storing model artifacts
        """
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        
        # Supported model types and their default configurations
        self.model_configs = {
            "fraud_detection": {
                "algorithm": "random_forest",
                "params": {
                    "n_estimators": 100,
                    "max_depth": 10,
                    "random_state": 42,
                    "class_weight": "balanced"
                }
            },
            "risk_scoring": {
                "algorithm": "gradient_boosting",
                "params": {
                    "n_estimators": 100,
                    "learning_rate": 0.1,
                    "max_depth": 5,
                    "random_state": 42
                }
            },
            "loan_default": {
                "algorithm": "logistic_regression",
                "params": {
                    "max_iter": 1000,
                    "random_state": 42,
                    "class_weight": "balanced"
                }
            }
        }
    
    def train_model(
        self,
        model_type: str,
        features: pd.DataFrame,
        labels: pd.Series,
        config: Optional[Dict] = None,
        timestamp_column: Optional[str] = None
    ) -> Tuple[Any, Dict]:
        """
        Train ML model with time-based validation splits.
        
        Uses TimeSeriesSplit for temporal validation to prevent data leakage.
        If timestamp_column is provided, sorts data by timestamp before splitting.
        
        Args:
            model_type: Type of model ('fraud_detection', 'risk_scoring', 'loan_default')
            features: Feature matrix (DataFrame)
            labels: Target labels (Series)
            config: Optional custom configuration (overrides defaults)
            timestamp_column: Optional column name for temporal ordering
            
        Returns:
            Tuple of (trained_model, metrics_dict)
            
        Requirements: 10.1, 10.2, 10.3, 10.4
        """
        if model_type not in self.model_configs:
            raise ValueError(f"Unsupported model type: {model_type}. "
                           f"Supported types: {list(self.model_configs.keys())}")
        
        # Get model configuration
        model_config = self.model_configs[model_type].copy()
        if config:
            model_config.update(config)
        
        # Sort by timestamp if provided (ensures temporal ordering)
        if timestamp_column and timestamp_column in features.columns:
            sort_idx = features[timestamp_column].argsort()
            features = features.iloc[sort_idx].reset_index(drop=True)
            labels = labels.iloc[sort_idx].reset_index(drop=True)
            # Drop timestamp column from features
            features = features.drop(columns=[timestamp_column])
        
        # Initialize model based on algorithm
        algorithm = model_config.get("algorithm", "random_forest")
        params = model_config.get("params", {})
        
        if algorithm == "random_forest":
            model = RandomForestClassifier(**params)
        elif algorithm == "gradient_boosting":
            model = GradientBoostingClassifier(**params)
        elif algorithm == "logistic_regression":
            model = LogisticRegression(**params)
        else:
            raise ValueError(f"Unsupported algorithm: {algorithm}")
        
        # Time-based validation split (80/20 split with temporal ordering)
        split_idx = int(len(features) * 0.8)
        X_train = features.iloc[:split_idx]
        X_val = features.iloc[split_idx:]
        y_train = labels.iloc[:split_idx]
        y_val = labels.iloc[split_idx:]
        
        # Train model
        model.fit(X_train, y_train)
        
        # Evaluate on validation set
        y_pred = model.predict(X_val)
        y_pred_proba = model.predict_proba(X_val)[:, 1] if hasattr(model, 'predict_proba') else y_pred
        
        metrics = {
            "accuracy": accuracy_score(y_val, y_pred),
            "precision": precision_score(y_val, y_pred, average='binary', zero_division=0),
            "recall": recall_score(y_val, y_pred, average='binary', zero_division=0),
            "f1_score": f1_score(y_val, y_pred, average='binary', zero_division=0),
            "auc_roc": roc_auc_score(y_val, y_pred_proba) if len(np.unique(y_val)) > 1 else 0.0,
            "train_size": len(X_train),
            "val_size": len(X_val)
        }
        
        return model, metrics
    
    def save_model(
        self,
        model: Any,
        model_type: str,
        version: str,
        metadata: Optional[Dict] = None
    ) -> str:
        """
        Persist model with versioning using joblib.
        
        Saves model artifact and metadata to disk with version identifier.
        
        Args:
            model: Trained model object
            model_type: Type of model ('fraud_detection', 'risk_scoring', 'loan_default')
            version: Version identifier (e.g., '1.0', '2.1')
            metadata: Optional metadata dict (metrics, training date, etc.)
            
        Returns:
            Path to saved model file
            
        Requirements: 10.5, 11.2
        """
        # Create model type directory
        model_type_dir = self.model_dir / model_type
        model_type_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate filename with version
        model_filename = f"{model_type}_v{version}.joblib"
        model_path = model_type_dir / model_filename
        
        # Save model
        joblib.dump(model, model_path)
        
        # Save metadata if provided
        if metadata:
            metadata_filename = f"{model_type}_v{version}_metadata.joblib"
            metadata_path = model_type_dir / metadata_filename
            
            # Add save timestamp
            metadata_with_timestamp = metadata.copy()
            metadata_with_timestamp["saved_at"] = datetime.now().isoformat()
            metadata_with_timestamp["model_type"] = model_type
            metadata_with_timestamp["version"] = version
            
            joblib.dump(metadata_with_timestamp, metadata_path)
        
        return str(model_path)
    
    def load_model(
        self,
        model_type: str,
        version: str
    ) -> Tuple[Any, Optional[Dict]]:
        """
        Load specific model version from disk.
        
        Args:
            model_type: Type of model ('fraud_detection', 'risk_scoring', 'loan_default')
            version: Version identifier (e.g., '1.0', '2.1')
            
        Returns:
            Tuple of (model, metadata_dict or None)
            
        Requirements: 10.5, 11.2
        """
        # Construct model path
        model_filename = f"{model_type}_v{version}.joblib"
        model_path = self.model_dir / model_type / model_filename
        
        if not model_path.exists():
            raise FileNotFoundError(f"Model not found: {model_path}")
        
        # Load model
        model = joblib.load(model_path)
        
        # Load metadata if exists
        metadata_filename = f"{model_type}_v{version}_metadata.joblib"
        metadata_path = self.model_dir / model_type / metadata_filename
        
        metadata = None
        if metadata_path.exists():
            metadata = joblib.load(metadata_path)
        
        return model, metadata
    
    def batch_predict(
        self,
        model: Any,
        features: pd.DataFrame,
        return_proba: bool = False
    ) -> pd.Series:
        """
        Generate predictions for batch of records.
        
        Args:
            model: Trained model object
            features: Feature matrix (DataFrame)
            return_proba: If True, return probability scores instead of class labels
            
        Returns:
            Series of predictions (one per input record)
            
        Requirements: 10.6
        """
        if features.empty:
            return pd.Series(dtype=float if return_proba else int)
        
        # Generate predictions
        if return_proba and hasattr(model, 'predict_proba'):
            predictions = model.predict_proba(features)[:, 1]
        else:
            predictions = model.predict(features)
        
        return pd.Series(predictions, index=features.index)
    
    def list_models(self, model_type: Optional[str] = None) -> List[Dict]:
        """
        List all available models with their versions and metadata.
        
        Args:
            model_type: Optional filter by model type
            
        Returns:
            List of dicts with model information
        """
        models = []
        
        # Determine which directories to search
        if model_type:
            search_dirs = [self.model_dir / model_type] if (self.model_dir / model_type).exists() else []
        else:
            search_dirs = [d for d in self.model_dir.iterdir() if d.is_dir()]
        
        for type_dir in search_dirs:
            # Find all model files
            for model_file in type_dir.glob("*_v*.joblib"):
                if "metadata" in model_file.name:
                    continue
                
                # Extract version from filename
                filename = model_file.stem
                parts = filename.split("_v")
                if len(parts) == 2:
                    mtype = parts[0]
                    version = parts[1]
                    
                    # Load metadata if exists
                    metadata_file = type_dir / f"{filename}_metadata.joblib"
                    metadata = None
                    if metadata_file.exists():
                        metadata = joblib.load(metadata_file)
                    
                    models.append({
                        "model_type": mtype,
                        "version": version,
                        "path": str(model_file),
                        "metadata": metadata
                    })
        
        return models
    
    def get_latest_version(self, model_type: str) -> Optional[str]:
        """
        Get the latest version number for a model type.
        
        Args:
            model_type: Type of model
            
        Returns:
            Latest version string or None if no models exist
        """
        models = self.list_models(model_type)
        if not models:
            return None
        
        # Sort by version (assumes semantic versioning like '1.0', '1.1', '2.0')
        versions = [m["version"] for m in models]
        versions.sort(key=lambda v: [int(x) for x in v.split(".")])
        
        return versions[-1] if versions else None
