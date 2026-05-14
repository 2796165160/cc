"""FastAPI应用入口"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path

from app.routes import dashboard, leads, website, email, maimai

BASE_DIR = Path(__file__).resolve().parent.parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时初始化数据库
    from app.services.db_init import init_db
    init_db()
    yield


app = FastAPI(title="企业线索挖掘管理平台", version="1.0.0", lifespan=lifespan)

# 静态文件
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

# 模板 - 挂载到app.state供路由使用
templates = Jinja2Templates(directory=BASE_DIR / "templates")
app.state.templates = templates

# 注册路由
app.include_router(dashboard.router)
app.include_router(leads.router)
app.include_router(website.router)
app.include_router(email.router)
app.include_router(maimai.router)
