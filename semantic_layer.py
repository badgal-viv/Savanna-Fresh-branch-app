"""Semantic layer – turns metric names into parameterised SQL.

Formulas live in semantic/metrics.yml.  Every query gets the persona's branch
filter, so a branch manager can only see their own branch no matter what the
screen requests.
"""
from pathlib import Path

import duckdb
import yaml

HERE = Path(__file__).parent
DB = HERE / "data" / "warehouse.duckdb"
COLD_ROOM_MAX_C = 8

with open(HERE / "semantic" / "metrics.yml", encoding="utf-8") as f:
    SPEC = yaml.safe_load(f)
METRICS = SPEC["metrics"]
DIMENSIONS = SPEC["dimensions"]
PERSONAS = SPEC["personas"]  # persona -> the one branch they may see, or None for all


def run(sql, params=()):
    with duckdb.connect(str(DB), read_only=True) as con:
        return con.execute(sql, list(params)).df()


def compile_sql(names, persona, start, end, by=(), branch=None, product=None):
    names = [names] if isinstance(names, str) else list(names)
    models = {METRICS[n]["model"] for n in names}
    filters = {METRICS[n].get("where") for n in names}
    if len(models) > 1 or len(filters) > 1:
        raise ValueError("Metrics in one query must share a model and filter")

    own_branch = PERSONAS[persona]  # KeyError on unknown role → fail closed

    where = ["d.full_date BETWEEN ? AND ?"]
    params = [str(start), str(end)]
    metric_filter = filters.pop()
    if metric_filter:
        where.append(metric_filter)

    # row-level access: branch managers always get their own branch filter
    if own_branch:
        where.append("b.branch_name = ?")
        params.append(own_branch)
    if branch and branch != own_branch:
        where.append("b.branch_name = ?")
        params.append(branch)
    if product:
        where.append("p.product_name = ?")
        params.append(product)

    columns = [f"{DIMENSIONS[dim]} AS {dim}" for dim in by] + [f"{METRICS[n]['sql']} AS {n}" for n in names]
    sql = (
        "SELECT " + ",\n       ".join(columns)
        + f"\nFROM {models.pop()} f"
        + "\nJOIN gold.dim_date d USING (date_key)"
        + "\nJOIN gold.dim_branch b USING (branch_key)"
        + "\nJOIN gold.dim_product p USING (product_key)"
        + "\nWHERE " + "\n  AND ".join(where)
    )
    if by:
        sql += "\nGROUP BY " + ", ".join(DIMENSIONS[dim] for dim in by) + "\nORDER BY 1"
    return sql, params


def query(names, persona, start, end, by=(), branch=None, product=None):
    return run(*compile_sql(names, persona, start, end, by, branch, product))


def sql_for_display(sql, params):
    """Fill ? placeholders for display only – never execute the result."""
    for v in params:
        sql = sql.replace("?", "'" + str(v).replace("'", "''") + "'", 1)
    return sql


def data_dates():
    """(first_day, last_day, latest_cold_room_reading) from the warehouse."""
    first, last, as_of = run("""
        SELECT min(d.full_date), max(d.full_date), (SELECT max(reading_time) FROM gold.cold_room)
        FROM gold.fact_inventory_snapshot JOIN gold.dim_date d USING (date_key)
    """).iloc[0]
    return first.date(), last.date(), as_of


def cold_rooms(persona):
    """Latest reading per cold room, warmest first. Respects row access."""
    own_branch = PERSONAS[persona]
    return run("""
        WITH readings AS (
            SELECT b.branch_name, c.reading_time, c.temp_c,
                   max(CASE WHEN c.temp_c <= ? THEN c.reading_time END) OVER room AS last_ok,
                   max(c.reading_time) OVER room AS latest
            FROM gold.cold_room c JOIN gold.dim_branch b USING (branch_key)
            WINDOW room AS (PARTITION BY c.branch_key)
        )
        SELECT branch_name, temp_c, latest, date_diff('minute', last_ok, latest) AS minutes_above
        FROM readings
        WHERE reading_time = latest AND (? IS NULL OR branch_name = ?)
        ORDER BY temp_c DESC
    """, [COLD_ROOM_MAX_C, own_branch, own_branch])


def closing_stock(persona, branch, product):
    """Units on hand at close of the last trading day."""
    own_branch = PERSONAS[persona]
    if own_branch and branch != own_branch:
        raise PermissionError("Not your branch")
    result = run("""
        SELECT i.closing_qty
        FROM gold.fact_inventory_snapshot i
        JOIN gold.dim_branch b USING (branch_key)
        JOIN gold.dim_product p USING (product_key)
        WHERE b.branch_name = ? AND p.product_name = ?
        ORDER BY i.date_key DESC
        LIMIT 1
    """, [branch, product])
    return int(result.iloc[0, 0])
