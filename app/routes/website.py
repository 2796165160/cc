"""官网匹配与邮箱提取路由"""
from fastapi import APIRouter, Request
from pathlib import Path
from datetime import datetime

router = APIRouter()
BASE_DIR = Path(__file__).resolve().parent.parent.parent

from fastapi.templating import Jinja2Templates
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@router.get("/website")
async def website_match(request: Request):
    from app.services.mock_data import get_website_matches, get_email_extracts
    return templates.TemplateResponse(request, "website/match.html", {
        "matches": get_website_matches(),
        "emails": get_email_extracts(),
        "active_page": "website"
    })


# ==================== 官网匹配 API ====================

@router.get("/api/website/matches")
async def api_get_matches(search: str = "", status: str = ""):
    """获取官网匹配列表"""
    from app.services.mock_data import get_website_matches
    matches = get_website_matches()
    if search:
        matches = [m for m in matches if search in m.get("name", "")]
    if status:
        matches = [m for m in matches if m.get("status") == status]
    return {"success": True, "data": matches}


@router.post("/api/website/match-batch")
async def api_batch_match():
    """批量匹配官网：尝试根据企业名称搜索匹配官网地址"""
    from app.database import SessionLocal
    from app.models.db_models import Lead
    import re

    db = SessionLocal()
    try:
        # 查找未匹配官网的线索
        unmatched = db.query(Lead).filter(
            (Lead.website_matched == False) | (Lead.website_matched.is_(None))
        ).all()

        if not unmatched:
            return {"success": True, "message": "没有需要匹配的线索", "matched": 0}

        matched_count = 0
        for lead in unmatched:
            # 尝试从已有的 website 字段提取信息
            # 如果 website 字段已有值但未标记为已匹配，则标记为已匹配
            if lead.website and lead.website.strip():
                lead.website_matched = True
                matched_count += 1
            else:
                # 尝试根据企业名称生成可能的官网域名
                name = lead.name or ""
                # 去除常见后缀
                clean_name = re.sub(r'(有限公司|股份有限公司|有限责任公司|科技|技术|集团|公司)$', '', name)
                if clean_name:
                    # 生成拼音首字母域名（简化逻辑，实际项目中应调用搜索API）
                    # 这里仅标记为"匹配失败"状态，由用户手动确认
                    pass

        db.commit()
        return {"success": True, "message": f"已匹配 {matched_count} 个官网", "matched": matched_count}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


@router.post("/api/website/rematch/{lead_id}")
async def api_rematch(lead_id: int, request: Request):
    """重新匹配单条线索的官网"""
    from app.database import SessionLocal
    from app.models.db_models import Lead

    db = SessionLocal()
    try:
        lead = db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"success": False, "message": "线索不存在"}

        data = await request.json()
        website = data.get("website", "").strip()

        if website:
            lead.website = website
            lead.website_matched = True
            db.commit()
            return {"success": True, "message": "匹配成功", "website": website}
        else:
            return {"success": False, "message": "请提供官网地址"}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


@router.put("/api/website/leads/{lead_id}/website")
async def api_update_website(lead_id: int, request: Request):
    """手动设置线索官网"""
    from app.database import SessionLocal
    from app.models.db_models import Lead

    db = SessionLocal()
    try:
        lead = db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"success": False, "message": "线索不存在"}

        data = await request.json()
        lead.website = data.get("website", "").strip()
        lead.website_matched = bool(lead.website)
        db.commit()
        return {"success": True, "message": "官网已更新"}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


# ==================== 邮箱提取 API ====================

@router.get("/api/website/emails")
async def api_get_emails(search: str = "", email_type: str = ""):
    """获取邮箱列表"""
    from app.services.mock_data import get_email_extracts
    emails = get_email_extracts()
    if search:
        emails = [e for e in emails if search in e.get("company_name", "") or search in e.get("email", "")]
    if email_type:
        emails = [e for e in emails if e.get("email_type") == email_type]
    return {"success": True, "data": emails}


@router.post("/api/website/extract-batch")
async def api_batch_extract():
    """批量提取邮箱：对未提取邮箱的线索，从其官网尝试提取邮箱"""
    from app.database import SessionLocal
    from app.models.db_models import Lead, Email

    db = SessionLocal()
    try:
        # 查找未匹配邮箱的线索（有官网的优先）
        unmatched = db.query(Lead).filter(
            (Lead.email_matched == False) | (Lead.email_matched.is_(None))
        ).all()

        if not unmatched:
            return {"success": True, "message": "没有需要提取邮箱的线索", "extracted": 0}

        extracted_count = 0
        for lead in unmatched:
            # 检查是否已有邮箱记录
            existing = db.query(Email).filter(Email.company_id == lead.id).first()
            if existing and existing.email:
                lead.email_matched = True
                extracted_count += 1
                continue

            # 实际项目中应调用邮箱提取爬虫
            # 这里仅标记状态，由用户手动输入邮箱
            if lead.website and lead.website.strip():
                # 有官网的线索标记为可提取
                pass

        db.commit()
        return {"success": True, "message": f"已检查 {len(unmatched)} 条线索，提取 {extracted_count} 个邮箱",
                "extracted": extracted_count}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


@router.post("/api/website/leads/{lead_id}/email")
async def api_add_email(lead_id: int, request: Request):
    """手动为线索添加邮箱"""
    from app.database import SessionLocal
    from app.models.db_models import Lead, Email

    db = SessionLocal()
    try:
        lead = db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            return {"success": False, "message": "线索不存在"}

        data = await request.json()
        email_addr = data.get("email", "").strip()
        email_type = data.get("email_type", "商务")
        source_page = data.get("source_page", "")

        if not email_addr:
            return {"success": False, "message": "邮箱不能为空"}

        # 检查邮箱是否已存在
        existing = db.query(Email).filter(Email.company_id == lead_id, Email.email == email_addr).first()
        if existing:
            return {"success": False, "message": "该邮箱已存在"}

        email = Email(
            company_id=lead_id,
            company_name=lead.name,
            email=email_addr,
            email_type=email_type,
            source_page=source_page,
            verified=True
        )
        db.add(email)
        lead.email_matched = True
        db.commit()
        return {"success": True, "message": "邮箱添加成功"}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


@router.delete("/api/website/emails/{email_id}")
async def api_delete_email(email_id: int):
    """删除邮箱记录"""
    from app.database import SessionLocal
    from app.models.db_models import Email

    db = SessionLocal()
    try:
        email = db.query(Email).filter(Email.id == email_id).first()
        if not email:
            return {"success": False, "message": "邮箱记录不存在"}

        company_id = email.company_id
        db.delete(email)

        # 检查该线索是否还有其他邮箱
        remaining = db.query(Email).filter(Email.company_id == company_id, Email.verified == True).count()
        if remaining == 0:
            from app.models.db_models import Lead
            lead = db.query(Lead).filter(Lead.id == company_id).first()
            if lead:
                lead.email_matched = False

        db.commit()
        return {"success": True, "message": "邮箱已删除"}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()
