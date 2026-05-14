"""邮件触达路由 - 完整邮件发送功能"""
from fastapi import APIRouter, Request, HTTPException
from pathlib import Path
from datetime import datetime

router = APIRouter()
BASE_DIR = Path(__file__).resolve().parent.parent.parent

from fastapi.templating import Jinja2Templates
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@router.get("/email")
async def email_page(request: Request):
    from app.services.mock_data import get_email_templates, get_email_tasks, get_email_records
    return templates.TemplateResponse(request, "email/templates.html", {
        "templates": get_email_templates(),
        "tasks": get_email_tasks(),
        "records": get_email_records(),
        "active_page": "email"
    })


# ==================== SMTP 配置管理 ====================

@router.get("/api/smtp/config")
async def get_smtp_config_api():
    """获取当前SMTP配置（密码脱敏）"""
    from app.services.email_service import get_smtp_config
    config = get_smtp_config()
    if not config:
        return {"success": True, "data": None, "message": "未配置SMTP"}
    # 移除内部字段
    data = {k: v for k, v in config.items() if not k.startswith("_")}
    return {"success": True, "data": data}


@router.post("/api/smtp/config")
async def save_smtp_config_api(request: Request):
    """保存SMTP配置"""
    from app.services.email_service import save_smtp_config
    data = await request.json()
    host = data.get("host", "")
    port = data.get("port", 587)
    username = data.get("username", "")
    password = data.get("password", "")
    sender_name = data.get("sender_name", "")
    use_tls = data.get("use_tls", True)

    if not host or not username:
        return {"success": False, "message": "SMTP主机和账号不能为空"}

    result = save_smtp_config(host, port, username, password, sender_name, use_tls)
    return result


@router.post("/api/smtp/test")
async def test_smtp_connection_api(request: Request):
    """测试SMTP连接"""
    from app.services.email_service import test_smtp_connection
    data = await request.json()

    # 如果传了完整配置，测试该配置；否则测试已保存的配置
    if data.get("host"):
        return test_smtp_connection(
            host=data.get("host"),
            port=data.get("port", 587),
            username=data.get("username", ""),
            password=data.get("password", "")
        )
    else:
        return test_smtp_connection()


# ==================== 邮件模板 CRUD ====================

@router.get("/api/email/templates")
async def get_templates():
    """获取邮件模板列表"""
    from app.database import SessionLocal
    from app.models.db_models import EmailTemplate
    from app.services.mock_data import _to_dict

    db = SessionLocal()
    try:
        templates = db.query(EmailTemplate).order_by(EmailTemplate.id).all()
        return {"success": True, "data": [_to_dict(t) for t in templates]}
    finally:
        db.close()


@router.post("/api/email/templates")
async def create_template(request: Request):
    """新建邮件模板"""
    from app.database import SessionLocal
    from app.models.db_models import EmailTemplate

    data = await request.json()
    name = data.get("name", "").strip()
    subject = data.get("subject", "").strip()
    body = data.get("body", "").strip()

    if not name or not subject:
        return {"success": False, "message": "模板名称和主题不能为空"}

    db = SessionLocal()
    try:
        template = EmailTemplate(
            name=name,
            subject=subject,
            body=body,
            created_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        )
        db.add(template)
        db.commit()
        db.refresh(template)
        return {"success": True, "data": {"id": template.id, "name": template.name}}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


@router.put("/api/email/templates/{template_id}")
async def update_template(template_id: int, request: Request):
    """编辑邮件模板"""
    from app.database import SessionLocal
    from app.models.db_models import EmailTemplate

    data = await request.json()
    db = SessionLocal()
    try:
        template = db.query(EmailTemplate).filter(EmailTemplate.id == template_id).first()
        if not template:
            return {"success": False, "message": "模板不存在"}

        if data.get("name"):
            template.name = data["name"].strip()
        if data.get("subject"):
            template.subject = data["subject"].strip()
        if "body" in data:
            template.body = data["body"].strip()

        db.commit()
        return {"success": True, "message": "模板已更新"}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


@router.delete("/api/email/templates/{template_id}")
async def delete_template(template_id: int):
    """删除邮件模板"""
    from app.database import SessionLocal
    from app.models.db_models import EmailTemplate

    db = SessionLocal()
    try:
        template = db.query(EmailTemplate).filter(EmailTemplate.id == template_id).first()
        if not template:
            return {"success": False, "message": "模板不存在"}
        db.delete(template)
        db.commit()
        return {"success": True, "message": "模板已删除"}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


