import httpx
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import check_mysql_connection, get_db
from app.models import AnalysisHistory, Conversation, Dataset
from app.routes import analysis, conversations, datasets, reports
from app.schemas import HealthResponse, MySQLStatus, OllamaStatus

settings = get_settings()

app = FastAPI(
    title="DataMind AI",
    description="Intelligent Local AI Data Analyst Agent powered by LangGraph, Qwen 2.5 3B (Ollama), FastAPI, and MySQL 8.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def check_ollama_connection() -> OllamaStatus:
    """Verify Ollama HTTP server reachability and presence of configured model."""
    url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/tags"
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(url)
            resp.raise_for_status()
            data = resp.json()
        models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
        target = settings.OLLAMA_MODEL
        available = any(m == target or m.startswith(f"{target}:") for m in models)
        return OllamaStatus(
            connected=True,
            base_url=settings.OLLAMA_BASE_URL,
            configured_model=target,
            model_available=available,
            available_models=models,
            error=None if available else f"Model '{target}' not found. Run: ollama pull {target}",
        )
    except Exception as exc:
        return OllamaStatus(
            connected=False,
            base_url=settings.OLLAMA_BASE_URL,
            configured_model=settings.OLLAMA_MODEL,
            model_available=False,
            available_models=[],
            error=str(exc),
        )


@app.get("/api/health", response_model=HealthResponse, tags=["Health"])
def health_check():
    mysql_info = MySQLStatus(**check_mysql_connection())
    ollama_info = check_ollama_connection()
    overall = "healthy" if (mysql_info.connected and ollama_info.connected) else "degraded"
    return HealthResponse(status=overall, mysql=mysql_info, ollama=ollama_info)


@app.get("/api/health/ollama", response_model=OllamaStatus, tags=["Health"])
def ollama_health():
    return check_ollama_connection()


@app.get("/api/health/mysql", response_model=MySQLStatus, tags=["Health"])
def mysql_health():
    return MySQLStatus(**check_mysql_connection())


@app.get("/api/dashboard", tags=["Dashboard"])
def dashboard_summary(db: Session = Depends(get_db)):
    total_datasets = db.query(func.count(Dataset.id)).scalar() or 0
    total_records = db.query(func.coalesce(func.sum(Dataset.row_count), 0)).scalar() or 0
    completed_analyses = (
        db.query(func.count(AnalysisHistory.id))
        .filter(AnalysisHistory.status == "success")
        .scalar()
        or 0
    )
    recent_datasets = db.query(Dataset).order_by(Dataset.created_at.desc()).limit(5).all()
    recent_conversations = (
        db.query(Conversation).order_by(Conversation.updated_at.desc()).limit(5).all()
    )

    return {
        "total_datasets": int(total_datasets),
        "total_records": int(total_records),
        "completed_analyses": int(completed_analyses),
        "recent_datasets": [
            {
                "id": d.id,
                "name": d.name,
                "row_count": d.row_count,
                "column_count": d.column_count,
                "created_at": d.created_at,
            }
            for d in recent_datasets
        ],
        "recent_conversations": [
            {
                "id": c.id,
                "dataset_id": c.dataset_id,
                "title": c.title,
                "updated_at": c.updated_at,
            }
            for c in recent_conversations
        ],
    }


app.include_router(datasets.router)
app.include_router(analysis.router)
app.include_router(conversations.router)
app.include_router(reports.router)
