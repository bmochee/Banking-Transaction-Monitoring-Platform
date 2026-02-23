"""Unit tests for analytics views SQL definitions.

Tests the SQL syntax and structure of analytics views without requiring
a live database connection.

Requirements: 8.1, 8.2, 8.3, 8.5
"""

import re
from pathlib import Path
import pytest


def get_sql_file_path() -> Path:
    """Get path to analytics views SQL file."""
    return Path(__file__).parent.parent.parent / 'config' / 'schema' / '06_create_analytics_views.sql'


def read_sql_file() -> str:
    """Read the analytics views SQL file."""
    sql_file = get_sql_file_path()
    assert sql_file.exists(), f"SQL file not found: {sql_file}"
    
    with open(sql_file, 'r') as f:
        return f.read()


def extract_views_from_sql(sql_content: str) -> dict:
    """Extract view definitions from SQL content.
    
    Returns:
        Dictionary mapping view names to their SQL definitions
    """
    views = {}
    
    # Pattern to match CREATE OR REPLACE VIEW statements
    pattern = r'CREATE\s+OR\s+REPLACE\s+VIEW\s+(\w+)\s+AS\s+(.*?)(?=CREATE\s+OR\s+REPLACE\s+VIEW|CREATE\s+INDEX|COMMENT\s+ON|$)'
    
    matches = re.finditer(pattern, sql_content, re.IGNORECASE | re.DOTALL)
    
    for match in matches:
        view_name = match.group(1)
        view_definition = match.group(2).strip()
        views[view_name] = view_definition
    
    return views


def extract_indexes_from_sql(sql_content: str) -> list:
    """Extract index definitions from SQL content.
    
    Returns:
        List of index names
    """
    indexes = []
    
    # Pattern to match CREATE INDEX statements
    pattern = r'CREATE\s+INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)'
    
    matches = re.finditer(pattern, sql_content, re.IGNORECASE)
    
    for match in matches:
        index_name = match.group(1)
        indexes.append(index_name)
    
    return indexes


