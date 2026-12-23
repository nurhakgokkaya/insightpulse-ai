import pytest

from app.services.sql_guard import validate_read_only_sql

TABLE = "ds_a1b2c3d4e5f6"


def test_allows_safe_select_and_adds_limit():
    sql = f'SELECT "kategori", SUM("gelir_tl") AS total FROM "{TABLE}" GROUP BY "kategori"'
    safe = validate_read_only_sql(sql, TABLE, max_limit=50)
    assert safe.endswith("LIMIT 50")


def test_allows_cte_query():
    sql = (
        f'WITH monthly AS (SELECT SUBSTR("tarih", 1, 7) AS m, "gelir_tl" FROM "{TABLE}") '
        'SELECT m, SUM("gelir_tl") FROM monthly GROUP BY m LIMIT 12'
    )
    safe = validate_read_only_sql(sql, TABLE)
    assert "LIMIT 12" in safe


def test_allows_markdown_fences_and_trailing_semicolon():
    sql = f'```sql\nSELECT * FROM "{TABLE}" LIMIT 10;\n```'
    safe = validate_read_only_sql(sql, TABLE)
    assert safe == f'SELECT * FROM "{TABLE}" LIMIT 10'


@pytest.mark.parametrize(
    "bad_sql",
    [
        f'DROP TABLE "{TABLE}"',
        f'DELETE FROM "{TABLE}"',
        f'UPDATE "{TABLE}" SET x = 1',
        f'INSERT INTO "{TABLE}" VALUES (1)',
        f'SELECT * FROM "{TABLE}"; DROP TABLE datasets',
        f'SELECT * FROM "{TABLE}" -- comment',
        f'SELECT * FROM "{TABLE}" /* block comment */',
        "SELECT name FROM sqlite_master",
        "SELECT * FROM datasets",
        "SELECT * FROM analyses",
        f'SELECT * FROM "{TABLE}" UNION SELECT * FROM "{TABLE}"',
        "PRAGMA table_info(datasets)",
        f'SELECT * FROM "{TABLE}" JOIN other_table ON 1=1',
    ],
)
def test_blocks_unsafe_sql(bad_sql: str):
    with pytest.raises(ValueError):
        validate_read_only_sql(bad_sql, TABLE)
