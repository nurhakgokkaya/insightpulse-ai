"""InsightPulse AI — FastAPI backend for AI-assisted Business & Data Analytics."""

from contextlib import asynccontextmanager
import csv
from io import StringIO
import logging
from pathlib import Path
import sys
from typing import Optional

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import engine, get_db, init_db
from app.models import Analysis, Dataset
from app.schemas import (
    AnalysisOut,
    DatasetDetailOut,
    DatasetOut,
    ExecutiveReportOut,
    HealthOut,
    QueryRequest,
    SampleDatasetInfo,
    SampleImportRequest,
)
from app.services.analytics import (
    build_deterministic_insight,
    build_executive_report,
    build_smart_sql_plan,
    execute_safe_query,
)
from app.services.gemini import plan_sql_with_gemini, summarize_results_with_gemini
from app.services.profiler import (
    create_dataset_table,
    drop_dataset_table,
    generate_table_name,
    infer_schema_and_coerce,
    parse_csv_bytes,
    parse_xlsx_bytes,
)
from app.services.samples import get_sample_dataset, get_sample_metadata

logger = logging.getLogger(__name__)
settings = get_settings()

_ALLOWED_EXT = {".csv", ".xlsx"}
_VALID_CHART_TYPES = {"bar", "line", "area", "pie", "table", "kpi"}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="InsightPulse AI API",
    description="AI-powered Business & Data Analytics Workbench with CSV/Excel profiling and safe NL-to-SQL.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _resolve_api_key(header_key: str | None) -> str | None:
    cleaned = (header_key or "").strip()
    if cleaned:
        return cleaned
    return (settings.gemini_api_key or "").strip() or None