# ==================== 邮件发送 ====================

@router.post("/api/email/send")
async def send_email(request: Request):
    """发送单封邮件"""
    from app.services.email_service import send_single_email

    data = await request.json()
    to = data.get("to", "").strip()
    subject = data.get("subject", "").strip()
    body = data.get("body", "")
    company_name = data.get("company_name", "")
    cc = data.get("cc", "")

    if not to or not subject:
        return {"success": False, "message": "收件人和主题不能为空"}

    result = send_single_email(to=to, subject=subject, body=body,
                               company_name=company_name, cc=cc)
    return result


@router.post("/api/email/send-batch")
async def send_batch_email(request: Request):
    """批量发送邮件"""
    import asyncio
    from app.services.email_service import send_batch_emails
    from app.database import SessionLocal
    from app.models.db_models import EmailTask, Lead, Email

    data = await request.json()
    lead_ids = data.get("lead_ids", [])
    subject = data.get("subject", "").strip()
    body = data.get("body", "")
    template_id = data.get("template_id", 0)

    if not lead_ids or not subject:
        return {"success": False, "message": "请选择收件人并填写主题"}

    # 创建发送任务
    db = SessionLocal()
    task_id = 0
    try:
        task = EmailTask(
            template_id=template_id,
            template_name=f"批量发送 - {subject[:20]}",
            target_count=len(lead_ids),
            sent_count=0,
            status="发送中",
            created_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        task_id = task.id
    except Exception as e:
        db.rollback()
        return {"success": False, "message": f"创建任务失败: {str(e)}"}
    finally:
        db.close()

    # 查询收件人信息
    recipients = []
    db = SessionLocal()
    try:
        for lead_id in lead_ids:
            lead = db.query(Lead).filter(Lead.id == lead_id).first()
            email_record = db.query(Email).filter(
                Email.company_id == lead_id, Email.verified == True
            ).first()
            if lead and email_record:
                recipients.append({
                    "id": lead.id,
                    "name": lead.name,
                    "email": email_record.email
                })
    finally:
        db.close()

    # 在后台线程中执行批量发送（避免阻塞）
    from concurrent.futures import ThreadPoolExecutor
    executor = ThreadPoolExecutor(max_workers=1)

    def _do_batch():
        return send_batch_emails(recipients, subject, body, task_id=task_id)

    future = executor.submit(_do_batch)

    return {
        "success": True,
        "message": f"批量发送任务已创建，共 {len(recipients)} 位收件人",
        "task_id": task_id,
        "total": len(recipients)
    }


@router.post("/api/email/retry/{record_id}")
async def retry_email(record_id: int):
    """重试发送失败的邮件"""
    from app.services.email_service import retry_email
    return retry_email(record_id)


# ==================== 发送任务管理 ====================

@router.get("/api/email/tasks")
async def get_email_tasks():
    """获取发送任务列表"""
    from app.database import SessionLocal
    from app.models.db_models import EmailTask
    from app.services.mock_data import _to_dict

    db = SessionLocal()
    try:
        tasks = db.query(EmailTask).order_by(EmailTask.id).all()
        return {"success": True, "data": [_to_dict(t) for t in tasks]}
    finally:
        db.close()


@router.get("/api/email/tasks/{task_id}")
async def get_task_detail(task_id: int):
    """获取任务详情和进度"""
    from app.database import SessionLocal
    from app.models.db_models import EmailTask
    from app.services.mock_data import _to_dict

    db = SessionLocal()
    try:
        task = db.query(EmailTask).filter(EmailTask.id == task_id).first()
        if not task:
            return {"success": False, "message": "任务不存在"}
        return {"success": True, "data": _to_dict(task)}
    finally:
        db.close()


# ==================== 发送记录 ====================

@router.get("/api/email/records")
async def get_email_records():
    """获取发送记录列表"""
    from app.database import SessionLocal
    from app.models.db_models import EmailRecord
    from app.services.mock_data import _to_dict

    db = SessionLocal()
    try:
        records = db.query(EmailRecord).order_by(EmailRecord.id).all()
        return {"success": True, "data": [_to_dict(r) for r in records]}
    finally:
        db.close()
