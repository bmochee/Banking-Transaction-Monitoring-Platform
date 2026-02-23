"""Unit tests for analytics components.

Tests for ViewRefresher and ViewOptimizer components.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
from src.analytics.view_refresher import ViewRefresher
from src.analytics.view_optimizer import ViewOptimizer


class TestViewRefresher:
    """Tests for ViewRefresher component."""
    
    @patch('src.analytics.view_refresher.create_engine')
    def test_init_success(self, mock_create_engine):
        """Test successful initialization."""
        mock_engine = MagicMock()
        mock_create_engine.return_value = mock_engine
        
        refresher = ViewRefresher("postgresql://user:pass@localhost/db")
        
        assert refresher.engine is not None
        mock_create_engine.assert_called_once()
    
    @patch('src.analytics.view_refresher.create_engine')
    def test_refresh_all_views_success(self, mock_create_engine):
        """Test successful refresh of all views."""
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        mock_result = MagicMock()
        mock_result.scalar.return_value = 100
        mock_conn.execute.return_value = mock_result
        mock_engine.connect.return_value.__enter__.return_value = mock_conn
        mock_create_engine.return_value = mock_engine
        
        refresher = ViewRefresher("postgresql://user:pass@localhost/db")
        result = refresher.refresh_all_views(execution_id="test_exec_123")
        
        assert result['status'] == 'success'
        assert len(result['views_refreshed']) == 3
        assert 'vw_daily_transaction_volume' in result['views_refreshed']
        assert 'vw_high_risk_customers' in result['views_refreshed']
        assert 'vw_abnormal_frequency' in result['views_refreshed']
        assert result['execution_id'] == "test_exec_123"
        assert len(result['errors']) == 0
    
    @patch('src.analytics.view_refresher.create_engine')
    def test_refresh_view_success(self, mock_create_engine):
        """Test successful refresh of a single view."""
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        mock_result = MagicMock()
        mock_result.scalar.return_value = 50
        mock_conn.execute.return_value = mock_result
        mock_engine.connect.return_value.__enter__.return_value = mock_conn
        mock_create_engine.return_value = mock_engine
        
        refresher = ViewRefresher("postgresql://user:pass@localhost/db")
        result = refresher.refresh_view("vw_daily_transaction_volume")
        
        assert result['status'] == 'success'
        assert result['view_name'] == 'vw_daily_transaction_volume'
        assert result['row_count'] == 50
        assert 'error' not in result
    
    @patch('src.analytics.view_refresher.create_engine')
    def test_get_view_info(self, mock_create_engine):
        """Test getting view information."""
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        
        # Mock the view existence check
        mock_result1 = MagicMock()
        mock_result1.fetchone.return_value = ('view', 'SELECT * FROM fact_transactions')
        
        # Mock the count query
        mock_result2 = MagicMock()
        mock_result2.scalar.return_value = 100
        
        mock_conn.execute.side_effect = [mock_result1, mock_result2]
        mock_engine.connect.return_value.__enter__.return_value = mock_conn
        mock_create_engine.return_value = mock_engine
        
        refresher = ViewRefresher("postgresql://user:pass@localhost/db")
        info = refresher.get_view_info("vw_daily_transaction_volume")
        
        assert info['view_name'] == 'vw_daily_transaction_volume'
        assert info['exists'] is True
        assert info['is_materialized'] is False
        assert info['row_count'] == 100
    
    @patch('src.analytics.view_refresher.create_engine')
    def test_list_analytics_views(self, mock_create_engine):
        """Test listing all analytics views."""
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        
        # Mock the view list query
        mock_result = MagicMock()
        mock_result.__iter__.return_value = iter([
            ('vw_daily_transaction_volume', False),
            ('vw_high_risk_customers', False),
            ('vw_abnormal_frequency', False)
        ])
        
        # Mock count queries
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 100
        
        mock_conn.execute.side_effect = [mock_result] + [mock_count_result] * 3
        mock_engine.connect.return_value.__enter__.return_value = mock_conn
        mock_create_engine.return_value = mock_engine
        
        refresher = ViewRefresher("postgresql://user:pass@localhost/db")
        views = refresher.list_analytics_views()
        
        assert len(views) == 3
        assert all(v['is_materialized'] is False for v in views)
        assert all(v['row_count'] == 100 for v in views)


class TestViewOptimizer:
    """Tests for ViewOptimizer component."""
    
    @patch('src.analytics.view_optimizer.create_engine')
    def test_init_success(self, mock_create_engine):
        """Test successful initialization."""
        mock_engine = MagicMock()
        mock_create_engine.return_value = mock_engine
        
        optimizer = ViewOptimizer("postgresql://user:pass@localhost/db")
        
        assert optimizer.engine is not None
        mock_create_engine.assert_called_once()
    
    @patch('src.analytics.view_optimizer.create_engine')
    def test_analyze_view_performance(self, mock_create_engine):
        """Test view performance analysis."""
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        
        # Mock count query
        mock_count_result = MagicMock()
        mock_count_result.scalar.return_value = 1000
        
        # Mock explain query
        mock_explain_result = MagicMock()
        mock_explain_result.scalar.return_value = {'Plan': {'Node Type': 'Seq Scan'}}
        
        mock_conn.execute.side_effect = [mock_count_result, mock_explain_result]
        mock_engine.connect.return_value.__enter__.return_value = mock_conn
        mock_create_engine.return_value = mock_engine
        
        optimizer = ViewOptimizer("postgresql://user:pass@localhost/db")
        analysis = optimizer.analyze_view_performance("vw_daily_transaction_volume")
        
        assert analysis['view_name'] == 'vw_daily_transaction_volume'
        assert analysis['row_count'] == 1000
        assert 'query_time_ms' in analysis
        assert 'recommendations' in analysis
    
    @patch('src.analytics.view_optimizer.create_engine')
    def test_create_additional_indexes_success(self, mock_create_engine):
        """Test successful creation of additional indexes."""
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        mock_conn.execute.return_value = None
        mock_conn.commit.return_value = None
        mock_engine.connect.return_value.__enter__.return_value = mock_conn
        mock_create_engine.return_value = mock_engine
        
        optimizer = ViewOptimizer("postgresql://user:pass@localhost/db")
        result = optimizer.create_additional_indexes()
        
        assert result['status'] == 'success'
        assert len(result['indexes_created']) > 0
        assert len(result['errors']) == 0
    
    @patch('src.analytics.view_optimizer.create_engine')
    def test_analyze_index_usage(self, mock_create_engine):
        """Test index usage analysis."""
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        
        mock_result = MagicMock()
        mock_result.__iter__.return_value = iter([
            ('public', 'fact_transactions', 'idx_fact_trans_customer', 1000, 5000, 4500, '128 kB'),
            ('public', 'dim_customer', 'idx_dim_customer_risk_current', 500, 2000, 1800, '64 kB')
        ])
        
        mock_conn.execute.return_value = mock_result
        mock_engine.connect.return_value.__enter__.return_value = mock_conn
        mock_create_engine.return_value = mock_engine
        
        optimizer = ViewOptimizer("postgresql://user:pass@localhost/db")
        usage_stats = optimizer.analyze_index_usage()
        
        assert len(usage_stats) == 2
        assert usage_stats[0]['index_name'] == 'idx_fact_trans_customer'
        assert usage_stats[0]['index_scans'] == 1000
    
    @patch('src.analytics.view_optimizer.create_engine')
    def test_get_table_statistics(self, mock_create_engine):
        """Test getting table statistics."""
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        
        # Mock table size query
        mock_result1 = MagicMock()
        mock_result1.fetchone.return_value = ('public', 'fact_transactions', '10 GB', '8 GB', '2 GB')
        
        # Mock row count query
        mock_result2 = MagicMock()
        mock_result2.fetchone.return_value = (1000000,)
        
        mock_conn.execute.side_effect = [mock_result1, mock_result2]
        mock_engine.connect.return_value.__enter__.return_value = mock_conn
        mock_create_engine.return_value = mock_engine
        
        optimizer = ViewOptimizer("postgresql://user:pass@localhost/db")
        stats = optimizer.get_table_statistics("fact_transactions")
        
        assert stats['table_name'] == 'fact_transactions'
        assert stats['total_size'] == '10 GB'
        assert stats['table_size'] == '8 GB'
        assert stats['index_size'] == '2 GB'
        assert stats['row_count_estimate'] == 1000000


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
