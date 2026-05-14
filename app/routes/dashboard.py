"""仪表盘路由"""
from fastapi import APIRouter, Request
from pathlib import Path

router = APIRouter()
BASE_DIR = Path(__file__).resolve().parent.parent.parent

from fastapi.templating import Jinja2Templates
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@router.get("/")
@router.get("/dashboard")
async def dashboard_page(request: Request):
    from app.services.mock_data import get_dashboard_stats, get_recent_leads, get_pending_tasks
    return templates.TemplateResponse(request, "dashboard.html", {
        "stats": get_dashboard_stats(),
        "recent_leads": get_recent_leads(),
        "pending_tasks": get_pending_tasks(),
        "active_page": "dashboard"
    })
