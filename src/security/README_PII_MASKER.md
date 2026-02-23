# PII Masker

The PII Masker component provides comprehensive masking capabilities for personally identifiable information (PII) in the Banking Transaction Monitoring Platform. It enables secure data sharing for analytics, non-production environments, and third-party integrations while protecting sensitive customer information.

## Features

- **Email Masking**: Shows only first character and domain (e.g., `j***@example.com`)
- **Phone Masking**: Shows only last 4 digits (e.g., `***-***-4567`)
- **Account Number Masking**: Shows only last 4 digits (e.g., `******7890`)
- **Name Masking**: Shows only first character of each name part (e.g., `J*** D***`)
- **DataFrame Masking**: Apply masking to multiple columns at once
- **SQL View Generation**: Generate SQL for database-level masked views
- **Null Handling**: Preserves null values during masking
- **Format Preservation**: Maintains original formatting (dashes, dots, spaces)

## Requirements

Validates:
- **Requirement 13.4**: Mask PII in analytics views and non-production environments
- **Requirement 13.8**: Provide mechanisms to anonymize or pseudonymize customer data for analytics

## Usage

### Basic Masking

```python
from src.security.pii_masker import PIIMasker

masker = PIIMasker()

# Mask individual values
masked_email = masker.mask_email("john.doe@example.com")
# Result: "j***@example.com"

masked_phone = masker.mask_phone("555-123-4567")
# Result: "***-***-4567"

masked_account = masker.mask_account_number("1234567890")
# Result: "******7890"

masked_name = masker.mask_name("John Doe")
# Result: "J*** D***"
```

### DataFrame Masking

```python
import pandas as pd
from src.security.pii_masker import PIIMasker

masker = PIIMasker()

# Create DataFrame with PII
df = pd.DataFrame({
    'customer_id': ['C001', 'C002'],
    'full_name': ['John Doe', 'Jane Smith'],
    'email': ['john@example.com', 'jane@test.org'],
    'phone': ['555-123-4567', '555-987-6543'],
    'account_number': ['1234567890', '9876543210']
})

# Apply masking to multiple columns
masked_df = masker.apply_masking(df, {
    'full_name': 'name',
    'email': 'email',
    'phone': 'phone',
    'account_number': 'account'
})

# Result: All PII fields are masked, customer_id remains unchanged
```

### Role-Based Masking

Different user roles may require different levels of masking:

```python
# Analyst view - mask all PII
analyst_view = masker.apply_masking(df, {
    'full_name': 'name',
    'email': 'email',
    'phone': 'phone',
    'account_number': 'account'
})

# Auditor view - mask only contact info, keep names
auditor_view = masker.apply_masking(df, {
    'email': 'email',
    'phone': 'phone',
    'account_number': 'account'
})
```

### SQL Masked View Generation

Generate SQL to create masked views in the database:

```python
sql = masker.create_masked_view_sql(
    source_table='dim_customer',
    view_name='vw_customers_masked',
    pii_columns={
        'full_name': 'name',
        'email': 'email',
        'phone': 'phone'
    },
    additional_columns=['customer_id', 'risk_rating', 'income_bracket']
)

# Execute the SQL to create the view
# connection.execute(sql)
```

## Masking Types

The `apply_masking()` method supports the following masking types:

- `'email'`: Masks email addresses
- `'phone'`: Masks phone numbers
- `'account'`: Masks account numbers
- `'name'`: Masks person names

## Database Views

Pre-configured masked views are available in `config/schema/05_create_masked_views.sql`:

- `vw_customers_masked`: Masked customer dimension
- `vw_accounts_masked`: Masked account dimension
- `vw_transactions_masked`: Masked transaction fact (with rounded amounts and approximate locations)
- `vw_customers_anonymized`: Fully anonymized customer data (no PII, only demographic segments)
- `vw_high_risk_customers_masked`: High-risk customer summary with masked PII

## Examples

See `examples/pii_masking_demo.py` for a comprehensive demonstration of PII masking capabilities.

Run the demo:
```bash
python examples/pii_masking_demo.py
```

## Testing

### Unit Tests
```bash
pytest tests/unit/test_pii_masker.py -v
```

### Integration Tests
```bash
pytest tests/integration/test_pii_masker_integration.py -v
```

## Design Considerations

### Masking Strategy

The masking approach balances privacy protection with data utility:

1. **Partial Masking**: Shows enough information to identify record type (email vs phone) while hiding sensitive details
2. **Format Preservation**: Maintains original formatting to preserve data structure for analytics
3. **Null Handling**: Preserves null values to maintain data quality metrics
4. **Reversibility**: Masking is one-way and cannot be reversed without access to original data

### Performance

- Masking operations are vectorized using pandas for efficient processing
- Large datasets (1000+ records) are handled efficiently
- In-place masking option available to reduce memory usage

### Security

- Masked data should still be treated as sensitive
- Masking is not encryption - it's for display/analytics purposes
- Original data remains in secure storage with access controls
- Audit logging should track access to both masked and unmasked data

## Integration with Platform

The PII Masker integrates with:

- **Analytics Layer**: Provides masked views for analysts
- **API Layer**: Masks data in API responses based on user roles
- **Export Functions**: Anonymizes data for third-party sharing
- **Access Control**: Works with RBAC to enforce masking policies
- **Audit Logger**: Logs when masked vs unmasked data is accessed

## Best Practices

1. **Always mask PII** in non-production environments
2. **Use appropriate masking levels** based on user roles and use cases
3. **Test masked data** to ensure analytics still work correctly
4. **Document masking policies** for compliance and auditing
5. **Combine with encryption** for data at rest
6. **Log access** to both masked and unmasked data
7. **Review masking rules** regularly to ensure they meet privacy requirements

## Compliance

The PII Masker helps meet regulatory requirements:

- **GDPR**: Supports data minimization and pseudonymization
- **CCPA**: Enables de-identification for analytics
- **PCI DSS**: Masks account numbers in non-production environments
- **Banking Regulations**: Protects customer PII in analytics and reporting

## Future Enhancements

Potential improvements for future versions:

- Configurable masking patterns (e.g., show last N digits)
- Support for additional PII types (SSN, credit cards, addresses)
- Tokenization for reversible masking
- Integration with key management systems
- Automated masking based on column names or data types
- Performance optimization for very large datasets
