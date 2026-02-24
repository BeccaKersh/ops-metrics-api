from datetime import datetime, timezone
import sqlite3
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Ops Metrics API", version="0.2.0")

DB_PATH = "ops_metrics.db"


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                value REAL NOT NULL,
                unit TEXT,
                created_utc TEXT NOT NULL
            )
            """
        )
        conn.commit()


init_db()


class MetricCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    value: float
    unit: str | None = Field(default=None, max_length=50)


class MetricOut(BaseModel):
    id: int
    name: str
    value: float
    unit: str | None
    created_utc: str


@app.get("/health")
def health():
    return {"status": "ok", "time_utc": datetime.now(timezone.utc).isoformat()}


@app.post("/metrics", response_model=MetricOut)
def create_metric(payload: MetricCreate):
    created = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "INSERT INTO metrics (name, value, unit, created_utc) VALUES (?, ?, ?, ?)",
            (payload.name, payload.value, payload.unit, created),
        )
        conn.commit()
        metric_id = cur.lastrowid

    return {
        "id": metric_id,
        "name": payload.name,
        "value": payload.value,
        "unit": payload.unit,
        "created_utc": created,
    }


@app.get("/metrics", response_model=list[MetricOut])
def list_metrics(limit: int = 50):
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM metrics ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


@app.get("/metrics", response_model=list[MetricOut])
def list_metrics(limit: int = 50, name: str | None = None):
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        
        if name:
            rows = conn.execute(
                "SELECT * FROM metrics WHERE name = ? ORDER BY id DESC LIMIT ?",
                (name, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM metrics ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()

    return [dict(r) for r in rows]
    
@app.get("/metrics/aggregate/{metric_name}")
def aggregate_metric(metric_name: str):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT AVG(value) as avg_value, COUNT(*) as count FROM metrics WHERE name = ?",
            (metric_name,),
        ).fetchone()

    if row[1] == 0:
        raise HTTPException(status_code=404, detail="No metrics found")

    return {
        "metric": metric_name,
        "average": row[0],
        "count": row[1]
    }