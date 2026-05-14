"""数据库初始化 - 建表 + 数据导入"""
import random
import re
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine, Base
from app.models.db_models import (
    Lead, Email, EmailTemplate, EmailTask, EmailRecord,
    MaimaiContact, MaimaiTask, MaimaiRecord,
)

# 导入所有模型确保 Base.metadata 包含所有表
import app.models.db_models  # noqa: F401


def _random_date(days_back=30):
    d = datetime.now() - timedelta(days=random.randint(0, days_back))
    return d.strftime("%Y-%m-%d")


# ========== 关键词→类型映射 ==========
_KEYWORD_TYPE_MAP = {
    "人工智能": "人工智能企业",
    "算法": "算法公司",
    "车企": "车企",
    "机器人研发": "机器人研发",
    "智能驾驶": "智能驾驶",
    "自动驾驶": "自动驾驶",
}

_VALID_FINANCING = {"A轮", "B轮", "C轮", "D轮", "E轮", "F轮", "战略融资", "已上市", "未融资", "天使轮", "Pre-A轮", "A+轮"}


def _map_keyword_to_type(keyword):
    if not keyword or not isinstance(keyword, str):
        return "其他"
    parts = [k.strip() for k in keyword.replace("，", ",").split(",")]
    for part in parts:
        for kw, type_name in _KEYWORD_TYPE_MAP.items():
            if kw in part:
                return type_name
    return "其他"


def _clean_company_name(name):
    if not name or not isinstance(name, str):
        return None
    name = name.strip()
    for suffix in ["存续", "正常", "在业", "开业", "迁入", "迁出"]:
        if name.endswith(suffix):
            name = name[:-len(suffix)]
    return name.strip() or None


def _clean_financing(val):
    if not val or not isinstance(val, str):
        return "未知"
    val = val.strip()
    if val in _VALID_FINANCING:
        return val
    for v in _VALID_FINANCING:
        if v in val:
            return v
    return "未知"


def _import_leads_from_excel(db: Session):
    """从Excel读取并清洗企业线索数据"""
    xlsx_path = Path(r"C:\Users\111\Desktop\天眼查公司清单.xlsx")
    if not xlsx_path.exists():
        print(f"[WARNING] Excel not found: {xlsx_path}, inserting fallback data")
        _insert_fallback_leads(db)
        return

    df = pd.read_excel(xlsx_path)
    leads = []
    lead_id = 20  # 模拟数据id为1-20，Excel数据从21开始
    for idx, row in df.iterrows():
        raw_name = row.get("公司名称")
        name = _clean_company_name(raw_name)
        if not name:
            continue  # 跳过公司名称为空的行
        lead_id += 1

        keyword = row.get("命中关键词", "")
        lead_type = _map_keyword_to_type(keyword)

        industry = row.get("行业", "")
        direction = f"{industry}—{keyword}" if isinstance(industry, str) and industry and isinstance(keyword, str) and keyword else (industry or keyword or "综合业务")
        if isinstance(direction, str):
            direction = direction[:80]

        website = row.get("官网")
        website = website if isinstance(website, str) and website.strip() and website.strip() != "nan" else ""
        website_matched = bool(website)

        financing = _clean_financing(row.get("最近融资轮次"))
        is_core = website_matched and financing != "未知"

        collect_time = row.get("采集时间", "")
        if isinstance(collect_time, str) and collect_time:
            created_at = collect_time[:10]
        else:
            created_at = _random_date(15)

        lead = Lead(
            id=lead_id,
            name=name,
            type=lead_type,
            financing_stage=financing,
            channel="天眼查",
            direction=direction,
            website=website,
            is_core=is_core,
            email_matched=False,
            website_matched=website_matched,
            created_at=created_at,
        )
        leads.append(lead)

    db.add_all(leads)
    db.commit()
    print(f"[DB] Imported {len(leads)} leads from Excel")


