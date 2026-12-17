import httpx
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.agents import is_nvidia_key_configured
from app.config import get_settings
from app.database import check_mysql_connection, get_db
from app.models import AnalysisHistory, Conversation, Dataset
from app.routes import analysis, conversations, datasets, reports
from app.schemas import HealthResponse, LLMStatus, MySQLStatus

settings = get_settings()

app = FastAPI(
    title="DataMind AI",
    description="Intelligent AI Data Analyst Agent powered by LangGraph, NVIDIA Nemotron 3.5 Lightning, FastAPI, and MySQL 8.",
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


def check_llm_connection() -> LLMStatus:
    """Verify NVIDIA NIM API key configuration and endpoint reachability."""
    key_ok = is_nvidia_key_configured()
    target = settings.NVIDIA_MODEL
    base_url = settings.NVIDIA_BASE_URL.rstrip("/")

    if not key_ok:
        return LLMStatus(
            provider="NVIDIA NIM",
            connected=False,
            base_url=settings.NVIDIA_BASE_URL,
            configured_model=target,
            api_key_configured=False,
            model_available=False,
            available_models=[],
            error="NVIDIA_API_KEY is missing or still set to placeholder in .env.",
        )

    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.get(
                f"{base_url}/models",
                headers={"Authorization": f"Bearer {settings.NVIDIA_API_KEY}"},
            )
            resp.raise_for_status()
            data = resp.json()
        models = [m.get("id", "") for m in data.get("data", []) if m.get("id")]
        available = (target in models) if models else True
        return LLMStatus(
            provider="NVIDIA NIM",
            connected=True,
            base_url=settings.NVIDIA_BASE_URL,
            configured_model=target,
            api_key_configured=True,
            model_available=available,
            available_models=models[:10],
            error=None if available else f"Model '{target}' not listed at endpoint.",
        )
    except Exception as exc:
        return LLMStatus(
            provider="NVIDIA NIM",
            connected=False,
            base_url=settings.NVIDIA_BASE_URL,
            configured_model=target,
            api_key_configured=True,
            model_available=False,
            available_models=[],
            error=str(exc),
        )


@app.get("/api/health", response_model=HealthResponse, tags=["Health"])
def health_check():
    mysql_info = MySQLStatus(**check_mysql_connection())
    llm_info = check_llm_connection()
    overall = "healthy" if (mysql_info.connected and llm_info.connected) else "degraded"
    return HealthResponse(status=overall, mysql=mysql_info, llm=llm_info)


@app.get("/api/health/llm", response_model=LLMStatus, tags=["Health"])
def llm_health():
    return check_llm_connection()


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
