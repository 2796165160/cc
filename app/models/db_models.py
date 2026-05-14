"""SQLAlchemy ORM 模型 - 8张数据表"""
from sqlalchemy import Column, Integer, String, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class Lead(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    type = Column(String(50), nullable=False, default="其他")
    financing_stage = Column(String(50), default="未知")
    channel = Column(String(50), nullable=False, default="天眼查")
    direction = Column(String(200), default="")
    website = Column(String(300), default="")
    is_core = Column(Boolean, default=False)
    email_matched = Column(Boolean, default=False)
    website_matched = Column(Boolean, default=False)
    created_at = Column(String(20), default="")

    emails = relationship("Email", back_populates="lead")
    maimai_contacts = relationship("MaimaiContact", back_populates="lead")


class Email(Base):
    __tablename__ = "emails"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("leads.id"), nullable=False)
    company_name = Column(String(200), nullable=False)
    email = Column(String(200), nullable=False)
    email_type = Column(String(50), default="商务")
    source_page = Column(String(100), default="")
    verified = Column(Boolean, default=False)

    lead = relationship("Lead", back_populates="emails")


class SmtpConfig(Base):
    __tablename__ = "smtp_config"

    id = Column(Integer, primary_key=True, index=True)
    host = Column(String(200), nullable=False, default="smtp.qq.com")
    port = Column(Integer, nullable=False, default=587)
    username = Column(String(200), nullable=False)
    password = Column(String(500), nullable=False)  # base64编码存储
    sender_name = Column(String(100), default="")
    use_tls = Column(Boolean, default=True)
    is_default = Column(Boolean, default=True)
    created_at = Column(String(20), default="")


class EmailTemplate(Base):
    __tablename__ = "email_templates"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    subject = Column(String(300), nullable=False)
    body = Column(String(2000), nullable=False)
    created_at = Column(String(20), default="")

    tasks = relationship("EmailTask", back_populates="template")


class EmailTask(Base):
    __tablename__ = "email_tasks"

    id = Column(Integer, primary_key=True, index=True)
    template_id = Column(Integer, ForeignKey("email_templates.id"), nullable=False)
    template_name = Column(String(200), nullable=False)
    target_count = Column(Integer, default=0)
    sent_count = Column(Integer, default=0)
    status = Column(String(50), default="待发送")
    created_at = Column(String(20), default="")

    template = relationship("EmailTemplate", back_populates="tasks")
    records = relationship("EmailRecord", back_populates="task")


class EmailRecord(Base):
    __tablename__ = "email_records"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("email_tasks.id"), nullable=False)
    company_name = Column(String(200), nullable=False)
    recipient = Column(String(200), nullable=False)
    subject = Column(String(500), default="")
    sent_at = Column(String(30), default="")
    status = Column(String(50), default="已发送")
    error_message = Column(String(500), default="")
    open_rate = Column(String(50), default="-")

    task = relationship("EmailTask", back_populates="records")


class MaimaiContact(Base):
    __tablename__ = "maimai_contacts"

    id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("leads.id"), nullable=False)
    company_name = Column(String(200), nullable=False)
    name = Column(String(100), nullable=False)
    position = Column(String(100), nullable=False)
    department = Column(String(100), default="")
    status = Column(String(50), default="未添加")

    lead = relationship("Lead", back_populates="maimai_contacts")


class MaimaiTask(Base):
    __tablename__ = "maimai_tasks"

    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String(200), nullable=False)
    target_count = Column(Integer, default=0)
    added_count = Column(Integer, default=0)
    status = Column(String(50), default="待执行")
    created_at = Column(String(20), default="")

    records = relationship("MaimaiRecord", back_populates="task")


class MaimaiRecord(Base):
    __tablename__ = "maimai_records"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("maimai_tasks.id"), nullable=False)
    contact_name = Column(String(100), nullable=False)
    company_name = Column(String(200), nullable=False)
    action = Column(String(100), default="")
    result = Column(String(50), default="")
    wechat_converted = Column(Boolean, default=False)
    created_at = Column(String(30), default="")

    task = relationship("MaimaiTask", back_populates="records")
