"""脉脉触达路由"""
from fastapi import APIRouter, Request
from pathlib import Path
from datetime import datetime

router = APIRouter()
BASE_DIR = Path(__file__).resolve().parent.parent.parent

from fastapi.templating import Jinja2Templates
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@router.get("/maimai")
async def maimai_page(request: Request):
    from app.services.mock_data import get_maimai_contacts, get_maimai_tasks, get_maimai_records
    return templates.TemplateResponse(request, "maimai/contacts.html", {
        "contacts": get_maimai_contacts(),
        "tasks": get_maimai_tasks(),
        "records": get_maimai_records(),
        "active_page": "maimai"
    })


# ==================== 脉脉联系人 API ====================

@router.get("/api/maimai/contacts")
async def api_get_contacts(search: str = "", company: str = "", status: str = ""):
    """获取脉脉联系人列表"""
    from app.services.mock_data import get_maimai_contacts
    contacts = get_maimai_contacts()
    if search:
        contacts = [c for c in contacts if search in c.get("name", "") or
                    search in c.get("company_name", "") or search in c.get("position", "")]
    if company:
        contacts = [c for c in contacts if c.get("company_name") == company]
    if status:
        contacts = [c for c in contacts if c.get("status") == status]
    return {"success": True, "data": contacts}


@router.post("/api/maimai/contacts")
async def api_create_contact(request: Request):
    """新增脉脉联系人"""
    from app.database import SessionLocal
    from app.models.db_models import MaimaiContact

    db = SessionLocal()
    try:
        data = await request.json()
        contact = MaimaiContact(
            company_id=data.get("company_id", 0),
            company_name=data.get("company_name", ""),
            name=data.get("name", ""),
            position=data.get("position", ""),
            department=data.get("department", ""),
            status="未添加"
        )
        db.add(contact)
        db.commit()
        db.refresh(contact)
        return {"success": True, "message": "联系人已添加", "id": contact.id}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


@router.patch("/api/maimai/contacts/{contact_id}/status")
async def api_update_contact_status(contact_id: int, request: Request):
    """更新联系人状态（添加/发消息/加微信）"""
    from app.database import SessionLocal
    from app.models.db_models import MaimaiContact, MaimaiRecord

    db = SessionLocal()
    try:
        contact = db.query(MaimaiContact).filter(MaimaiContact.id == contact_id).first()
        if not contact:
            return {"success": False, "message": "联系人不存在"}

        data = await request.json()
        action = data.get("action", "")
        new_status = data.get("status", "")

        # 状态流转映射
        status_flow = {
            "添加": "已添加",
            "发消息": "已沟通",
            "加微信": "已转化",
        }

        if action in status_flow:
            new_status = status_flow[action]
        elif new_status:
            pass
        else:
            return {"success": False, "message": "无效的操作"}

        old_status = contact.status
        contact.status = new_status

        # 记录操作
        record = MaimaiRecord(
            task_id=0,
            contact_name=contact.name,
            company_name=contact.company_name,
            action=action or f"状态变更为{new_status}",
            result="成功",
            wechat_converted=(new_status == "已转化"),
            created_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        )
        db.add(record)

        db.commit()
        return {"success": True, "message": f"状态已更新为 {new_status}", "status": new_status}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


@router.post("/api/maimai/batch-add")
async def api_batch_add_contacts(request: Request):
    """批量添加脉脉联系人：将未添加状态的联系人批量标记为已添加"""
    from app.database import SessionLocal
    from app.models.db_models import MaimaiContact

    db = SessionLocal()
    try:
        data = await request.json()
        contact_ids = data.get("contact_ids", [])

        if not contact_ids:
            # 如果没有指定ID，则批量处理所有"未添加"状态的联系人
            contacts = db.query(MaimaiContact).filter(MaimaiContact.status == "未添加").all()
        else:
            contacts = db.query(MaimaiContact).filter(
                MaimaiContact.id.in_(contact_ids),
                MaimaiContact.status == "未添加"
            ).all()

        for contact in contacts:
            contact.status = "已添加"

        db.commit()
        return {"success": True, "message": f"已批量添加 {len(contacts)} 个联系人", "count": len(contacts)}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


@router.delete("/api/maimai/contacts/{contact_id}")
async def api_delete_contact(contact_id: int):
    """删除脉脉联系人"""
    from app.database import SessionLocal
    from app.models.db_models import MaimaiContact

    db = SessionLocal()
    try:
        contact = db.query(MaimaiContact).filter(MaimaiContact.id == contact_id).first()
        if not contact:
            return {"success": False, "message": "联系人不存在"}
        db.delete(contact)
        db.commit()
        return {"success": True, "message": "联系人已删除"}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


# ==================== 脉脉任务 API ====================

@router.get("/api/maimai/tasks")
async def api_get_tasks():
    """获取脉脉任务列表"""
    from app.services.mock_data import get_maimai_tasks
    return {"success": True, "data": get_maimai_tasks()}


@router.post("/api/maimai/tasks")
async def api_create_task(request: Request):
    """创建脉脉添加任务"""
    from app.database import SessionLocal
    from app.models.db_models import MaimaiTask

    db = SessionLocal()
    try:
        data = await request.json()
        company_name = data.get("company_name", "").strip()
        target_count = data.get("target_count", 0)

        if not company_name:
            return {"success": False, "message": "公司名称不能为空"}

        task = MaimaiTask(
            company_name=company_name,
            target_count=target_count,
            added_count=0,
            status="待执行",
            created_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        return {"success": True, "message": "任务已创建", "id": task.id}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


@router.post("/api/maimai/tasks/{task_id}/execute")
async def api_execute_task(task_id: int):
    """执行脉脉任务：将任务状态标记为执行中，批量处理联系人"""
    from app.database import SessionLocal
    from app.models.db_models import MaimaiTask, MaimaiContact

    db = SessionLocal()
    try:
        task = db.query(MaimaiTask).filter(MaimaiTask.id == task_id).first()
        if not task:
            return {"success": False, "message": "任务不存在"}

        task.status = "执行中"

        # 查找该公司下未添加的联系人并批量更新
        contacts = db.query(MaimaiContact).filter(
            MaimaiContact.company_name == task.company_name,
            MaimaiContact.status == "未添加"
        ).all()

        for contact in contacts:
            contact.status = "已添加"

        task.added_count = len(contacts)
        task.status = "已完成"

        db.commit()
        return {"success": True, "message": f"任务已执行，添加了 {len(contacts)} 个联系人", "added": len(contacts)}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


@router.delete("/api/maimai/tasks/{task_id}")
async def api_delete_task(task_id: int):
    """删除脉脉任务"""
    from app.database import SessionLocal
    from app.models.db_models import MaimaiTask, MaimaiRecord

    db = SessionLocal()
    try:
        task = db.query(MaimaiTask).filter(MaimaiTask.id == task_id).first()
        if not task:
            return {"success": False, "message": "任务不存在"}

        # 级联删除关联记录
        db.query(MaimaiRecord).filter(MaimaiRecord.task_id == task_id).delete()
        db.delete(task)
        db.commit()
        return {"success": True, "message": "任务已删除"}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


# ==================== 脉脉记录 API ====================

@router.get("/api/maimai/records")
async def api_get_records():
    """获取脉脉触达记录"""
    from app.services.mock_data import get_maimai_records
    return {"success": True, "data": get_maimai_records()}
