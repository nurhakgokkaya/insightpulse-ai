from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class HealthOut(BaseModel):
    status: str
    database_backend: str
    has_server_gemini_key: bool
    model: str


class SampleDatasetInfo(BaseModel):
    id: str
    name: str
    language: Literal["tr", "en"]
    description: str
    row_count: int


class ColumnSchema(BaseModel):
    name: str
    label: str
    col_type: Literal["integer", "float", "date", "text"]


class ColumnProfile(BaseModel):
    name: str
    label: str
    col_type: Literal["integer", "float", "date", "text"]
    null_count: int
    completeness_pct: float
    distinct_count: int
    min_value: Optional[float | str] = None
    max_value: Optional[float | str] = None
    avg_value: Optional[float] = None
    sum_value: Optional[float] = None
    top_values: list[dict[str, Any]] = Field(default_factory=list)


class DatasetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    file_name: str
    table_name: str
    row_count: int
    col_count: int
    schema_json: list[ColumnSchema]
    profile_json: dict[str, Any]
    created_at: datetime


class DatasetDetailOut(DatasetOut):
    preview_rows: list[dict[str, Any]] = Field(default_factory=list)


class SampleImportRequest(BaseModel):
    sample_id: str = Field(..., min_length=1, max_length=64)


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    lang: Literal["tr", "en"] = "tr"


class AnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_id: str
    question: str
    title: str
    sql_query: str
    chart_type: str
    x_key: Optional[str] = None
    y_key: Optional[str] = None
    result_columns: list[str]
    result_rows: list[dict[str, Any]]
    insight_text: str
    mode: str
    created_at: datetime


class KpiCard(BaseModel):
    label: str
    value: str
    helper: str


class ExecutiveReportOut(BaseModel):
    dataset_name: str
    quality_score: float
    kpis: list[KpiCard]
    breakdown_title: str
    breakdown_x_key: Optional[str]
    breakdown_y_key: Optional[str]
    breakdown_rows: list[dict[str, Any]]
    insights: list[str]
    mode: str
