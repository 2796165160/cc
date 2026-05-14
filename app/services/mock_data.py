"""数据服务层 - 通用数据库查询工具函数"""
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.db_models import (
    Lead, Email, EmailTemplate, EmailTask, EmailRecord,
    MaimaiContact, MaimaiTask, MaimaiRecord,
)


def _to_dict(obj):
    """将SQLAlchemy对象转为字典，None值转为空字符串防止前端null.includes()报错"""
    if obj is None:
        return {}
    return {c.key: (getattr(obj, c.key) if getattr(obj, c.key) is not None else "") for c in obj.__table__.columns}


# ========== 通用查询 ==========

def get_all_leads():
    db: Session = SessionLocal()
    try:
        leads = db.query(Lead).order_by(Lead.id).all()
        return [_to_dict(l) for l in leads]
    finally:
        db.close()


def get_recent_leads(limit=10):
    db: Session = SessionLocal()
    try:
        leads = db.query(Lead).order_by(Lead.created_at.desc()).limit(limit).all()
        return [_to_dict(l) for l in leads]
    finally:
        db.close()


# ========== 仪表盘统计（真实数据） ==========

def get_dashboard_stats():
    db: Session = SessionLocal()
    try:
        total = db.query(Lead).count()

        # 今日新增：查询 created_at 为今天的线索数
        today_str = datetime.now().strftime('%Y-%m-%d')
        today_new = db.query(Lead).filter(Lead.created_at.like(f"{today_str}%")).count()

        # 邮箱覆盖率：已匹配邮箱的线索比例
        email_rate = db.query(Lead).filter(Lead.email_matched == True).count() / total * 100 if total else 0

        # 触达转化率：已发送邮件且有回复/打开的记录比例
        total_sent = db.query(EmailRecord).filter(EmailRecord.status.in_(["已发送", "已打开", "已回复"])).count()
        total_responded = db.query(EmailRecord).filter(EmailRecord.status.in_(["已打开", "已回复"])).count()
        reach_rate = (total_responded / total_sent * 100) if total_sent else 0

        # 渠道分布
        channel_dist = {}
        for row in db.query(Lead.channel).all():
            ch = row[0]
            channel_dist[ch] = channel_dist.get(ch, 0) + 1

        # 类型分布
        type_dist = {}
        for row in db.query(Lead.type).all():
            t = row[0]
            type_dist[t] = type_dist.get(t, 0) + 1

        # 近7天线索增长趋势（真实查询）
        weekly_trend = []
        for i in range(6, -1, -1):
            d = datetime.now() - timedelta(days=i)
            day_str = d.strftime('%Y-%m-%d')
            count = db.query(Lead).filter(Lead.created_at.like(f"{day_str}%")).count()
            weekly_trend.append(count)

        return {
            "total_leads": total,
            "today_new": today_new,
            "email_rate": round(email_rate, 1),
            "reach_rate": round(reach_rate, 1),
            "channel_distribution": channel_dist,
            "type_distribution": type_dist,
            "weekly_trend": weekly_trend,
        }
    finally:
        db.close()


def get_pending_tasks():
    """从数据库查询真实的待办任务"""
    db: Session = SessionLocal()
    try:
        tasks = []
        # 待发送的邮件任务
        pending_email = db.query(EmailTask).filter(EmailTask.status == "待发送").all()
        for t in pending_email:
            tasks.append({
                "id": t.id,
                "type": "email",
                "title": f"{t.template_name} 待发送",
                "count": t.target_count - t.sent_count,
                "icon": "mail",
            })
        # 发送中的邮件任务
        sending_email = db.query(EmailTask).filter(EmailTask.status == "发送中").all()
        for t in sending_email:
            tasks.append({
                "id": t.id,
                "type": "email",
                "title": f"{t.template_name} 发送中",
                "count": t.target_count - t.sent_count,
                "icon": "send",
            })
        # 待执行的脉脉任务
        pending_maimai = db.query(MaimaiTask).filter(MaimaiTask.status == "待执行").all()
        for t in pending_maimai:
            tasks.append({
                "id": t.id,
                "type": "maimai",
                "title": f"脉脉添加 - {t.company_name} 待执行",
                "count": t.target_count - t.added_count,
                "icon": "user-plus",
            })
        # 执行中的脉脉任务
        running_maimai = db.query(MaimaiTask).filter(MaimaiTask.status == "执行中").all()
        for t in running_maimai:
            tasks.append({
                "id": t.id,
                "type": "maimai",
                "title": f"脉脉添加 - {t.company_name} 执行中",
                "count": t.target_count - t.added_count,
                "icon": "user-plus",
            })
        return tasks
    finally:
        db.close()


# ========== 官网匹配（真实数据） ==========

def get_website_matches():
    db: Session = SessionLocal()
    try:
        leads = db.query(Lead).order_by(Lead.id).all()
        results = []
        for l in leads:
            results.append({
                "id": l.id,
                "name": l.name,
                "website": l.website or "",
                "status": "已匹配" if l.website_matched else "未匹配",
                "matched_at": l.created_at or "",
            })
        return results
    finally:
        db.close()


# ========== 邮箱提取 ==========

def get_email_extracts():
    db: Session = SessionLocal()
    try:
        emails = db.query(Email).order_by(Email.id).all()
        return [_to_dict(e) for e in emails]
    finally:
        db.close()


# ========== 邮件模板 ==========

def get_email_templates():
    db: Session = SessionLocal()
    try:
        templates = db.query(EmailTemplate).order_by(EmailTemplate.id).all()
        return [_to_dict(t) for t in templates]
    finally:
        db.close()


# ========== 邮件任务 ==========

def get_email_tasks():
    db: Session = SessionLocal()
    try:
        tasks = db.query(EmailTask).order_by(EmailTask.id).all()
        return [_to_dict(t) for t in tasks]
    finally:
        db.close()


# ========== 邮件记录 ==========

def get_email_records():
    db: Session = SessionLocal()
    try:
        records = db.query(EmailRecord).order_by(EmailRecord.id).all()
        return [_to_dict(r) for r in records]
    finally:
        db.close()


# ========== 脉脉联系人 ==========

def get_maimai_contacts():
    db: Session = SessionLocal()
    try:
        contacts = db.query(MaimaiContact).order_by(MaimaiContact.id).all()
        return [_to_dict(c) for c in contacts]
    finally:
        db.close()


# ========== 脉脉任务 ==========

def get_maimai_tasks():
    db: Session = SessionLocal()
    try:
        tasks = db.query(MaimaiTask).order_by(MaimaiTask.id).all()
        return [_to_dict(t) for t in tasks]
    finally:
        db.close()


# ========== 脉脉记录 ==========

def get_maimai_records():
    db: Session = SessionLocal()
    try:
        records = db.query(MaimaiRecord).order_by(MaimaiRecord.id).all()
        return [_to_dict(r) for r in records]
    finally:
        db.close()
