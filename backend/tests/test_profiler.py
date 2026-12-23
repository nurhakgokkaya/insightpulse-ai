from io import BytesIO

from openpyxl import Workbook

from app.services.profiler import (
    infer_schema_and_coerce,
    parse_csv_bytes,
    parse_xlsx_bytes,
    sanitize_column_name,
)


def test_sanitize_column_name_turkish_and_uniqueness():
    used: set[str] = set()
    assert sanitize_column_name("Bölge Adı", used, 1) == "bolge_adi"
    assert sanitize_column_name("Bölge Adı", used, 2) == "bolge_adi_2"
    assert sanitize_column_name("İşlem %", used, 3) == "islem"
    assert sanitize_column_name("123", used, 4).startswith("col_4")


def test_parse_turkish_semicolon_csv():
    raw = "Tarih;Bölge;Gelir TL\n2026-01-15;Marmara;1.250,50\n2026-02-10;Ege;980,00\n".encode("utf-8")
    headers, rows = parse_csv_bytes(raw)
    assert headers == ["Tarih", "Bölge", "Gelir TL"]
    assert len(rows) == 2

    schema, coerced, profile = infer_schema_and_coerce(headers, rows)
    assert [c["col_type"] for c in schema] == ["date", "text", "float"]
    assert coerced[0]["gelir_tl"] == 1250.5
    assert profile["quality_score"] == 100.0


def test_parse_xlsx_workbook():
    wb = Workbook()
    ws = wb.active
    ws.append(["Region", "Orders", "Revenue"])
    ws.append(["EMEA", 40, 12000.5])
    ws.append(["APAC", 25, 8400.0])
    buf = BytesIO()
    wb.save(buf)

    headers, rows = parse_xlsx_bytes(buf.getvalue())
    assert headers == ["Region", "Orders", "Revenue"]
    assert len(rows) == 2

    schema, coerced, _ = infer_schema_and_coerce(headers, rows)
    assert [c["col_type"] for c in schema] == ["text", "integer", "float"]
    assert coerced[1]["orders"] == 25
