"""Google Gemini 4 Interactions API integration for NL-to-SQL and executive insights."""

import json
import re

from google import genai

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _extract_json(raw_text: str) -> dict:
    cleaned = _JSON_FENCE_RE.sub("", (raw_text or "").strip()).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("Model response did not contain a valid JSON object.")
    return json.loads(cleaned[start : end + 1])


def plan_sql_with_gemini(
    question: str,
    table_name: str,
    schema: list[dict],
    sample_rows: list[dict],
    api_key: str,
    model: str = "gemini-4-hydrogen",
    lang: str = "tr",
) -> dict:
    """Translate a natural language BI question into a read-only ANSI SQL plan."""
    client = genai.Client(api_key=api_key)

    schema_lines = "\n".join(
        f'- "{col["name"]}" ({col["col_type"]}, label: {col["label"]})' for col in schema
    )
    sample_preview = json.dumps(sample_rows[:3], ensure_ascii=False)

    system_instruction = (
        "You are an expert BI SQL analyst. Return ONLY a valid JSON object with keys: "
        "sql, title, chart_type, x_key, y_key, explanation. "
        "Rules:\n"
        f"- Query ONLY the table \"{table_name}\" using double-quoted column names.\n"
        "- Generate strictly a single read-only SELECT query (no semicolons, comments, UNION, DROP, or DDL/DML).\n"
        "- For monthly trends on date columns (stored as YYYY-MM-DD text), use SUBSTR(\"col\", 1, 7) AS period.\n"
        "- chart_type must be one of: bar, line, area, pie, table.\n"
        "- Always include an ORDER BY and LIMIT <= 50 for chart readability.\n"
        f"- Write title and explanation in {'Turkish' if lang == 'tr' else 'English'}."
    )

    prompt = (
        f"TABLE: \"{table_name}\"\n"
        f"COLUMNS:\n{schema_lines}\n\n"
        f"SAMPLE ROWS:\n{sample_preview}\n\n"
        f"QUESTION:\n{question}"
    )

    interaction = client.interactions.create(
        model=model,
        system_instruction=system_instruction,
        input=prompt,
        store=False,
    )
    parsed = _extract_json(interaction.output_text or "")
    return {
        "sql": str(parsed.get("sql", "")),
        "title": str(parsed.get("title", question[:120])),
        "chart_type": str(parsed.get("chart_type", "bar")).lower(),
        "x_key": parsed.get("x_key"),
        "y_key": parsed.get("y_key"),
        "explanation": str(parsed.get("explanation", "")),
    }


def summarize_results_with_gemini(
    question: str,
    sql: str,
    rows: list[dict],
    api_key: str,
    model: str = "gemini-4-hydrogen",
    lang: str = "tr",
) -> str:
    """Produce a grounded executive takeaway strictly from executed SQL result rows."""
    client = genai.Client(api_key=api_key)
    preview = json.dumps(rows[:30], ensure_ascii=False)

    system_instruction = (
        "You are a concise Business Intelligence analyst. "
        "Summarize the SQL query results in 2 to 3 clear sentences strictly grounded in the numbers provided. "
        "Highlight the top leader, any notable spread or trend, and never invent numbers not in the rows. "
        f"Respond in {'Turkish' if lang == 'tr' else 'English'}."
    )

    prompt = f"QUESTION: {question}\nSQL: {sql}\nRESULTS (first 30 rows): {preview}"

    interaction = client.interactions.create(
        model=model,
        system_instruction=system_instruction,
        input=prompt,
        store=False,
    )
    return (interaction.output_text or "").strip()
