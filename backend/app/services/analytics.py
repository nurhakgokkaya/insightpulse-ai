"""Safe SQL execution, zero-key Smart SQL BI planner, insights, and executive reports."""

import re
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models import Dataset
from app.services.gemini import summarize_results_with_gemini
from app.services.sql_guard import validate_read_only_sql

_TR_LOWER = str.maketrans({"İ": "i", "I": "ı"})
_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)

_AVG_WORDS = {"ortalama", "avg", "average", "mean", "puan", "skor", "score", "nps"}
_COUNT_WORDS = {"sayı", "sayısı", "adet", "count", "how", "kaç", "kac"}
_MAX_WORDS = {"max", "maksimum", "en yüksek", "highest", "largest"}
_MIN_WORDS = {"min", "minimum", "en düşük", "lowest", "smallest"}
_TREND_WORDS = {"aylık", "aylik", "trend", "zaman", "monthly", "month", "time", "over", "ay"}
_PIE_WORDS = {"dağılım", "dagilim", "pay", "oran", "distribution", "share", "breakdown", "pie"}
_TOP_N_RE = re.compile(r"(?:top|ilk|en\s+iyi)\s+(\d{1,2})", re.IGNORECASE)


def _norm(val: str) -> str:
    return val.translate(_TR_LOWER).lower()


def _match_column(question_norm: str, candidates: list[dict], prefer_keywords: tuple[str, ...] = ()) -> dict | None:
    q_tokens = set(_WORD_RE.findall(question_norm))
    best_col: dict | None = None
    best_score = 0

    for col in candidates:
        name_parts = set(_WORD_RE.findall(_norm(col["name"])))
        label_parts = set(_WORD_RE.findall(_norm(col["label"])))
        all_parts = name_parts | label_parts

        score = 0
        for part in all_parts:
            if len(part) >= 3 and part in q_tokens:
                score += 4
            elif len(part) >= 4 and part in question_norm:
                score += 3
        # Partial stem match for Turkish suffixes (e.g. "kategoriye" -> "kategori")
        for tok in q_tokens:
            for part in all_parts:
                if len(part) >= 4 and tok.startswith(part[:4]):
                    score += 2
        if score > best_score:
            best_score = score
            best_col = col

    if best_col:
        return best_col

    if prefer_keywords and candidates:
        for kw in prefer_keywords:
            for col in candidates:
                if kw in _norm(col["name"]) or kw in _norm(col["label"]):
                    return col
    return candidates[0] if candidates else None


def build_smart_sql_plan(
    question: str,
    table_name: str,
    schema: list[dict],
    lang: str = "tr",
) -> dict:
    """Deterministic ANSI SQL BI planner supporting Turkish & English business queries."""
    q_norm = _norm(question)
    q_tokens = set(_WORD_RE.findall(q_norm))

    numeric_cols = [c for c in schema if c["col_type"] in ("integer", "float")]
    text_cols = [c for c in schema if c["col_type"] == "text"]
    date_cols = [c for c in schema if c["col_type"] == "date"]

    # Determine aggregation
    agg = "SUM"
    if q_tokens & _AVG_WORDS:
        agg = "AVG"
    elif any(phrase in q_norm for phrase in _MAX_WORDS):
        agg = "MAX"
    elif any(phrase in q_norm for phrase in _MIN_WORDS):
        agg = "MIN"
    elif (q_tokens & _COUNT_WORDS) and not numeric_cols:
        agg = "COUNT"
    elif "kayıt sayısı" in q_norm or "row count" in q_norm or "record count" in q_norm:
        agg = "COUNT"

    metric_col = _match_column(
        q_norm,
        numeric_cols,
        prefer_keywords=("gelir", "revenue", "mrr", "kar", "profit", "satis", "sales", "amount", "tutar"),
    )
    if metric_col and ("puan" in _norm(metric_col["name"]) or "nps" in _norm(metric_col["name"]) or "memnuniyet" in _norm(metric_col["name"])):
        if agg == "SUM":
            agg = "AVG"

    wants_trend = bool(date_cols) and bool(q_tokens & _TREND_WORDS)
    top_match = _TOP_N_RE.search(q_norm)
    limit = int(top_match.group(1)) if top_match else 12
    limit = max(3, min(limit, 50))

    if agg == "COUNT" or metric_col is None:
        metric_expr = "COUNT(*)"
        y_key = "record_count"
        metric_label = "Kayıt Sayısı" if lang == "tr" else "Record Count"
    else:
        metric_expr = f'ROUND({agg}("{metric_col["name"]}"), 2)'
        y_key = metric_col["name"]
        agg_label = {
            "SUM": "Toplam" if lang == "tr" else "Total",
            "AVG": "Ortalama" if lang == "tr" else "Average",
            "MAX": "Maks." if lang == "tr" else "Max",
            "MIN": "Min." if lang == "tr" else "Min",
        }.get(agg, agg)
        metric_label = f"{agg_label} {metric_col['label']}"

    if wants_trend and date_cols:
        dcol = date_cols[0]["name"]
        sql = (
            f'SELECT SUBSTR("{dcol}", 1, 7) AS period, {metric_expr} AS "{y_key}" '
            f'FROM "{table_name}" '
            f'WHERE "{dcol}" IS NOT NULL '
            f'GROUP BY SUBSTR("{dcol}", 1, 7) '
            f'ORDER BY period ASC LIMIT 36'
        )
        title = f"Aylık {metric_label} Trendi" if lang == "tr" else f"Monthly {metric_label} Trend"
        return {
            "sql": sql,
            "title": title,
            "chart_type": "line",
            "x_key": "period",
            "y_key": y_key,
        }

    cat_col = _match_column(q_norm, text_cols)
    if cat_col:
        order_dir = "ASC" if agg == "MIN" else "DESC"
        sql = (
            f'SELECT "{cat_col["name"]}" AS "{cat_col["name"]}", {metric_expr} AS "{y_key}" '
            f'FROM "{table_name}" '
            f'WHERE "{cat_col["name"]}" IS NOT NULL '
            f'GROUP BY "{cat_col["name"]}" '
            f'ORDER BY "{y_key}" {order_dir} LIMIT {limit}'
        )
        chart_type = "pie" if (q_tokens & _PIE_WORDS) else "bar"
        title = (
            f"{cat_col['label']} Bazında {metric_label}"
            if lang == "tr"
            else f"{metric_label} by {cat_col['label']}"
        )
        return {
            "sql": sql,
            "title": title,
            "chart_type": chart_type,
            "x_key": cat_col["name"],
            "y_key": y_key,
        }

    # Fallback: preview table
    cols = ", ".join(f'"{c["name"]}"' for c in schema[:8])
    return {
        "sql": f'SELECT {cols} FROM "{table_name}" LIMIT 25',
        "title": "Veri Özeti Tablosu" if lang == "tr" else "Dataset Summary Table",
        "chart_type": "table",
        "x_key": schema[0]["name"] if schema else None,
        "y_key": metric_col["name"] if metric_col else None,
    }