def _insert_fallback_leads(db: Session):
    db.add(Lead(
        id=21, name="示例企业", type="人工智能企业", financing_stage="未知",
        channel="天眼查", direction="人工智能", website="", is_core=False,
        email_matched=False, website_matched=False, created_at=_random_date(),
    ))
    db.commit()


def _insert_mock_leads(db: Session):
    """插入原始模拟数据 — 覆盖工商融资/招聘渠道/行业渠道/自定义筛选4种渠道"""
    mock_leads = [
        # ===== 工商融资渠道 =====
        Lead(id=1, name="深兰科技（上海）有限公司", type="人工智能企业", financing_stage="B轮",
             channel="工商融资", direction="人工智能—计算机视觉", website="www.deepblue.ai", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-04-28"),
        Lead(id=2, name="上海纵目科技有限公司", type="智能驾驶", financing_stage="E轮",
             channel="工商融资", direction="自动驾驶—泊车系统", website="www.zongmu.com", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-04-25"),
        Lead(id=3, name="深圳优必选科技股份有限公司", type="机器人研发", financing_stage="已上市",
             channel="工商融资", direction="机器人研发—人形机器人", website="www.ubtrobot.com", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-04-20"),
        Lead(id=4, name="北京地平线机器人技术研发有限公司", type="算法公司", financing_stage="战略融资",
             channel="工商融资", direction="算法—自动驾驶芯片", website="www.horizon.ai", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-04-22"),
        Lead(id=5, name="广州小鹏汽车科技有限公司", type="车企", financing_stage="已上市",
             channel="工商融资", direction="车企—新能源汽车", website="www.xiaopeng.com", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-04-18"),

        # ===== 招聘渠道 =====
        Lead(id=6, name="北京四维图新科技股份有限公司", type="智能驾驶", financing_stage="已上市",
             channel="招聘渠道", direction="智能驾驶—高精地图", website="www.navinfo.com", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-05-01"),
        Lead(id=7, name="杭州海康威视数字技术股份有限公司", type="人工智能企业", financing_stage="已上市",
             channel="招聘渠道", direction="人工智能—安防视觉", website="www.hikvision.com", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-04-30"),
        Lead(id=8, name="北京旷视科技有限公司", type="算法公司", financing_stage="D轮",
             channel="招聘渠道", direction="算法—人脸识别", website="www.megvii.com", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-04-29"),
        Lead(id=9, name="上海微创医疗机器人有限公司", type="机器人研发", financing_stage="C轮",
             channel="招聘渠道", direction="机器人研发—手术机器人", website="", is_core=False,
             email_matched=False, website_matched=False, created_at="2026-05-02"),
        Lead(id=10, name="广州文远知行科技有限公司", type="自动驾驶", financing_stage="C轮",
             channel="招聘渠道", direction="自动驾驶—L4级自动驾驶", website="www.weride.ai", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-04-27"),

        # ===== 行业渠道 =====
        Lead(id=11, name="北京禾赛科技有限公司", type="自动驾驶", financing_stage="已上市",
             channel="行业渠道", direction="自动驾驶—激光雷达", website="www.hesai.com", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-04-15"),
        Lead(id=12, name="速腾聚创科技有限公司", type="智能驾驶", financing_stage="已上市",
             channel="行业渠道", direction="智能驾驶—激光雷达", website="www.robosense.cn", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-04-16"),
        Lead(id=13, name="南京埃斯顿自动化股份有限公司", type="机器人研发", financing_stage="已上市",
             channel="行业渠道", direction="机器人研发—工业机器人", website="www.estun.com", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-04-17"),
        Lead(id=14, name="深圳奥比中光科技有限公司", type="人工智能企业", financing_stage="D轮",
             channel="行业渠道", direction="人工智能—3D视觉", website="www.orbbec.com", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-04-19"),
        Lead(id=15, name="北京车和家信息技术有限公司", type="车企", financing_stage="已上市",
             channel="行业渠道", direction="车企—理想汽车", website="www.lixiang.com", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-04-21"),

        # ===== 自定义筛选 =====
        Lead(id=16, name="上海商汤智能科技有限公司", type="人工智能企业", financing_stage="已上市",
             channel="自定义筛选", direction="人工智能—大模型", website="www.sensetime.com", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-05-03"),
        Lead(id=17, name="北京图森未来科技有限公司", type="自动驾驶", financing_stage="B轮",
             channel="自定义筛选", direction="自动驾驶—卡车自动驾驶", website="", is_core=False,
             email_matched=False, website_matched=False, created_at="2026-05-04"),
        Lead(id=18, name="深圳云天励飞技术股份有限公司", type="算法公司", financing_stage="C轮",
             channel="自定义筛选", direction="算法—边缘AI", website="www.intellif.com", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-05-01"),
        Lead(id=19, name="武汉极目智能技术有限公司", type="智能驾驶", financing_stage="A+轮",
             channel="自定义筛选", direction="智能驾驶—ADAS", website="www.jmuiot.com", is_core=False,
             email_matched=False, website_matched=True, created_at="2026-05-02"),
        Lead(id=20, name="上海节卡机器人科技有限公司", type="机器人研发", financing_stage="C轮",
             channel="自定义筛选", direction="机器人研发—协作机器人", website="www.jaka.com", is_core=True,
             email_matched=True, website_matched=True, created_at="2026-05-05"),
    ]
    db.add_all(mock_leads)
    db.commit()
    print(f"[DB] Inserted {len(mock_leads)} mock leads (4 channels)")


def _generate_emails(db: Session):
    """为有官网的线索自动生成邮箱"""
    leads = db.query(Lead).filter(Lead.website_matched == True, Lead.website != "").all()
    emails = []
    eid = 1
    for lead in leads:
        domain = lead.website.replace("www.", "").replace("http://", "").replace("https://", "").split("/")[0]
        emails.append(Email(
            id=eid, company_id=lead.id, company_name=lead.name,
            email=f"biz@{domain}", email_type="商务", source_page="联系我们", verified=True,
        ))
        eid += 1
        emails.append(Email(
            id=eid, company_id=lead.id, company_name=lead.name,
            email=f"hr@{domain}", email_type="HR", source_page="人才招聘", verified=False,
        ))
        eid += 1
    db.add_all(emails)
    db.commit()
    print(f"[DB] Generated {len(emails)} emails")


def _insert_email_templates(db: Session):
    templates = [
        EmailTemplate(id=1, name="AI数据标注服务介绍", subject="专业AI数据标注服务 — 助力您的算法训练",
                      body="尊敬的{company}团队：\n\n我们是专业的AI数据标注服务商，拥有丰富的自动驾驶、计算机视觉、NLP等领域的数据处理经验...\n\n期待与贵司合作！",
                      created_at="2026-04-15"),
        EmailTemplate(id=2, name="自动驾驶数据方案", subject="自动驾驶数据解决方案 — 2D/3D标注一站式服务",
                      body="尊敬的{company}：\n\n我们为自动驾驶企业提供全方位的数据标注解决方案，包括2D框标注、3D点云标注、语义分割等...\n\n期待进一步沟通！",
                      created_at="2026-04-20"),
        EmailTemplate(id=3, name="机器人训练数据服务", subject="机器人训练数据服务 — 高精度多模态数据标注",
                      body="尊敬的{company}：\n\n专注于机器人领域的数据标注服务，涵盖3D场景重建、力控数据标注、视觉定位数据等...\n\n欢迎了解详情！",
                      created_at="2026-05-01"),
    ]
    db.add_all(templates)
    db.commit()
    print(f"[DB] Inserted {len(templates)} email templates")


def _insert_email_tasks(db: Session):
    tasks = [
        EmailTask(id=1, template_id=1, template_name="AI数据标注服务介绍", target_count=15, sent_count=12, status="发送中", created_at="2026-05-03"),
        EmailTask(id=2, template_id=2, template_name="自动驾驶数据方案", target_count=8, sent_count=8, status="已完成", created_at="2026-04-28"),
        EmailTask(id=3, template_id=1, template_name="AI数据标注服务介绍", target_count=10, sent_count=0, status="待发送", created_at="2026-05-06"),
    ]
    db.add_all(tasks)
    db.commit()
    print(f"[DB] Inserted {len(tasks)} email tasks")


def _insert_email_records(db: Session):
    records = [
        EmailRecord(id=1, task_id=1, company_name="深兰科技（上海）有限公司", recipient="biz@deepblue.ai", sent_at="2026-05-03 09:15", status="已打开", open_rate="2次"),
        EmailRecord(id=2, task_id=1, company_name="上海纵目科技有限公司", recipient="hr@zongmu.com", sent_at="2026-05-03 09:16", status="已发送", open_rate="-"),
        EmailRecord(id=3, task_id=2, company_name="北京地平线机器人技术研发有限公司", recipient="biz@horizon.ai", sent_at="2026-04-28 10:00", status="已回复", open_rate="3次"),
        EmailRecord(id=4, task_id=1, company_name="杭州海康威视数字技术股份有限公司", recipient="biz@hikvision.com", sent_at="2026-05-03 09:20", status="已打开", open_rate="1次"),
        EmailRecord(id=5, task_id=1, company_name="北京旷视科技有限公司", recipient="hr@megvii.com", sent_at="2026-05-03 09:22", status="未打开", open_rate="-"),
        EmailRecord(id=6, task_id=2, company_name="广州文远知行科技有限公司", recipient="biz@weride.ai", sent_at="2026-04-28 10:05", status="已回复", open_rate="5次"),
        EmailRecord(id=7, task_id=1, company_name="深圳优必选科技股份有限公司", recipient="biz@ubtrobot.com", sent_at="2026-05-03 09:30", status="已发送", open_rate="-"),
        EmailRecord(id=8, task_id=2, company_name="北京禾赛科技有限公司", recipient="hr@hesai.com", sent_at="2026-04-28 10:10", status="已打开", open_rate="2次"),
        EmailRecord(id=9, task_id=1, company_name="广州小鹏汽车科技有限公司", recipient="biz@xiaopeng.com", sent_at="2026-05-03 09:35", status="已回复", open_rate="4次"),
        EmailRecord(id=10, task_id=2, company_name="上海商汤智能科技有限公司", recipient="biz@sensetime.com", sent_at="2026-04-28 10:15", status="已打开", open_rate="6次"),
    ]
    db.add_all(records)
    db.commit()
    print(f"[DB] Inserted {len(records)} email records")


def _insert_maimai_contacts(db: Session):
    leads = db.query(Lead).all()
    if len(leads) < 6:
        return
    contacts = [
        MaimaiContact(id=1, company_id=leads[0].id, company_name=leads[0].name, name="张明远", position="技术总监", department="研发部", status="已沟通"),
        MaimaiContact(id=2, company_id=leads[0].id, company_name=leads[0].name, name="李思涵", position="数据标注经理", department="数据部", status="已添加"),
        MaimaiContact(id=3, company_id=leads[1].id, company_name=leads[1].name, name="陈丽华", position="商务总监", department="商务合作部", status="已转化"),
        MaimaiContact(id=4, company_id=leads[2].id, company_name=leads[2].name, name="王建国", position="算法工程师", department="算法部", status="已沟通"),
        MaimaiContact(id=5, company_id=leads[3].id, company_name=leads[3].name, name="赵晓薇", position="产品经理", department="产品部", status="已添加"),
        MaimaiContact(id=6, company_id=leads[4].id, company_name=leads[4].name, name="刘志强", position="CTO", department="技术部", status="已转化"),
        MaimaiContact(id=7, company_id=leads[5].id, company_name=leads[5].name, name="孙晓芳", position="数据总监", department="数据中心", status="已沟通"),
        MaimaiContact(id=8, company_id=leads[0].id, company_name=leads[0].name, name="周明辉", position="采购经理", department="采购部", status="已添加"),
    ]
    db.add_all(contacts)
    db.commit()
    print(f"[DB] Inserted {len(contacts)} maimai contacts")


def _insert_maimai_tasks(db: Session):
    leads = db.query(Lead).limit(2).all()
    if len(leads) < 2:
        return
    tasks = [
        MaimaiTask(id=1, company_name=leads[0].name, target_count=5, added_count=3, status="执行中", created_at="2026-05-02"),
        MaimaiTask(id=2, company_name=leads[1].name, target_count=4, added_count=4, status="已完成", created_at="2026-04-25"),
    ]
    db.add_all(tasks)
    db.commit()
    print(f"[DB] Inserted {len(tasks)} maimai tasks")


def _insert_maimai_records(db: Session):
    leads = db.query(Lead).all()
    if len(leads) < 2:
        return
    records = [
        MaimaiRecord(id=1, task_id=1, contact_name="张明远", company_name=leads[0].name, action="添加好友", result="成功", wechat_converted=True, created_at="2026-05-02 10:30"),
        MaimaiRecord(id=2, task_id=1, contact_name="张明远", company_name=leads[0].name, action="发送消息", result="成功", wechat_converted=False, created_at="2026-05-03 14:20"),
        MaimaiRecord(id=3, task_id=2, contact_name="陈丽华", company_name=leads[1].name, action="添加好友", result="成功", wechat_converted=True, created_at="2026-04-25 11:00"),
        MaimaiRecord(id=4, task_id=1, contact_name="李思涵", company_name=leads[0].name, action="添加好友", result="成功", wechat_converted=False, created_at="2026-05-02 11:00"),
        MaimaiRecord(id=5, task_id=1, contact_name="王建国", company_name=leads[2].name if len(leads) > 2 else leads[0].name, action="发送消息", result="成功", wechat_converted=False, created_at="2026-05-03 15:00"),
        MaimaiRecord(id=6, task_id=2, contact_name="赵晓薇", company_name=leads[3].name if len(leads) > 3 else leads[1].name, action="添加好友", result="成功", wechat_converted=True, created_at="2026-04-26 09:30"),
        MaimaiRecord(id=7, task_id=1, contact_name="刘志强", company_name=leads[4].name if len(leads) > 4 else leads[0].name, action="发送消息", result="成功", wechat_converted=False, created_at="2026-05-04 10:00"),
        MaimaiRecord(id=8, task_id=2, contact_name="孙晓芳", company_name=leads[5].name if len(leads) > 5 else leads[1].name, action="添加好友", result="已忽略", wechat_converted=False, created_at="2026-04-27 14:00"),
    ]
    db.add_all(records)
    db.commit()
    print(f"[DB] Inserted {len(records)} maimai records")


def init_db():
    """初始化数据库：建表 + 导入初始数据"""
    # 建表
    Base.metadata.create_all(bind=engine)
    print("[DB] Tables created")

    db = SessionLocal()
    try:
        # 检查是否已有数据
        lead_count = db.query(Lead).count()
        if lead_count > 0:
            print(f"[DB] Database already has {lead_count} leads, skipping initialization")
            return

        print("[DB] Initializing database with seed data...")
        _insert_mock_leads(db)
        _import_leads_from_excel(db)
        _generate_emails(db)
        _insert_email_templates(db)
        _insert_email_tasks(db)
        _insert_email_records(db)
        _insert_maimai_contacts(db)
        _insert_maimai_tasks(db)
        _insert_maimai_records(db)
        print("[DB] Initialization complete!")
    finally:
        db.close()
