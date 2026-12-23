"""Build data/warehouse.duckdb: raw → bronze → silver → gold, then run 8 checks.

Writes to a temp file and swaps it in only when all checks pass.
"""
import os
from pathlib import Path

import duckdb

import generate_data

HERE = Path(__file__).parent
DB = HERE / "data" / "warehouse.duckdb"

# Each query has to return 0.
CHECKS = {
    "sales keys are unique":
        "SELECT count(*) - count(DISTINCT sales_line_key) FROM gold.fact_sales",
    "no sales line was dropped or doubled":
        "SELECT (SELECT count(*) FROM gold.fact_sales) - (SELECT count(*) FROM silver.sales)",
    "sales quantity matches stock records":
        "SELECT (SELECT sum(quantity) FROM gold.fact_sales) - (SELECT sum(sold_qty) FROM gold.fact_inventory_snapshot)",
    "stock balances every day":
        """SELECT count(*) FROM gold.fact_inventory_snapshot
           WHERE opening_qty + received_qty - sold_qty + adjustment_qty <> closing_qty""",
    "spoilage cost is counted once":
        """SELECT CAST(round((SELECT sum(spoilage_cost_allocated) FROM gold.fact_sales)
                           - (SELECT sum(spoilage_cost) FROM bronze.spoilage)) AS INT)""",
    "logistics cost is counted once":
        """SELECT CAST(round((SELECT sum(logistics_cost_allocated) FROM gold.fact_sales)
                           - (SELECT sum(logistics_cost) FROM bronze.logistics)) AS INT)""",
    "each farmer has one current row":
        """SELECT count(*) FROM (SELECT farmer_id FROM gold.dim_farmer
                                 GROUP BY farmer_id HAVING sum(CAST(current_flag AS INT)) <> 1)""",
    "spoilage rows all kept":
        "SELECT (SELECT count(*) FROM gold.fact_spoilage) - (SELECT count(*) FROM bronze.spoilage)",
}


def build(verbose=True):
    generate_data.main()
    tmp = DB.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)

    failed = []
    with duckdb.connect(str(tmp)) as con:
        for sql_file in sorted((HERE / "sql").glob("*.sql")):
            sql = sql_file.read_text(encoding="utf-8")
            con.execute(sql.replace("{raw}", generate_data.RAW.as_posix()))

        for name, check in CHECKS.items():
            passed = con.execute(check).fetchone()[0] == 0
            if verbose:
                print("PASS" if passed else "FAIL", name)
            if not passed:
                failed.append(name)

    if failed:
        raise RuntimeError("Not published. Failed checks: " + ", ".join(failed))
    os.replace(tmp, DB)


if __name__ == "__main__":
    build()