def execute_safe_query(db: Session, sql: str, allowed_table: str) -> tuple[str, list[str], list[dict[str, Any]]]:
    """Validate read-only SQL and execute against the active database session."""
    safe_sql = validate_read_only_sql(sql, allowed_table=allowed_table, max_limit=200)
    result = db.execute(text(safe_sql))
    columns = list(result.keys())
    rows: list[dict[str, Any]] = []
    for raw_row in result.fetchall():
        item: dict[str, Any] = {}
        for col, val in zip(columns, raw_row):
            if isinstance(val, float):
                item[col] = round(val, 2)
            else:
                item[col] = val
        rows.append(item)
    return safe_sql, columns, rows


def _fmt_num(val: float) -> str:
    if abs(val) >= 1_000_000:
        return f"{val / 1_000_000:.2f}M"
    if abs(val) >= 1_000:
        return f"{val:,.1f}"
    if float(val).is_integer():
        return f"{int(val)}"
    return f"{val:.2f}"


def build_deterministic_insight(
    title: str,
    rows: list[dict[str, Any]],
    x_key: str | None,
    y_key: str | None,
    lang: str = "tr",
) -> str:
    """Create grounded executive insight directly from executed SQL results."""
    if not rows:
        return (
            "Sorgu sonucu boş döndü. Filtreleri veya soru ifadesini değiştirerek tekrar deneyebilirsiniz."
            if lang == "tr"
            else "The query returned no rows. Try broadening the question or checking the dataset columns."
        )

    if x_key and y_key and x_key in rows[0] and y_key in rows[0]:
        numeric_pairs = []
        for r in rows:
            yv = r.get(y_key)
            if isinstance(yv, (int, float)):
                numeric_pairs.append((str(r.get(x_key, "")), float(yv)))
        if numeric_pairs:
            top_label, top_val = max(numeric_pairs, key=lambda p: p[1])
            low_label, low_val = min(numeric_pairs, key=lambda p: p[1])
            total_val = sum(v for _, v in numeric_pairs)
            share = (top_val / total_val * 100.0) if total_val > 0 else 0.0
            if lang == "tr":
                return (
                    f"{title} analizinde toplam {len(numeric_pairs)} grup incelendi. "
                    f"Öne çıkan lider **{top_label}** ({_fmt_num(top_val)}, toplamın %{share:.1f} payı); "
                    f"en düşük değer ise **{low_label}** ({_fmt_num(low_val)}) oldu."
                )
            return (
                f"{title} analyzed {len(numeric_pairs)} groups. "
                f"Top performer is **{top_label}** ({_fmt_num(top_val)}, {share:.1f}% share), "
                f"while the lowest is **{low_label}** ({_fmt_num(low_val)})."
            )

    if lang == "tr":
        return f"Sorgu başarıyla çalıştırıldı ve {len(rows)} satır sonuç döndürüldü."
    return f"Query executed safely and returned {len(rows)} rows."