def _persist_dataset(
    db: Session,
    *,
    name: str,
    file_name: str,
    headers: list[str],
    raw_rows: list[list[object]],
) -> Dataset:
    schema, coerced_rows, profile_json = infer_schema_and_coerce(
        headers, raw_rows, max_rows=settings.max_rows
    )
    table_name = generate_table_name()
    create_dataset_table(engine, table_name, schema, coerced_rows)

    dataset = Dataset(
        name=name.strip()[:160],
        file_name=file_name.strip()[:255],
        table_name=table_name,
        row_count=len(coerced_rows),
        col_count=len(schema),
        schema_json=schema,
        profile_json=profile_json,
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    return dataset


@app.get("/api/health", response_model=HealthOut)
def health() -> HealthOut:
    return HealthOut(
        status="ok",
        database_backend=settings.database_backend,
        has_server_gemini_key=bool(settings.gemini_api_key),
        model=settings.gemini_model,
    )


@app.get("/api/samples", response_model=list[SampleDatasetInfo])
def list_samples() -> list[SampleDatasetInfo]:
    return [SampleDatasetInfo(**item) for item in get_sample_metadata()]


@app.get("/api/datasets", response_model=list[DatasetOut])
def list_datasets(db: Session = Depends(get_db)) -> list[DatasetOut]:
    rows = db.scalars(select(Dataset).order_by(Dataset.created_at.desc())).all()
    return [DatasetOut.model_validate(ds) for ds in rows]


@app.get("/api/datasets/{dataset_id}", response_model=DatasetDetailOut)
def get_dataset(dataset_id: str, db: Session = Depends(get_db)) -> DatasetDetailOut:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    _, _, preview_rows = execute_safe_query(
        db, f'SELECT * FROM "{ds.table_name}" LIMIT 25', ds.table_name
    )
    base = DatasetOut.model_validate(ds)
    return DatasetDetailOut(**base.model_dump(), preview_rows=preview_rows)


@app.post("/api/datasets/upload", response_model=DatasetOut, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> DatasetOut:
    file_name = Path(file.filename or "dataset.csv").name
    ext = Path(file_name).suffix.lower()
    if ext not in _ALLOWED_EXT:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format. Upload a .csv or .xlsx file.",
        )

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(status_code=400, detail="File exceeds the 15 MB size limit.")

    try:
        headers, raw_rows = parse_csv_bytes(raw_bytes) if ext == ".csv" else parse_xlsx_bytes(raw_bytes)
    except Exception as exc:
        logger.warning("Dataset parse failed: %s", exc)
        raise HTTPException(status_code=400, detail=f"Could not parse file: {exc}") from exc

    friendly_name = Path(file_name).stem.replace("_", " ").replace("-", " ").title()
    dataset = _persist_dataset(
        db, name=friendly_name or "Dataset", file_name=file_name, headers=headers, raw_rows=raw_rows
    )
    return DatasetOut.model_validate(dataset)


@app.post("/api/datasets/sample", response_model=DatasetOut, status_code=status.HTTP_201_CREATED)
def import_sample_dataset(
    payload: SampleImportRequest,
    db: Session = Depends(get_db),
) -> DatasetOut:
    sample = get_sample_dataset(payload.sample_id)
    if sample is None:
        raise HTTPException(status_code=404, detail="Sample dataset not found.")
    dataset = _persist_dataset(
        db,
        name=sample["name"],
        file_name=sample["file_name"],
        headers=sample["headers"],
        raw_rows=sample["rows"],
    )
    return DatasetOut.model_validate(dataset)


@app.delete("/api/datasets/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(dataset_id: str, db: Session = Depends(get_db)) -> None:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    table_name = ds.table_name
    db.delete(ds)
    db.commit()
    drop_dataset_table(engine, table_name)


@app.post("/api/datasets/{dataset_id}/query", response_model=AnalysisOut)
def run_analysis_query(
    dataset_id: str,
    payload: QueryRequest,
    x_gemini_api_key: Optional[str] = Header(default=None, alias="X-Gemini-Api-Key"),
    db: Session = Depends(get_db),
) -> AnalysisOut:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    api_key = _resolve_api_key(x_gemini_api_key)
    mode = "smart-sql"
    plan: dict

    if api_key:
        try:
            _, _, sample_rows = execute_safe_query(
                db, f'SELECT * FROM "{ds.table_name}" LIMIT 3', ds.table_name
            )
            plan = plan_sql_with_gemini(
                question=payload.question,
                table_name=ds.table_name,
                schema=ds.schema_json,
                sample_rows=sample_rows,
                api_key=api_key,
                model=settings.gemini_model,
                lang=payload.lang,
            )
            mode = settings.gemini_model
        except Exception as exc:
            logger.warning("Gemini SQL planning failed, reporting error: %s", exc)
            raise HTTPException(status_code=400, detail=f"Gemini API request failed: {exc}") from exc
    else:
        plan = build_smart_sql_plan(payload.question, ds.table_name, ds.schema_json, lang=payload.lang)

    try:
        safe_sql, columns, rows = execute_safe_query(db, plan["sql"], ds.table_name)
    except ValueError as guard_err:
        raise HTTPException(status_code=400, detail=f"Blocked by SQL safety guard: {guard_err}") from guard_err
    except Exception as exec_err:
        logger.warning("SQL execution failed: %s", exec_err)
        raise HTTPException(status_code=400, detail=f"SQL execution failed: {exec_err}") from exec_err

    chart_type = plan.get("chart_type", "bar")
    if chart_type not in _VALID_CHART_TYPES:
        chart_type = "bar"

    x_key = plan.get("x_key") if plan.get("x_key") in columns else (columns[0] if columns else None)
    y_key = plan.get("y_key") if plan.get("y_key") in columns else (columns[1] if len(columns) > 1 else None)

    if api_key and rows:
        try:
            insight_text = summarize_results_with_gemini(
                question=payload.question,
                sql=safe_sql,
                rows=rows,
                api_key=api_key,
                model=settings.gemini_model,
                lang=payload.lang,
            )
        except Exception:
            insight_text = build_deterministic_insight(plan["title"], rows, x_key, y_key, lang=payload.lang)
    else:
        insight_text = build_deterministic_insight(plan["title"], rows, x_key, y_key, lang=payload.lang)

    analysis = Analysis(
        dataset_id=ds.id,
        question=payload.question.strip(),
        title=plan.get("title", payload.question)[:200],
        sql_query=safe_sql,
        chart_type=chart_type,
        x_key=x_key,
        y_key=y_key,
        result_columns=columns,
        result_rows=rows,
        insight_text=insight_text,
        mode=mode,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return AnalysisOut.model_validate(analysis)


@app.post("/api/datasets/{dataset_id}/report", response_model=ExecutiveReportOut)
def generate_report(
    dataset_id: str,
    lang: str = Query(default="tr", pattern="^(tr|en)$"),
    x_gemini_api_key: Optional[str] = Header(default=None, alias="X-Gemini-Api-Key"),
    db: Session = Depends(get_db),
) -> ExecutiveReportOut:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    report = build_executive_report(
        db,
        ds,
        api_key=_resolve_api_key(x_gemini_api_key),
        model=settings.gemini_model,
        lang=lang,
    )
    return ExecutiveReportOut(**report)


@app.get("/api/datasets/{dataset_id}/analyses", response_model=list[AnalysisOut])
def list_analyses(dataset_id: str, db: Session = Depends(get_db)) -> list[AnalysisOut]:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    rows = db.scalars(
        select(Analysis).where(Analysis.dataset_id == dataset_id).order_by(Analysis.created_at.desc())
    ).all()
    return [AnalysisOut.model_validate(r) for r in rows]


@app.delete("/api/datasets/{dataset_id}/analyses", status_code=status.HTTP_204_NO_CONTENT)
def clear_analyses(dataset_id: str, db: Session = Depends(get_db)) -> None:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    for item in db.scalars(select(Analysis).where(Analysis.dataset_id == dataset_id)).all():
        db.delete(item)
    db.commit()


@app.get("/api/analyses/{analysis_id}/export.csv")
def export_analysis_csv(analysis_id: str, db: Session = Depends(get_db)) -> StreamingResponse:
    analysis = db.get(Analysis, analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")

    buffer = StringIO()
    cols = analysis.result_columns or []
    writer = csv.DictWriter(buffer, fieldnames=cols)
    writer.writeheader()
    for row in analysis.result_rows or []:
        writer.writerow({c: row.get(c, "") for c in cols})
    buffer.seek(0)

    safe_ascii = analysis.title.translate(
        str.maketrans({"ç": "c", "Ç": "c", "ğ": "g", "Ğ": "g", "ı": "i", "İ": "i", "ö": "o", "Ö": "o", "ş": "s", "Ş": "s", "ü": "u", "Ü": "u"})
    ).lower()
    safe_name = "".join(ch if (ch.isascii() and ch.isalnum()) else "_" for ch in safe_ascii).strip("_")[:50]
    filename = f"{safe_name or 'analysis'}.csv"
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _resolve_frontend_dist() -> Path:
    """Resolve frontend dist directory in both source and PyInstaller frozen modes."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return (Path(sys._MEIPASS) / "frontend_dist").resolve()
    return (Path(__file__).resolve().parents[2] / "frontend" / "dist").resolve()


_FRONTEND_DIST = _resolve_frontend_dist()
if _FRONTEND_DIST.is_dir():
    if (_FRONTEND_DIST / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=_FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="Not Found")
        if full_path:
            candidate = (_FRONTEND_DIST / full_path).resolve()
            if candidate.is_file() and candidate.is_relative_to(_FRONTEND_DIST):
                return FileResponse(candidate)
        return FileResponse(_FRONTEND_DIST / "index.html")
