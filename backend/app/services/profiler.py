"""CSV/Excel parser, Turkish-safe identifier sanitizer, schema profiler, and SQL loader."""

from collections import Counter
import csv
from datetime import date, datetime
from io import BytesIO, StringIO
import re
from uuid import uuid4

from openpyxl import load_workbook
from sqlalchemy import text
from sqlalchemy.engine import Engine

_TR_ASCII = str.maketrans(
    {
        "ç": "c",
        "Ç": "c",
        "ğ": "g",
        "Ğ": "g",
        "ı": "i",
        "İ": "i",
        "I": "i",
        "ö": "o",
        "Ö": "o",
        "ş": "s",
        "Ş": "s",
        "ü": "u",
        "Ü": "u",
    }
)

_SAFE_TABLE_RE = re.compile(r"^ds_[0-9a-f]{12}$")
_SAFE_COL_RE = re.compile(r"^[a-z][a-z0-9_]{0,48}$")
_ISO_DATE_RE = re.compile(r"^(\d{4})[-/](\d{2})[-/](\d{2})(?:[ T].*)?$")
_DMY_DATE_RE = re.compile(r"^(\d{2})[./-](\d{2})[./-](\d{4})$")
_INT_RE = re.compile(r"^-?\d+$")
_FLOAT_RE = re.compile(r"^-?\d+(?:\.\d+)?$")


def generate_table_name() -> str:
    return f"ds_{uuid4().hex[:12]}"


def sanitize_column_name(raw: str, used: set[str], fallback_idx: int) -> str:
    """Convert arbitrary header text (including Turkish) into a safe ASCII SQL identifier."""
    base = (raw or "").strip().translate(_TR_ASCII).lower()
    base = re.sub(r"[^a-z0-9]+", "_", base).strip("_")
    if not base or not base[0].isalpha():
        base = f"col_{fallback_idx}_{base}".strip("_")
    base = base[:44]
    candidate = base
    suffix = 2
    while candidate in used:
        candidate = f"{base[:40]}_{suffix}"
        suffix += 1
    used.add(candidate)
    return candidate


