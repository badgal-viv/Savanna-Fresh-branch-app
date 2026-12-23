-- BRONZE: a raw copy of every source file, plus where it came from and when it was loaded.
-- Nothing is cleaned here, so any later step can be rerun from these tables.
CREATE SCHEMA bronze;

CREATE TABLE bronze.pos_sales  AS SELECT *, 'pos_sales.csv'  AS source_file, now() AS loaded_at FROM read_csv('{raw}/pos_sales.csv');
CREATE TABLE bronze.app_orders AS SELECT *, 'app_orders.csv' AS source_file, now() AS loaded_at FROM read_csv('{raw}/app_orders.csv');
CREATE TABLE bronze.inventory  AS SELECT *, now() AS loaded_at FROM read_csv('{raw}/inventory.csv');
CREATE TABLE bronze.spoilage   AS SELECT *, now() AS loaded_at FROM read_csv('{raw}/spoilage.csv');
CREATE TABLE bronze.logistics  AS SELECT *, now() AS loaded_at FROM read_csv('{raw}/logistics.csv');

-- reference data
CREATE TABLE bronze.branches  AS SELECT * FROM read_csv('{raw}/branches.csv');
CREATE TABLE bronze.products  AS SELECT * FROM read_csv('{raw}/products.csv');
CREATE TABLE bronze.customers AS SELECT * FROM read_csv('{raw}/customers.csv');
CREATE TABLE bronze.farmers   AS SELECT * FROM read_csv('{raw}/farmers.csv');
CREATE TABLE bronze.cold_room AS SELECT * FROM read_csv('{raw}/cold_room.csv');
