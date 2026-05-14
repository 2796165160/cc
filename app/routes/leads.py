"""企业线索管理路由"""
from fastapi import APIRouter, Request
from pathlib import Path
from datetime import datetime

router = APIRouter()
BASE_DIR = Path(__file__).resolve().parent.parent.parent

from fastapi.templating import Jinja2Templates
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@router.get("/leads")
async def leads_list(request: Request):
    from app.services.mock_data import get_all_leads
    return templates.TemplateResponse(request, "leads/list.html", {
        "leads": get_all_leads(),
        "active_page": "leads"
    })


# ==================== 线索 CRUD API ====================

@router.get("/api/leads")
async def api_get_leads(search: str = "", channel: str = "", type: str = "",
                        is_core: bool = None, page: int = 1, page_size: int = 20):
    """获取线索列表，支持筛选和分页"""
    from app.database import SessionLocal
    from app.models.db_models import Lead
    from app.services.mock_data import _to_dict

    db = SessionLocal()
    try:
        query = db.query(Lead)
        if search:
            query = query.filter((Lead.name.contains(search)) | (Lead.direction.contains(search)))
        if channel:
            query = query.filter(Lead.channel == channel)
        if type:
            query = query.filter(Lead.type == type)
        if is_core is not None:
            query = query.filter(Lead.is_core == is_core)

        total = query.count()
        leads = query.order_by(Lead.id).offset((page - 1) * page_size).limit(page_size).all()
        return {"success": True, "data": [_to_dict(l) for l in leads], "total": total}
    finally:
        db.close()


@router.get("/api/leads/with-email")
async def api_get_leads_with_email():
    """获取有邮箱的线索列表（供邮件发送选择收件人）"""
    from app.database import SessionLocal
    from app.models.db_models import Lead, Email
    from app.services.mock_data import _to_dict

    db = SessionLocal()
    try:
        results = db.query(Lead, Email).join(Email, Lead.id == Email.company_id).filter(
            Email.verified == True
        ).order_by(Lead.id.desc()).all()

        leads_data = []
        for lead, email in results:
            leads_data.append({
                "id": lead.id,
                "name": lead.name,
                "type": lead.type,
                "financing_stage": lead.financing_stage,
                "channel": lead.channel,
                "email": email.email,
                "email_type": email.email_type,
                "is_core": lead.is_core,
                "created_at": lead.created_at
            })
        return {"success": True, "data": leads_data}
    finally:
        db.close()


@router.get("/api/leads/{lead_id}")
async def api_get_lead(lead_id: int):
    """获取单条线索详情"""
    from app.database import SessionLocal
    from app.models.db_models import Lead, Email
    from app.services.mock_data import _to_dict

    db = SessionLocal()
    try:
        lead = db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"success": False, "message": "线索不存在"}
        data = _to_dict(lead)
        # 附加邮箱信息
        email = db.query(Email).filter(Email.company_id == lead_id, Email.verified == True).first()
        data["email"] = email.email if email else ""
        return {"success": True, "data": data}
    finally:
        db.close()


@router.put("/api/leads/{lead_id}")
async def api_update_lead(lead_id: int, request: Request):
    """更新线索信息"""
    from app.database import SessionLocal
    from app.models.db_models import Lead

    db = SessionLocal()
    try:
        lead = db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"success": False, "message": "线索不存在"}

        data = await request.json()
        # 允许更新的字段
        updatable = ["name", "type", "financing_stage", "channel", "direction",
                      "website", "is_core", "email_matched", "website_matched"]
        for field in updatable:
            if field in data:
                setattr(lead, field, data[field])

        db.commit()
        return {"success": True, "message": "更新成功"}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


@router.patch("/api/leads/{lead_id}/core")
async def api_toggle_core(lead_id: int, request: Request):
    """切换线索核心标记"""
    from app.database import SessionLocal
    from app.models.db_models import Lead

    db = SessionLocal()
    try:
        lead = db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"success": False, "message": "线索不存在"}

        data = await request.json()
        lead.is_core = data.get("is_core", not lead.is_core)
        db.commit()
        return {"success": True, "is_core": lead.is_core}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


@router.delete("/api/leads/{lead_id}")
async def api_delete_lead(lead_id: int):
    """删除线索"""
    from app.database import SessionLocal
    from app.models.db_models import Lead, Email, MaimaiContact

    db = SessionLocal()
    try:
        lead = db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"success": False, "message": "线索不存在"}

        # 级联删除关联数据
        db.query(Email).filter(Email.company_id == lead_id).delete()
        db.query(MaimaiContact).filter(MaimaiContact.company_id == lead_id).delete()
        db.delete(lead)
        db.commit()
        return {"success": True, "message": "删除成功"}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


@router.post("/api/leads/deduplicate")
async def api_deduplicate_leads():
    """线索去重：按企业名称去重，保留最早录入的记录"""
    from app.database import SessionLocal
    from app.models.db_models import Lead

    db = SessionLocal()
    try:
        # 查找重复的企业名称
        from sqlalchemy import func
        duplicates = db.query(Lead.name, func.count(Lead.id).label('cnt'))\
            .group_by(Lead.name).having(func.count(Lead.id) > 1).all()

        if not duplicates:
            return {"success": True, "message": "没有重复线索", "removed": 0}

        removed = 0
        for name, cnt in duplicates:
            # 保留id最小的（最早录入），删除其余
            keep = db.query(Lead).filter(Lead.name == name).order_by(Lead.id).first()
            db.query(Lead).filter(Lead.name == name, Lead.id != keep.id).delete()
            removed += cnt - 1

        db.commit()
        return {"success": True, "message": f"已去除 {removed} 条重复线索", "removed": removed}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()