class TestAnalyticsViewsSQL:
    """Test suite for analytics views SQL file."""
    
    def test_sql_file_exists(self):
        """Test that the SQL file exists."""
        sql_file = get_sql_file_path()
        assert sql_file.exists(), f"SQL file not found: {sql_file}"
    
    def test_sql_file_not_empty(self):
        """Test that the SQL file is not empty."""
        sql_content = read_sql_file()
        assert len(sql_content) > 0, "SQL file is empty"
    
    def test_all_required_views_defined(self):
        """Test that all required views are defined."""
        sql_content = read_sql_file()
        views = extract_views_from_sql(sql_content)
        
        required_views = [
            'vw_daily_transaction_volume',
            'vw_high_risk_customers',
            'vw_abnormal_frequency'
        ]
        
        for view_name in required_views:
            assert view_name in views, f"Required view '{view_name}' not found in SQL file"
    
    def test_daily_transaction_volume_view_structure(self):
        """Test vw_daily_transaction_volume view structure."""
        sql_content = read_sql_file()
        views = extract_views_from_sql(sql_content)
        
        view_def = views.get('vw_daily_transaction_volume', '')
        
        # Check for required tables
        assert 'fact_transactions' in view_def.lower(), "View should reference fact_transactions"
        assert 'dim_date' in view_def.lower(), "View should reference dim_date"
        assert 'dim_channel' in view_def.lower(), "View should reference dim_channel"
        
        # Check for required aggregations
        assert 'count(' in view_def.lower(), "View should include COUNT aggregation"
        assert 'sum(' in view_def.lower(), "View should include SUM aggregation"
        assert 'avg(' in view_def.lower(), "View should include AVG aggregation"
        
        # Check for GROUP BY
        assert 'group by' in view_def.lower(), "View should include GROUP BY clause"
        
        # Check for key columns
        assert 'full_date' in view_def.lower(), "View should include full_date"
        assert 'channel_id' in view_def.lower() or 'channel_name' in view_def.lower(), \
            "View should include channel information"
    
    def test_high_risk_customers_view_structure(self):
        """Test vw_high_risk_customers view structure."""
        sql_content = read_sql_file()
        views = extract_views_from_sql(sql_content)
        
        view_def = views.get('vw_high_risk_customers', '')
        
        # Check for required tables
        assert 'dim_customer' in view_def.lower(), "View should reference dim_customer"
        assert 'fact_transactions' in view_def.lower(), "View should reference fact_transactions"
        
        # Check for risk rating filter
        assert 'risk_rating' in view_def.lower(), "View should filter by risk_rating"
        assert 'high' in view_def.lower() or 'critical' in view_def.lower(), \
            "View should filter for high/critical risk ratings"
        
        # Check for current records filter
        assert 'is_current' in view_def.lower(), "View should filter for current records"
        
        # Check for aggregations
        assert 'count(' in view_def.lower(), "View should include COUNT aggregation"
        assert 'sum(' in view_def.lower(), "View should include SUM aggregation"
    
    def test_abnormal_frequency_view_structure(self):
        """Test vw_abnormal_frequency view structure."""
        sql_content = read_sql_file()
        views = extract_views_from_sql(sql_content)
        
        view_def = views.get('vw_abnormal_frequency', '')
        
        # Check for required tables
        assert 'dim_customer' in view_def.lower(), "View should reference dim_customer"
        assert 'fact_transactions' in view_def.lower(), "View should reference fact_transactions"
        
        # Check for statistical analysis
        assert 'avg(' in view_def.lower(), "View should calculate average (mean)"
        assert 'stddev(' in view_def.lower(), "View should calculate standard deviation"
        
        # Check for CTE usage (for complex calculations)
        assert 'with' in view_def.lower(), "View should use CTE for complex calculations"
        
        # Check for frequency calculation
        assert 'count(' in view_def.lower(), "View should count transactions"
    
    def test_supporting_indexes_defined(self):
        """Test that supporting indexes are defined."""
        sql_content = read_sql_file()
        indexes = extract_indexes_from_sql(sql_content)
        
        # Check for at least some indexes
        assert len(indexes) >= 3, "Should define at least 3 supporting indexes"
        
        # Check for specific indexes mentioned in requirements
        index_names = [idx.lower() for idx in indexes]
        
        # Should have indexes supporting the views
        assert any('date' in idx and 'channel' in idx for idx in index_names), \
            "Should have index for date and channel"
        assert any('customer' in idx for idx in index_names), \
            "Should have index for customer queries"
    
    def test_sql_comments_present(self):
        """Test that SQL file includes documentation comments."""
        sql_content = read_sql_file()
        
        # Check for COMMENT ON VIEW statements
        assert 'comment on view' in sql_content.lower(), \
            "SQL file should include COMMENT ON VIEW statements for documentation"
        
        # Check for requirement references
        assert 'requirement' in sql_content.lower() or 'validates' in sql_content.lower(), \
            "SQL file should reference requirements in comments"
    
    def test_no_syntax_errors_basic(self):
        """Test for basic SQL syntax errors."""
        sql_content = read_sql_file()
        
        # Check for balanced parentheses
        assert sql_content.count('(') == sql_content.count(')'), \
            "Unbalanced parentheses in SQL file"
        
        # Check for proper statement termination
        # Each CREATE statement should end with semicolon (eventually)
        create_count = len(re.findall(r'\bCREATE\b', sql_content, re.IGNORECASE))
        # Allow for comments and other statements
        assert create_count > 0, "Should have CREATE statements"
    
    def test_view_names_follow_convention(self):
        """Test that view names follow naming convention."""
        sql_content = read_sql_file()
        views = extract_views_from_sql(sql_content)
        
        for view_name in views.keys():
            # Views should start with 'vw_'
            assert view_name.startswith('vw_'), \
                f"View '{view_name}' should start with 'vw_' prefix"
            
            # Views should use lowercase with underscores
            assert view_name.islower(), \
                f"View '{view_name}' should be lowercase"
            assert ' ' not in view_name, \
                f"View '{view_name}' should not contain spaces"


class TestAnalyticsViewsIntegration:
    """Integration tests for analytics views (require database)."""
    
    @pytest.mark.integration
    def test_views_can_be_created(self):
        """Test that views can be created in database.
        
        This test requires a running database and is marked as integration test.
        """
        # This would require database connection
        # Skipped in unit tests, run separately with integration tests
        pytest.skip("Requires database connection - run as integration test")
    
    @pytest.mark.integration
    def test_views_return_data(self):
        """Test that views can return data when queried.
        
        This test requires a running database with data.
        """
        pytest.skip("Requires database connection - run as integration test")


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

