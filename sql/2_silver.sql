-- SILVER: one clean sales table from the till (POS) and the mobile app.
--   * till rows with no product go to quarantine instead of being dropped silently
--   * branch names typed at the till are matched ignoring case and spaces
--   * rows uploaded twice are removed with DISTINCT
CREATE SCHEMA silver;

CREATE TABLE silver.quarantine AS
SELECT line_id, sale_date, 'missing product_id' AS reason
FROM bronze.pos_sales
WHERE product_id IS NULL;

CREATE TABLE silver.sales AS
SELECT DISTINCT
    p.line_id, p.receipt_no AS receipt_order_no, p.sale_date, p.product_id, b.branch_id,
    'POS' AS channel, NULL AS customer_id, p.farmer_id,
    p.quantity, p.unit_price, p.gross_revenue, p.discount_amount, p.returns_amount, p.cogs
FROM bronze.pos_sales p
JOIN bronze.branches b ON lower(trim(p.branch_name)) = lower(b.branch_name)
WHERE p.product_id IS NOT NULL

UNION ALL

SELECT DISTINCT
    line_id, order_no, sale_date, product_id, branch_id,
    'Mobile app', customer_id, farmer_id,
    quantity, unit_price, gross_revenue, discount_amount, returns_amount, cogs
FROM bronze.app_orders;