def build_executive_report(
    db: Session,
    dataset: Dataset,
    api_key: str | None = None,
    model: str = "gemini-4-hydrogen",
    lang: str = "tr",
) -> dict:
    """Assemble KPI cards, primary breakdown chart, and 3 grounded insights."""
    schema = dataset.schema_json or []
    profile = dataset.profile_json or {}
    quality_score = float(profile.get("quality_score", 100.0))

    numeric_cols = [c for c in schema if c["col_type"] in ("integer", "float")]
    text_cols = [c for c in schema if c["col_type"] == "text"]
    col_profiles = {p["name"]: p for p in profile.get("columns", [])}

    kpis = [
        {
            "label": "Toplam Satır" if lang == "tr" else "Total Rows",
            "value": f"{dataset.row_count:,}",
            "helper": f"{dataset.col_count} " + ("sütun" if lang == "tr" else "columns"),
        },
        {
            "label": "Veri Kalitesi" if lang == "tr" else "Data Quality",
            "value": f"%{quality_score:.1f}" if lang == "tr" else f"{quality_score:.1f}%",
            "helper": "Eksiksiz hücre oranı" if lang == "tr" else "Non-null completeness",
        },
    ]

    for col in numeric_cols[:2]:
        cp = col_profiles.get(col["name"], {})
        is_score = any(k in _norm(col["name"]) for k in ("puan", "nps", "score", "rate", "oran"))
        if is_score and cp.get("avg_value") is not None:
            kpis.append(
                {
                    "label": ("Ort. " if lang == "tr" else "Avg ") + col["label"],
                    "value": _fmt_num(float(cp["avg_value"])),
                    "helper": f"Max {_fmt_num(float(cp.get('max_value', 0)))}",
                }
            )
        elif cp.get("sum_value") is not None:
            kpis.append(
                {
                    "label": ("Toplam " if lang == "tr" else "Total ") + col["label"],
                    "value": _fmt_num(float(cp["sum_value"])),
                    "helper": ("Ort. " if lang == "tr" else "Avg ") + _fmt_num(float(cp.get("avg_value", 0))),
                }
            )

    breakdown_title = "Veri Dağılımı" if lang == "tr" else "Primary Breakdown"
    breakdown_x: str | None = None
    breakdown_y: str | None = None
    breakdown_rows: list[dict[str, Any]] = []
    safe_sql = ""

    if text_cols and numeric_cols:
        cat_col = text_cols[0]
        met_col = numeric_cols[0]
        sql = (
            f'SELECT "{cat_col["name"]}" AS "{cat_col["name"]}", '
            f'ROUND(SUM("{met_col["name"]}"), 2) AS "{met_col["name"]}" '
            f'FROM "{dataset.table_name}" '
            f'WHERE "{cat_col["name"]}" IS NOT NULL '
            f'GROUP BY "{cat_col["name"]}" '
            f'ORDER BY "{met_col["name"]}" DESC LIMIT 8'
        )
        safe_sql, _, breakdown_rows = execute_safe_query(db, sql, dataset.table_name)
        breakdown_x = cat_col["name"]
        breakdown_y = met_col["name"]
        breakdown_title = (
            f"{cat_col['label']} Bazında Toplam {met_col['label']}"
            if lang == "tr"
            else f"Total {met_col['label']} by {cat_col['label']}"
        )

    insights = [
        build_deterministic_insight(breakdown_title, breakdown_rows, breakdown_x, breakdown_y, lang=lang),
        (
            f"Veri seti %{quality_score:.1f} doluluk oranıyla analiz için {'oldukça temiz' if quality_score >= 95 else 'kontrol gerektiriyor'}."
            if lang == "tr"
            else f"Dataset completeness is {quality_score:.1f}%, making it {'ready for executive reporting' if quality_score >= 95 else 'worth reviewing for missing values'}."
        ),
    ]

    mode = "smart-sql"
    if api_key and breakdown_rows:
        try:
            ai_summary = summarize_results_with_gemini(
                question=breakdown_title,
                sql=safe_sql,
                rows=breakdown_rows,
                api_key=api_key,
                model=model,
                lang=lang,
            )
            if ai_summary:
                insights.insert(0, ai_summary)
                mode = model
        except Exception:
            pass

    if len(insights) < 3 and numeric_cols:
        first_m = numeric_cols[0]
        cp = col_profiles.get(first_m["name"], {})
        if cp.get("min_value") is not None and cp.get("max_value") is not None:
            insights.append(
                f"{first_m['label']} değeri {_fmt_num(float(cp['min_value']))} ile {_fmt_num(float(cp['max_value']))} arasında dağılıyor."
                if lang == "tr"
                else f"{first_m['label']} spans from {_fmt_num(float(cp['min_value']))} to {_fmt_num(float(cp['max_value']))}."
            )

    return {
        "dataset_name": dataset.name,
        "quality_score": quality_score,
        "kpis": kpis[:4],
        "breakdown_title": breakdown_title,
        "breakdown_x_key": breakdown_x,
        "breakdown_y_key": breakdown_y,
        "breakdown_rows": breakdown_rows,
        "insights": insights[:3],
        "mode": mode,
    }
