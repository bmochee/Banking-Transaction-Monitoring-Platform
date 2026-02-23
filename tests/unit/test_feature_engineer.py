"""
Unit tests for FeatureEngineer class.

Tests basic functionality of feature engineering components including
transaction velocity, average spend, geographic deviation, and feature storage.
"""

import pytest
import pandas as pd
from datetime import datetime, timedelta
from unittest.mock import Mock, MagicMock, patch
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from ml.feature_engineer import FeatureEngineer


class TestFeatureEngineer:
    """Test suite for FeatureEngineer class."""
    
    @pytest.fixture
    def mock_engine(self):
        """Create mock database engine."""
        engine = Mock()
        engine.connect = MagicMock()
        return engine
    
    @pytest.fixture
    def feature_engineer(self, mock_engine):
        """Create FeatureEngineer instance with mocked database."""
        with patch('ml.feature_engineer.create_engine', return_value=mock_engine):
            engineer = FeatureEngineer("postgresql://test:test@localhost/test")
            engineer.engine = mock_engine
            return engineer
    
    def test_initialization(self):
        """Test FeatureEngineer initialization."""
        with patch('ml.feature_engineer.create_engine') as mock_create:
            mock_engine = Mock()
            mock_create.return_value = mock_engine
            
            engineer = FeatureEngineer("postgresql://test:test@localhost/test")
            
            assert engineer.engine == mock_engine
            mock_create.assert_called_once_with("postgresql://test:test@localhost/test")
    
    def test_calculate_transaction_velocity(self, feature_engineer, mock_engine):
        """Test transaction velocity calculation."""
        # Mock database response
        mock_conn = MagicMock()
        mock_result = Mock()
        mock_result.fetchone.return_value = (5.0,)
        mock_conn.execute.return_value = mock_result
        mock_engine.connect.return_value.__enter__.return_value = mock_conn
        
        # Calculate velocity
        velocity = feature_engineer.calculate_transaction_velocity(
            customer_id="CUST001",
            as_of_date=datetime(2024, 1, 15),
            time_window=timedelta(days=7)
        )
        
        assert velocity == 5.0
        mock_conn.execute.assert_called_once()
    
    def test_calculate_transaction_velocity_no_data(self, feature_engineer, mock_engine):
        """Test transaction velocity with no transactions."""
        # Mock database response with no data
        mock_conn = MagicMock()
        mock_result = Mock()
        mock_result.fetchone.return_value = (0,)
        mock_conn.execute.return_value = mock_result
        mock_engine.connect.return_value.__enter__.return_value = mock_conn
        
        velocity = feature_engineer.calculate_transaction_velocity(
            customer_id="CUST999",
            as_of_date=datetime(2024, 1, 15),
            time_window=timedelta(days=7)
        )
        
        assert velocity == 0.0
    
    def test_calculate_average_spend(self, feature_engineer, mock_engine):
        """Test average spend calculation."""
        # Mock database response
        mock_conn = MagicMock()
        mock_result = Mock()
        mock_result.fetchone.return_value = (250.50,)
        mock_conn.execute.return_value = mock_result
        mock_engine.connect.return_value.__enter__.return_value = mock_conn
        
        avg_spend = feature_engineer.calculate_average_spend(
            customer_id="CUST001",
            as_of_date=datetime(2024, 1, 15),
            time_window=timedelta(days=30)
        )
        
        assert avg_spend == 250.50
        mock_conn.execute.assert_called_once()
    
    def test_calculate_average_spend_no_data(self, feature_engineer, mock_engine):
        """Test average spend with no transactions."""
        # Mock database response with NULL
        mock_conn = MagicMock()
        mock_result = Mock()
        mock_result.fetchone.return_value = (None,)
        mock_conn.execute.return_value = mock_result
        mock_engine.connect.return_value.__enter__.return_value = mock_conn
        
        avg_spend = feature_engineer.calculate_average_spend(
            customer_id="CUST999",
            as_of_date=datetime(2024, 1, 15),
            time_window=timedelta(days=30)
        )
        
        assert avg_spend == 0.0
    
    def test_haversine_distance(self, feature_engineer):
        """Test Haversine distance calculation."""
        # Test known distance: New York to Los Angeles (approx 3944 km)
        ny_lat, ny_lon = 40.7128, -74.0060
        la_lat, la_lon = 34.0522, -118.2437
        
        distance = feature_engineer._haversine_distance(ny_lat, ny_lon, la_lat, la_lon)
        
        # Should be approximately 3944 km (allow 10% tolerance)
        assert 3500 < distance < 4400
    
    def test_haversine_distance_same_point(self, feature_engineer):
        """Test Haversine distance for same point."""
        lat, lon = 40.7128, -74.0060
        
        distance = feature_engineer._haversine_distance(lat, lon, lat, lon)
        
        assert distance == 0.0
    
    def test_calculate_geographic_deviation(self, feature_engineer, mock_engine):
        """Test geographic deviation calculation."""
        # Mock database responses
        mock_conn = MagicMock()
        
        # First call: typical location
        typical_result = Mock()
        typical_result.fetchone.return_value = (40.7128, -74.0060)
        
        # Second call: recent transactions
        recent_result = Mock()
        recent_result.fetchall.return_value = [
            (40.7580, -73.9855),  # Times Square
            (40.7489, -73.9680),  # Empire State Building
        ]
        
        mock_conn.execute.side_effect = [typical_result, recent_result]
        mock_engine.connect.return_value.__enter__.return_value = mock_conn
        
        deviation = feature_engineer.calculate_geographic_deviation(
            customer_id="CUST001",
            as_of_date=datetime(2024, 1, 15)
        )
        
        # Should be a small positive number (within NYC)
        assert 0 < deviation < 10  # Less than 10 km
    
    def test_calculate_geographic_deviation_no_typical_location(self, feature_engineer, mock_engine):
        """Test geographic deviation with no typical location."""
        # Mock database response with no typical location
        mock_conn = MagicMock()
        mock_result = Mock()
        mock_result.fetchone.return_value = (None, None)
        mock_conn.execute.return_value = mock_result
        mock_engine.connect.return_value.__enter__.return_value = mock_conn
        
        deviation = feature_engineer.calculate_geographic_deviation(
            customer_id="CUST999",
            as_of_date=datetime(2024, 1, 15)
        )
        
        assert deviation == 0.0
    
    def test_calculate_repayment_behavior(self, feature_engineer):
        """Test repayment behavior calculation."""
        repayment = feature_engineer.calculate_repayment_behavior(
            customer_id="CUST001",
            as_of_date=datetime(2024, 1, 15)
        )
        
        # Should return neutral values (current implementation)
        assert repayment["on_time_rate"] == 1.0
        assert repayment["avg_delay_days"] == 0.0
    
    def test_generate_feature_set(self, feature_engineer, mock_engine):
        """Test feature set generation for multiple customers."""
        # Mock database responses for all feature calculations
        mock_conn = MagicMock()
        
        # Mock responses for each customer and feature type
        mock_results = [
            Mock(fetchone=Mock(return_value=(5.0,))),  # velocity customer 1
            Mock(fetchone=Mock(return_value=(15.0,))),  # velocity customer 1
            Mock(fetchone=Mock(return_value=(100.0,))),  # avg_spend customer 1
            Mock(fetchone=Mock(return_value=(250.0,))),  # avg_spend customer 1
            Mock(fetchone=Mock(return_value=(40.7, -74.0))),  # geo typical customer 1
            Mock(fetchall=Mock(return_value=[(40.75, -73.98)])),  # geo recent customer 1
            Mock(fetchone=Mock(return_value=(3.0,))),  # velocity customer 2
            Mock(fetchone=Mock(return_value=(10.0,))),  # velocity customer 2
            Mock(fetchone=Mock(return_value=(75.0,))),  # avg_spend customer 2
            Mock(fetchone=Mock(return_value=(200.0,))),  # avg_spend customer 2
            Mock(fetchone=Mock(return_value=(40.7, -74.0))),  # geo typical customer 2
            Mock(fetchall=Mock(return_value=[(40.76, -73.97)])),  # geo recent customer 2
        ]
        
        mock_conn.execute.side_effect = mock_results
        mock_engine.connect.return_value.__enter__.return_value = mock_conn
        
        # Generate features
        features_df = feature_engineer.generate_feature_set(
            customer_ids=["CUST001", "CUST002"],
            as_of_date=datetime(2024, 1, 15)
        )
        
        # Verify DataFrame structure
        assert len(features_df) == 2
        assert "customer_id" in features_df.columns
        assert "as_of_date" in features_df.columns
        assert "transaction_velocity_7d" in features_df.columns
        assert "transaction_velocity_30d" in features_df.columns
        assert "avg_spend_7d" in features_df.columns
        assert "avg_spend_30d" in features_df.columns
        assert "geographic_deviation" in features_df.columns
        assert "repayment_on_time_rate" in features_df.columns
        assert "repayment_avg_delay_days" in features_df.columns
        
        # Verify customer IDs
        assert "CUST001" in features_df["customer_id"].values
        assert "CUST002" in features_df["customer_id"].values
    
    def test_generate_feature_set_empty_list(self, feature_engineer):
        """Test feature set generation with empty customer list."""
        features_df = feature_engineer.generate_feature_set(
            customer_ids=[],
            as_of_date=datetime(2024, 1, 15)
        )
        
        assert len(features_df) == 0
        assert isinstance(features_df, pd.DataFrame)
    
    def test_store_features(self, feature_engineer, mock_engine):
        """Test feature storage."""
        # Create sample features DataFrame
        features_df = pd.DataFrame({
            "customer_id": ["CUST001", "CUST002"],
            "as_of_date": [datetime(2024, 1, 15).date(), datetime(2024, 1, 15).date()],
            "transaction_velocity_7d": [5.0, 3.0],
            "transaction_velocity_30d": [15.0, 10.0],
            "avg_spend_7d": [100.0, 75.0],
            "avg_spend_30d": [250.0, 200.0],
            "geographic_deviation": [2.5, 3.0],
            "repayment_on_time_rate": [1.0, 1.0],
            "repayment_avg_delay_days": [0.0, 0.0]
        })
        
        # Mock to_sql method
        with patch.object(pd.DataFrame, 'to_sql', return_value=2) as mock_to_sql:
            rows_stored = feature_engineer.store_features(features_df)
            
            assert rows_stored == 2
            mock_to_sql.assert_called_once()
    
    def test_store_features_empty_dataframe(self, feature_engineer):
        """Test storing empty DataFrame."""
        empty_df = pd.DataFrame()
        
        rows_stored = feature_engineer.store_features(empty_df)
        
        assert rows_stored == 0
    
    def test_close(self, feature_engineer, mock_engine):
        """Test closing database connection."""
        feature_engineer.close()
        
        mock_engine.dispose.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
