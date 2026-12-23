-- GOLD: star schema (report §§ 3.1–3.4).
CREATE SCHEMA gold;

-- Dimensions ---------------------------------------------------------------

CREATE TABLE gold.dim_date AS
SELECT CAST(strftime(d, '%Y%m%d') AS INTEGER) AS date_key,
       CAST(d AS DATE) AS full_date,
       dayname(d) AS day_name, week(d) AS week, month(d) AS month, quarter(d) AS quarter, year(d) AS year
FROM (SELECT unnest(generate_series(TIMESTAMP '2026-01-01', TIMESTAMP '2026-12-31', INTERVAL 1 DAY)) AS d);

CREATE TABLE gold.dim_product AS
SELECT row_number() OVER (ORDER BY product_id) AS product_key,
       product_id AS source_product_id, product_name, category, unit_of_measure,
       perishable_flag = 1 AS perishable_flag, unit_cost
FROM bronze.products;

CREATE TABLE gold.dim_branch AS
SELECT row_number() OVER (ORDER BY branch_id) AS branch_key,
       branch_id AS source_branch_id, branch_name, county
FROM bronze.branches;

CREATE TABLE gold.dim_channel AS
SELECT * FROM (VALUES (1, 'POS'), (2, 'Mobile app')) t(channel_key, channel_name);

-- Till sales have no customer, so they point at key 0 instead of being dropped.
CREATE TABLE gold.dim_customer AS
SELECT 0 AS customer_key, 'UNKNOWN' AS source_customer_id, 'Unknown' AS customer_segment
UNION ALL
SELECT row_number() OVER (ORDER BY customer_id), customer_id, customer_segment
FROM bronze.customers;

-- SCD Type 2: every change to a farmer closes the old row and opens a new one,
-- so a sale always joins to the farmer details that were true on the sale date.
CREATE TABLE gold.dim_farmer AS
SELECT row_number() OVER (ORDER BY farmer_id, changed_on) AS farmer_key,
       farmer_id, farmer_name, location, certification_status, supplier_category,
       CAST(changed_on AS DATE) AS effective_from,
       COALESCE(CAST(lead(changed_on) OVER w AS DATE) - 1, DATE '9999-12-31') AS effective_to,
       lead(changed_on) OVER w IS NULL AS current_flag,
       row_number() OVER w AS version_number
FROM bronze.farmers
WINDOW w AS (PARTITION BY farmer_id ORDER BY changed_on);

-- Facts --------------------------------------------------------------------

CREATE TABLE gold.fact_spoilage AS
SELECT row_number() OVER (ORDER BY s.spoil_date, b.branch_key, p.product_key) AS spoilage_key,
       d.date_key, p.product_key, b.branch_key, f.farmer_key,
       s.spoiled_qty, s.spoilage_cost
FROM bronze.spoilage s
JOIN gold.dim_date d    ON d.full_date = s.spoil_date
JOIN gold.dim_product p ON p.source_product_id = s.product_id
JOIN gold.dim_branch b  ON b.source_branch_id = s.branch_id
JOIN gold.dim_farmer f  ON f.farmer_id = s.farmer_id AND s.spoil_date BETWEEN f.effective_from AND f.effective_to;

CREATE TABLE gold.fact_inventory_snapshot AS
SELECT row_number() OVER (ORDER BY i.stock_date, b.branch_key, p.product_key) AS inventory_snapshot_key,
       d.date_key, p.product_key, b.branch_key,
       i.opening_qty, i.received_qty, i.sold_qty, i.adjustment_qty, i.closing_qty, i.reorder_level
FROM bronze.inventory i
JOIN gold.dim_date d    ON d.full_date = i.stock_date
JOIN gold.dim_product p ON p.source_product_id = i.product_id
JOIN gold.dim_branch b  ON b.source_branch_id = i.branch_id;

-- Logistics and spoilage don't happen at the till, so they are shared out to sales lines:
-- logistics by quantity across the branch's sales that day, spoilage by quantity across
-- that product's sales in the branch that day. Each shilling is counted once (see pipeline.py).
CREATE TABLE gold.fact_sales AS
SELECT row_number() OVER (ORDER BY s.line_id) AS sales_line_key,
       d.date_key, p.product_key, b.branch_key, c.channel_key,
       COALESCE(cu.customer_key, 0) AS customer_key, f.farmer_key,
       s.receipt_order_no, s.quantity, s.unit_price,
       s.gross_revenue, s.discount_amount, s.returns_amount, s.cogs,
       l.logistics_cost * s.quantity
           / sum(s.quantity) OVER (PARTITION BY s.sale_date, s.branch_id) AS logistics_cost_allocated,
       COALESCE(sp.spoilage_cost, 0) * s.quantity
           / sum(s.quantity) OVER (PARTITION BY s.sale_date, s.branch_id, s.product_id) AS spoilage_cost_allocated
FROM silver.sales s
JOIN gold.dim_date d          ON d.full_date = s.sale_date
JOIN gold.dim_product p       ON p.source_product_id = s.product_id
JOIN gold.dim_branch b        ON b.source_branch_id = s.branch_id
JOIN gold.dim_channel c       ON c.channel_name = s.channel
LEFT JOIN gold.dim_customer cu ON cu.source_customer_id = s.customer_id
JOIN gold.dim_farmer f        ON f.farmer_id = s.farmer_id AND s.sale_date BETWEEN f.effective_from AND f.effective_to
JOIN bronze.logistics l       ON l.trip_date = s.sale_date AND l.branch_id = s.branch_id
LEFT JOIN bronze.spoilage sp  ON sp.spoil_date = s.sale_date AND sp.branch_id = s.branch_id AND sp.product_id = s.product_id;

-- Marts --------------------------------------------------------------------

-- Stock and spoilage at the same grain (product, branch, day), valued at cost.
CREATE VIEW gold.mart_stock AS
SELECT i.date_key, i.product_key, i.branch_key,
       i.received_qty, i.sold_qty, i.closing_qty,
       i.received_qty * p.unit_cost AS received_cost,
       COALESCE(s.spoiled_qty, 0) AS spoiled_qty,
       COALESCE(s.spoilage_cost, 0) AS spoilage_cost,
       p.perishable_flag
FROM gold.fact_inventory_snapshot i
JOIN gold.dim_product p USING (product_key)
LEFT JOIN gold.fact_spoilage s
       ON s.date_key = i.date_key AND s.product_key = i.product_key AND s.branch_key = i.branch_key;

CREATE TABLE gold.cold_room AS
SELECT c.reading_time, b.branch_key, c.temp_c
FROM bronze.cold_room c
JOIN gold.dim_branch b ON b.source_branch_id = c.branch_id;