def _decode_csv_text(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "cp1254", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def parse_csv_bytes(data: bytes) -> tuple[list[str], list[list[object]]]:
    """Parse CSV bytes with automatic delimiter detection (',' ';' '\\t')."""
    text_data = _decode_csv_text(data)
    sample = text_data[:4096]
    delimiter = ","
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        delimiter = dialect.delimiter
    except csv.Error:
        first_line = sample.splitlines()[0] if sample.splitlines() else ""
        if first_line.count(";") > first_line.count(","):
            delimiter = ";"
        elif first_line.count("\t") > first_line.count(","):
            delimiter = "\t"

    reader = csv.reader(StringIO(text_data), delimiter=delimiter)
    all_rows = [row for row in reader if any(cell.strip() for cell in row)]
    if len(all_rows) < 2:
        raise ValueError("CSV file must include a header row and at least one data row.")
    headers = [h.strip() or f"column_{i+1}" for i, h in enumerate(all_rows[0])]
    width = len(headers)
    rows: list[list[object]] = []
    for raw in all_rows[1:]:
        padded = list(raw[:width]) + [""] * max(0, width - len(raw))
        rows.append(padded)
    return headers, rows


def parse_xlsx_bytes(data: bytes) -> tuple[list[str], list[list[object]]]:
    """Parse the first worksheet of an .xlsx workbook via openpyxl."""
    wb = load_workbook(BytesIO(data), read_only=True, data_only=True)
    try:
        ws = wb.active
        if ws is None:
            raise ValueError("Excel workbook contains no active sheet.")
        raw_iter = ws.iter_rows(values_only=True)
        first = next(raw_iter, None)
        if not first:
            raise ValueError("Excel sheet is empty.")
        headers = [str(cell).strip() if cell is not None and str(cell).strip() else f"column_{i+1}" for i, cell in enumerate(first)]
        width = len(headers)
        rows: list[list[object]] = []
        for raw in raw_iter:
            if not any(cell is not None and str(cell).strip() != "" for cell in raw):
                continue
            padded = list(raw[:width]) + [None] * max(0, width - len(raw))
            rows.append(padded)
        if not rows:
            raise ValueError("Excel sheet has headers but no data rows.")
        return headers, rows
    finally:
        wb.close()


def _parse_numeric_str(val: str) -> str:
    cleaned = val.strip().replace("₺", "").replace("$", "").replace("€", "").replace("%", "").replace(" ", "")
    # Handle European decimal format (e.g. 1.250,50 or 12,5) when unambiguous.
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned and cleaned.count(",") == 1:
        cleaned = cleaned.replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", "")
    return cleaned


def _normalize_date(val: object) -> str | None:
    if isinstance(val, (datetime, date)):
        return val.strftime("%Y-%m-%d")
    s = str(val).strip()
    m_iso = _ISO_DATE_RE.match(s)
    if m_iso:
        return f"{m_iso.group(1)}-{m_iso.group(2)}-{m_iso.group(3)}"
    m_dmy = _DMY_DATE_RE.match(s)
    if m_dmy:
        return f"{m_dmy.group(3)}-{m_dmy.group(2)}-{m_dmy.group(1)}"
    return None


def _is_empty(val: object) -> bool:
    return val is None or (isinstance(val, str) and val.strip() == "")


def infer_schema_and_coerce(
    headers: list[str],
    raw_rows: list[list[object]],
    max_rows: int = 5000,
) -> tuple[list[dict], list[dict], dict]:
    """Infer column types, coerce row values, and build statistical profile."""
    rows = raw_rows[:max_rows]
    used_names: set[str] = set()
    col_names = [sanitize_column_name(h, used_names, i + 1) for i, h in enumerate(headers)]

    schema: list[dict] = []
    coerced_columns: list[list[object]] = []
    profiles: list[dict] = []
    total_cells = max(1, len(rows) * len(col_names))
    total_nulls = 0

    for col_idx, (col_name, label) in enumerate(zip(col_names, headers)):
        raw_vals = [row[col_idx] for row in rows]
        non_empty = [v for v in raw_vals if not _is_empty(v)]

        col_type = "text"
        if non_empty:
            int_hits = 0
            float_hits = 0
            date_hits = 0
            for v in non_empty:
                if isinstance(v, bool):
                    continue
                if isinstance(v, int):
                    int_hits += 1
                    float_hits += 1
                    continue
                if isinstance(v, float):
                    if v.is_integer():
                        int_hits += 1
                    float_hits += 1
                    continue
                if _normalize_date(v) is not None:
                    date_hits += 1
                    continue
                num_s = _parse_numeric_str(str(v))
                if _INT_RE.match(num_s):
                    int_hits += 1
                    float_hits += 1
                elif _FLOAT_RE.match(num_s):
                    float_hits += 1

            threshold = max(1, int(len(non_empty) * 0.85))
            if date_hits >= threshold:
                col_type = "date"
            elif int_hits >= threshold and int_hits == float_hits:
                col_type = "integer"
            elif float_hits >= threshold:
                col_type = "float"

        coerced_vals: list[object] = []
        null_count = 0
        for v in raw_vals:
            if _is_empty(v):
                coerced_vals.append(None)
                null_count += 1
                continue
            if col_type == "integer":
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    coerced_vals.append(int(round(v)))
                else:
                    try:
                        coerced_vals.append(int(round(float(_parse_numeric_str(str(v))))))
                    except ValueError:
                        coerced_vals.append(None)
                        null_count += 1
            elif col_type == "float":
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    coerced_vals.append(round(float(v), 4))
                else:
                    try:
                        coerced_vals.append(round(float(_parse_numeric_str(str(v))), 4))
                    except ValueError:
                        coerced_vals.append(None)
                        null_count += 1
            elif col_type == "date":
                norm = _normalize_date(v)
                if norm:
                    coerced_vals.append(norm)
                else:
                    coerced_vals.append(None)
                    null_count += 1
            else:
                coerced_vals.append(str(v).strip())

        total_nulls += null_count
        present = [v for v in coerced_vals if v is not None]
        completeness = round((len(present) / max(1, len(raw_vals))) * 100.0, 1)
        distinct_count = len(set(present))

        col_profile: dict = {
            "name": col_name,
            "label": label,
            "col_type": col_type,
            "null_count": null_count,
            "completeness_pct": completeness,
            "distinct_count": distinct_count,
            "min_value": None,
            "max_value": None,
            "avg_value": None,
            "sum_value": None,
            "top_values": [],
        }
        if col_type in ("integer", "float") and present:
            nums = [float(x) for x in present]
            col_profile["min_value"] = round(min(nums), 2)
            col_profile["max_value"] = round(max(nums), 2)
            col_profile["avg_value"] = round(sum(nums) / len(nums), 2)
            col_profile["sum_value"] = round(sum(nums), 2)
        elif col_type == "date" and present:
            col_profile["min_value"] = min(str(x) for x in present)
            col_profile["max_value"] = max(str(x) for x in present)
        elif col_type == "text" and present:
            counts = Counter(str(x) for x in present).most_common(5)
            col_profile["top_values"] = [{"value": val, "count": cnt} for val, cnt in counts]

        schema.append({"name": col_name, "label": label, "col_type": col_type})
        coerced_columns.append(coerced_vals)
        profiles.append(col_profile)

    coerced_rows: list[dict] = []
    for row_idx in range(len(rows)):
        coerced_rows.append({col_names[c]: coerced_columns[c][row_idx] for c in range(len(col_names))})

    quality_score = round((1.0 - (total_nulls / total_cells)) * 100.0, 1)
    suggested_questions = _build_suggested_questions(schema)

    profile_json = {
        "quality_score": quality_score,
        "columns": profiles,
        "suggested_questions": suggested_questions,
    }
    return schema, coerced_rows, profile_json


def _build_suggested_questions(schema: list[dict]) -> dict[str, list[str]]:
    numeric_cols = [c for c in schema if c["col_type"] in ("integer", "float")]
    text_cols = [c for c in schema if c["col_type"] == "text"]
    date_cols = [c for c in schema if c["col_type"] == "date"]

    metric = numeric_cols[0]["label"] if numeric_cols else "kayıt sayısı"
    metric2 = numeric_cols[1]["label"] if len(numeric_cols) > 1 else metric
    cat = text_cols[0]["label"] if text_cols else "grup"
    cat2 = text_cols[1]["label"] if len(text_cols) > 1 else cat

    tr_q = [f"{cat} bazında toplam {metric}"]
    en_q = [f"Total {metric} by {cat}"]
    if date_cols:
        tr_q.append(f"Aylık {metric} trendi")
        en_q.append(f"Monthly {metric} trend")
    tr_q.append(f"{cat2} dağılımı ve pay oranları")
    en_q.append(f"{cat2} share distribution")
    tr_q.append(f"En yüksek {metric2} değerine sahip ilk 5 {cat}")
    en_q.append(f"Top 5 {cat} by {metric2}")
    return {"tr": tr_q, "en": en_q}


def _sql_type(col_type: str) -> str:
    if col_type == "integer":
        return "INTEGER"
    if col_type == "float":
        return "REAL"
    return "TEXT"


def create_dataset_table(
    engine: Engine,
    table_name: str,
    schema: list[dict],
    coerced_rows: list[dict],
) -> None:
    """Create a real typed SQL table and insert coerced rows safely."""
    if not _SAFE_TABLE_RE.match(table_name):
        raise ValueError("Invalid dynamic table name.")

    col_defs: list[str] = []
    col_names: list[str] = []
    for col in schema:
        name = col["name"]
        if not _SAFE_COL_RE.match(name):
            raise ValueError(f"Invalid column identifier: {name}")
        col_names.append(name)
        col_defs.append(f'"{name}" {_sql_type(col["col_type"])}')

    create_sql = f'CREATE TABLE "{table_name}" ({", ".join(col_defs)})'
    quoted_cols = ", ".join(f'"{c}"' for c in col_names)
    placeholders = ", ".join(f":{c}" for c in col_names)
    insert_sql = f'INSERT INTO "{table_name}" ({quoted_cols}) VALUES ({placeholders})'

    with engine.begin() as conn:
        conn.execute(text(create_sql))
        if coerced_rows:
            conn.execute(text(insert_sql), coerced_rows)


def drop_dataset_table(engine: Engine, table_name: str) -> None:
    """Safely drop a dynamic dataset table if its name matches ds_<12hex>."""
    if not _SAFE_TABLE_RE.match(table_name):
        return
    with engine.begin() as conn:
        conn.execute(text(f'DROP TABLE IF EXISTS "{table_name}"'))
