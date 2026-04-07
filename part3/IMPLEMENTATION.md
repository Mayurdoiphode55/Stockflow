# Part 3 Implementation

## Section 1: Assumptions Made

- `company_id` is modeled as a UUID path parameter, consistent with the schema's UUID primary keys.
- Recent sales activity is derived from `inventory_log` entries with `reason = 'sale'` because inventory audit logs are available and sales/order tables were not specified.
- The low-stock threshold is stored per inventory row, so alerts are generated per product per warehouse.
- A product can have zero suppliers, and in that case the `supplier` field is returned as `null`.
- If a product has multiple suppliers, the endpoint returns the first supplier by stable ordering instead of aggregating multiple entries.
- `days_until_stockout` is calculated from the last 30 days of sales velocity: `current_stock / average_daily_sales_last_30_days`.
- `average_daily_sales_last_30_days` is computed as the absolute sum of sold quantity changes in `inventory_log` for the last 30 days, divided by 30.
- The endpoint returns all matching alerts in one response because the requested format does not require pagination and the expected alert volume is moderate.
- The query uses an inner join on recent sales activity so only inventory rows with at least one sale in the last 30 days are included.

## Section 2: Approach & Design Decisions

- I used a single JOIN query with subqueries to load inventory, product, warehouse, supplier, and recent sales data in one database round trip. This avoids N+1 queries and keeps response generation efficient.
- `days_until_stockout` is calculated only when `average_daily_sales_last_30_days` is greater than zero; otherwise it is returned as `null` to indicate no recent velocity data.
- The N+1 problem is avoided by using SQL-level aggregation for recent sales and a ranked supplier subquery to choose a single supplier per product, instead of querying suppliers separately for each inventory row.
- Pagination is not implemented because the endpoint contract expects a single alert list, and the design assumes the number of low-stock alerts per company remains manageable. If volume grows, the next step would be to add `limit`/`offset` query parameters and return `next_page` metadata.

## Section 3: Edge Cases Handled

| Edge Case | HTTP Status | Response Body |
| --- | --- | --- |
| Missing or invalid authentication | 401 | `{ "error": "Authentication required" }` |
| Invalid UUID format for company_id | 400 | `{ "error": "company_id must be a valid UUID" }` |
| Company does not exist | 404 | `{ "error": "Company not found" }` |
| User does not belong to company | 403 | `{ "error": "Forbidden: user does not belong to this company" }` |
| Company exists but has no warehouses or alerts | 200 | `{ "alerts": [], "total_alerts": 0 }` |
| Product has no supplier | 200 | `"supplier": null` in alert object |
| Average daily sales = 0 | 200 | `"days_until_stockout": null` |
| Database failure mid-request | 500 | `{ "error": "Internal server error while retrieving alerts" }` |

## Section 4: How to Test This Endpoint

### Happy path
```bash
curl -X GET \
  "http://localhost:5000/api/companies/9f1cfb4a-...-1234/alerts/low-stock" \
  -H "Authorization: Bearer <token>"
```

### Forbidden (user not in company)
```bash
curl -X GET \
  "http://localhost:5000/api/companies/9f1cfb4a-...-1234/alerts/low-stock" \
  -H "Authorization: Bearer <other-company-token>"
```

### Not found (company missing)
```bash
curl -X GET \
  "http://localhost:5000/api/companies/00000000-0000-0000-0000-000000000000/alerts/low-stock" \
  -H "Authorization: Bearer <token>"
```

### Bad request (invalid UUID)
```bash
curl -X GET \
  "http://localhost:5000/api/companies/invalid-id/alerts/low-stock" \
  -H "Authorization: Bearer <token>"
```

### Empty result case
```bash
curl -X GET \
  "http://localhost:5000/api/companies/9f1cfb4a-...-1234/alerts/low-stock" \
  -H "Authorization: Bearer <token>"
```
```

