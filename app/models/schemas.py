"""Pydantic数据模型"""
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class CompanyLead(BaseModel):
    id: int
    name: str
    type: str  # 人工智能企业/算法公司/自动驾驶/车企/机器人研发
    financing_stage: Optional[str] = None
    channel: str  # 工商融资/招聘/行业/自定义
    direction: str  # 发展方向
    website: Optional[str] = None
    is_core: bool = False
    created_at: str
    email_matched: bool = False
    website_matched: bool = False


class EmailInfo(BaseModel):
    id: int
    company_id: int
    company_name: str
    email: str
    email_type: str  # 商务/HR/技术
    source_page: str
    verified: bool = False


class SmtpConfig(BaseModel):
    id: int
    host: str
    port: int
    username: str
    password: str  # 返回时脱敏
    sender_name: Optional[str] = None
    use_tls: bool = True
    is_default: bool = True
    created_at: str


class EmailTemplate(BaseModel):
    id: int
    name: str
    subject: str
    body: str
    created_at: str


class EmailTask(BaseModel):
    id: int
    template_id: int
    template_name: str
    target_count: int
    sent_count: int = 0
    status: str  # 待发送/发送中/已完成
    created_at: str


class EmailRecord(BaseModel):
    id: int
    task_id: int
    company_name: str
    recipient: str
    subject: Optional[str] = None
    sent_at: str
    status: str  # 已发送/已打开/已回复/发送失败
    error_message: Optional[str] = None
    open_rate: Optional[str] = None


class MaimaiContact(BaseModel):
    id: int
    company_id: int
    company_name: str
    name: str
    position: str
    department: Optional[str] = None
    status: str  # 未添加/已添加/已沟通/已转化


class MaimaiTask(BaseModel):
    id: int
    company_name: str
    target_count: int
    added_count: int = 0
    status: str  # 待执行/执行中/已完成
    created_at: str


class MaimaiRecord(BaseModel):
    id: int
    contact_name: str
    company_name: str
    action: str  # 添加好友/发送消息/引导加微信
    result: str  # 成功/失败/待确认
    wechat_converted: bool = False
    created_at: str
