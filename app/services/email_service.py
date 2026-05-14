"""邮件发送服务层 - 封装SMTP连接、发送、重试逻辑"""
import smtplib
import base64
import time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from typing import Optional, Tuple

from app.database import SessionLocal
from app.models.db_models import SmtpConfig, EmailRecord, EmailTask


def _encode_password(password: str) -> str:
    """简单编码密码（base64），避免明文存储"""
    return base64.b64encode(password.encode('utf-8')).decode('utf-8')


def _decode_password(encoded: str) -> str:
    """解码密码"""
    try:
        return base64.b64decode(encoded.encode('utf-8')).decode('utf-8')
    except Exception:
        return encoded  # 如果不是base64，直接返回（兼容旧数据）


def _rfc2047_encode(text: str) -> str:
    """RFC 2047 编码非 ASCII 字符的发件人名称，防止 QQ 等邮箱拒绝

    纯 ASCII 字符直接返回原文本，需要编码时返回 =?UTF-8?B?...?= 格式
    例如："企业服务团队" -> "=?UTF-8?B?5Lyq5Lia5aa75Z+65aW9?="
    """
    try:
        text.encode('ascii')  # 纯 ASCII 不需要编码
        return text
    except UnicodeEncodeError:
        encoded = base64.b64encode(text.encode('utf-8')).decode('ascii')
        return f"=?UTF-8?B?{encoded}?="


def _wrap_html_body(body: str, sender_name: str = "") -> str:
    """将邮件正文包装为美观的 HTML 邮件模板

    如果 body 已经是完整的 HTML 文档（包含 <html> 或 <!DOCTYPE>），则直接返回。
    否则将其嵌入到一个精心设计的邮件模板中。
    """
    stripped = body.strip()
    # 已经是完整 HTML 文档则不再包装
    if stripped.lower().startswith("<!doctype") or stripped.lower().startswith("<html"):
        return body

    # 获取发件人名称，用于页脚
    footer_name = sender_name or "本邮件由系统自动发送"
    current_year = datetime.now().year

    template = """<!DOCTYPE html>
<html lang="zh-CN" xmlns="http://www.w3.org/1999/xhtml" xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta http-equiv="X-UA-Compatible" content="IE=edge">
<title>商务合作函</title>
<!--[if mso]>
<xml>
  <o:OfficeDocumentSettings><o:PixelsPerInch>96</o:PixelsPerInch></o:OfficeDocumentSettings>
</xml>
<![endif]-->
<style type="text/css">
  /* ===== CSS动画渐进增强 ===== */
  /* 仅支持动画的客户端（Apple Mail/iOS Mail/Thunderbird）会看到信封自动打开效果 */
  /* 不支持动画的客户端（Gmail/Outlook）会直接显示信件内容，信封自动隐藏 */

  /* 信封场景：默认显示，动画后自动隐藏 */
  .env-scene {
    display: block;
    text-align: center;
    padding: 40px 20px;
  }
  /* 信件场景：默认显示（确保不支持动画的客户端也能看到内容） */
  .letter-section {
    display: block;
  }

  /* ===== 动画支持检测 ===== */
  @keyframes envOpenCheck {
    from { opacity: 1; }
    to { opacity: 0; }
  }
  @keyframes letterReveal {
    from { opacity: 0; transform: translateY(30px); }
    to { opacity: 1; transform: translateY(0); }
  }
  @keyframes sealPulse {
    0%, 100% { opacity: 0.7; }
    50% { opacity: 1; }
  }
  @keyframes flapOpen {
    0% { transform: scaleY(1); opacity: 1; }
    60% { transform: scaleY(0); opacity: 1; }
    100% { transform: scaleY(0); opacity: 0; }
  }
  @keyframes sceneFadeOut {
    0% { max-height: 500px; opacity: 1; overflow: hidden; }
    80% { max-height: 500px; opacity: 0; }
    100% { max-height: 0; opacity: 0; overflow: hidden; padding: 0; margin: 0; }
  }

  /* 渐进增强：支持动画的客户端播放信封打开效果 */
  @media screen and (min-width: 0px) {
    .env-scene {
      animation: sceneFadeOut 2.5s ease 2.5s forwards;
    }
    .env-flap {
      animation: flapOpen 0.8s ease 0.8s forwards;
      transform-origin: top center;
    }
    .env-seal-icon {
      animation: sealPulse 1.5s ease-in-out infinite;
      display: inline-block;
    }
    .letter-section {
      animation: letterReveal 0.8s ease 3.2s both;
    }
  }

  /* 减少动画偏好 */
  @media (prefers-reduced-motion: reduce) {
    .env-scene { animation: none !important; display: none !important; }
    .letter-section { animation: none !important; opacity: 1 !important; }
  }
</style>
</head>
<body style="margin:0; padding:0; background-color:#0D1B2A; -webkit-text-size-adjust:100%; -ms-text-size-adjust:100%;">

<!-- ===== 信封场景（渐进增强：有动画的客户端看到打开效果，无动画的客户端自动隐藏） ===== -->
<div class="env-scene" style="background-color:#0D1B2A;">

  <!-- 信封标题 -->
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin-bottom:30px;">
    <tr>
      <td align="center" style="font-family:Georgia,'Noto Serif SC','SimSun',serif; color:#C9A96E; font-size:14px; letter-spacing:8px; opacity:0.7;">
        商 务 合 作 函
      </td>
    </tr>
  </table>

  <!-- 信封主体 -->
  <table role="presentation" width="400" cellpadding="0" cellspacing="0" border="0" align="center" style="max-width:400px; width:100%;">
    <tr>
      <td align="center" style="padding:0 10px;">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color:#162838; border:1px solid #2A4060; border-radius:6px; box-shadow:0 8px 30px rgba(0,0,0,0.4);">

          <!-- 信封盖（三角区域） -->
          <tr class="env-flap">
            <td align="center" style="padding:0; height:80px; background-color:#1B2D45; border-bottom:1px solid #243B55; border-radius:6px 6px 0 0;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                <tr>
                  <td width="50%" style="border-right:60px solid #1B2D45; border-bottom:60px solid #162838; font-size:0; line-height:0;">&nbsp;</td>
                  <td width="50%" style="border-left:60px solid #1B2D45; border-bottom:60px solid #162838; font-size:0; line-height:0;">&nbsp;</td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- 蜡封 + 地址行 -->
          <tr>
            <td align="center" style="padding:20px 0 30px;">
              <!-- 蜡封 -->
              <table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center" style="margin-bottom:16px;">
                <tr>
                  <td align="center" width="56" height="56" style="background:radial-gradient(circle at 35% 35%, #DFC088, #C9A96E, #8B7340); border-radius:50%; color:#0D1B2A; font-size:22px; line-height:56px; text-align:center; box-shadow:0 3px 12px rgba(201,169,110,0.4), 0 0 0 2px rgba(201,169,110,0.2);">
                    <span class="env-seal-icon">&#129309;</span>
                  </td>
                </tr>
              </table>
              <!-- 地址行装饰 -->
              <table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center">
                <tr><td style="width:120px; height:1px; background-color:#2A4060; font-size:0; line-height:0;">&nbsp;</td></tr>
                <tr><td style="height:6px; font-size:0; line-height:0;">&nbsp;</td></tr>
                <tr><td style="width:90px; height:1px; background-color:#2A4060; font-size:0; line-height:0;">&nbsp;</td></tr>
                <tr><td style="height:6px; font-size:0; line-height:0;">&nbsp;</td></tr>
                <tr><td style="width:60px; height:1px; background-color:#2A4060; font-size:0; line-height:0;">&nbsp;</td></tr>
              </table>
            </td>
          </tr>

        </table>
      </td>
    </tr>
  </table>

  <!-- 提示文字 -->
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin-top:24px;">
    <tr>
      <td align="center" style="font-family:Arial,Helvetica,sans-serif; color:#C9A96E; font-size:12px; letter-spacing:3px; opacity:0.5;">
        &#9993; 即将开启合作函 &#9993;
      </td>
    </tr>
  </table>

</div>
<!-- ===== 信封场景结束 ===== -->


<!-- ===== 信件内容 ===== -->
<div class="letter-section" style="background-color:#0D1B2A; padding:10px 16px 40px;">

  <!-- 外层居中容器 -->
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" align="center">
    <tr>
      <td align="center" style="padding:0 10px;">

        <!-- 信纸卡片 -->
        <table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" align="center" style="max-width:600px; width:100%; background-color:#F5F0E8; border-radius:4px; box-shadow:0 15px 50px rgba(0,0,0,0.3), 0 0 0 1px rgba(201,169,110,0.15);">

          <!-- 顶部金色条 -->
          <tr>
            <td style="height:6px; background-color:#C9A96E; border-radius:4px 4px 0 0; font-size:0; line-height:0;">&nbsp;</td>
          </tr>

          <!-- 品牌区 -->
          <tr>
            <td style="padding:36px 40px 24px;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                <tr>
                  <!-- Logo -->
                  <td width="52" valign="middle" style="padding-right:14px;">
                    <table role="presentation" cellpadding="0" cellspacing="0" border="0" style="width:48px; height:48px; background-color:#0D1B2A; border-radius:8px;">
                      <tr>
                        <td align="center" valign="middle" style="color:#C9A96E; font-size:20px; font-family:Georgia,serif; line-height:48px; height:48px;">
                          &#9670;
                        </td>
                      </tr>
                    </table>
                  </td>
                  <!-- 品牌信息 -->
                  <td valign="middle">
                    <h2 style="margin:0; font-family:Georgia,'Noto Serif SC','SimSun',serif; font-size:17px; color:#0D1B2A; font-weight:700; letter-spacing:1px; line-height:1.3;">__SENDER_NAME__</h2>
                    <p style="margin:3px 0 0; font-family:Arial,Helvetica,sans-serif; font-size:11px; color:#6B6B6B; letter-spacing:0.5px; line-height:1.4;">BUSINESS CORRESPONDENCE</p>
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- 品牌区分隔线 -->
          <tr>
            <td style="padding:0 40px;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                <tr><td style="height:1px; background-color:#D4C4A0; font-size:0; line-height:0;">&nbsp;</td></tr>
              </table>
            </td>
          </tr>

          <!-- 收件人 + 主题 -->
          <tr>
            <td style="padding:24px 40px 0;">
              <p style="margin:0 0 8px; font-family:Arial,Helvetica,sans-serif; font-size:13px; color:#6B6B6B; line-height:1.5;">
                致 <strong style="color:#0D1B2A; font-weight:600;">尊敬的合作伙伴</strong>
              </p>
              <table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin-bottom:20px;">
                <tr>
                  <td style="padding:6px 16px; background-color:#F0EDE5; font-family:Arial,Helvetica,sans-serif; font-size:12px; color:#1B2D45; border-left:3px solid #C9A96E; line-height:1.4;">
                    商务合作函
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- 正文区域 -->
          <tr>
            <td style="padding:0 40px 24px; font-family:Arial,Helvetica,'Microsoft YaHei',sans-serif; font-size:14px; color:#1A1A1A; line-height:1.9;">
              __BODY__
            </td>
          </tr>

          <!-- CTA区域上分隔线 -->
          <tr>
            <td style="padding:0 40px;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                <tr><td style="height:1px; background-color:#D4C4A0; font-size:0; line-height:0;">&nbsp;</td></tr>
              </table>
            </td>
          </tr>

          <!-- CTA按钮区域 -->
          <tr>
            <td align="center" style="padding:24px 40px;">
              <p style="margin:0 0 16px; font-family:Arial,Helvetica,sans-serif; font-size:12px; color:#6B6B6B; line-height:1.5;">期待您的回复，共启合作新篇章</p>
              <!-- CTA按钮 -->
              <table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center">
                <tr>
                  <!--[if mso]>
                  <v:roundrect xmlns:v="urn:schemas-microsoft-com:vml" xmlns:w="urn:schemas-microsoft-com:office:word" href="mailto:__REPLY_EMAIL__" style="height:44px;v-text-anchor:middle;width:220px;" arcsize="10%" strokecolor="#8B7340" fillcolor="#0D1B2A">
                    <w:anchorlock/>
                    <center style="color:#DFC088;font-family:Arial,sans-serif;font-size:13px;letter-spacing:2px;">&#9993; 确认合作意向</center>
                  </v:roundrect>
                  <![endif]-->
                  <!--[if !mso]><!-->
                  <td align="center" style="border-radius:4px; background-color:#0D1B2A;">
                    <a href="mailto:__REPLY_EMAIL__" style="display:inline-block; padding:12px 36px; font-family:Arial,Helvetica,sans-serif; font-size:13px; font-weight:500; color:#DFC088; text-decoration:none; letter-spacing:2px; border:1px solid #8B7340; border-radius:4px; background-color:#0D1B2A; mso-padding-alt:0; text-align:center;">
                      &#9993;&nbsp;&nbsp;确认合作意向
                    </a>
                  </td>
                  <!--<![endif]-->
                </tr>
              </table>
            </td>
          </tr>

          <!-- CTA区域下分隔线 -->
          <tr>
            <td style="padding:0 40px;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                <tr><td style="height:1px; background-color:#D4C4A0; font-size:0; line-height:0;">&nbsp;</td></tr>
              </table>
            </td>
          </tr>

          <!-- 联系方式 -->
          <tr>
            <td style="padding:20px 40px 0;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                <tr>
                  <td style="padding-right:20px; font-family:Arial,Helvetica,sans-serif; font-size:12px; color:#6B6B6B; line-height:1.5;">
                    &#9679;&nbsp; __FOOTER_NAME__
                  </td>
                  <td style="font-family:Arial,Helvetica,sans-serif; font-size:12px; color:#6B6B6B; line-height:1.5;">
                    &#9993;&nbsp; __REPLY_EMAIL__
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- 签名区 -->
          <tr>
            <td style="padding:24px 40px 0;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                <tr><td style="height:1px; background-color:#D4C4A0; font-size:0; line-height:0;">&nbsp;</td></tr>
              </table>
              <p style="margin:16px 0 0; font-family:Georgia,'Noto Serif SC','SimSun',serif; font-size:13px; color:#0D1B2A; line-height:2;">此致 敬礼</p>
              <p style="margin:4px 0 0; font-family:Arial,Helvetica,sans-serif; font-size:15px; font-weight:700; color:#0D1B2A; line-height:1.5;">__FOOTER_NAME__</p>
            </td>
          </tr>

          <!-- 底部金色条 -->
          <tr>
            <td style="padding-top:28px;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                <tr><td style="height:3px; background-color:#C9A96E; border-radius:0 0 4px 4px; font-size:0; line-height:0;">&nbsp;</td></tr>
              </table>
            </td>
          </tr>

          <!-- 页脚版权 -->
          <tr>
            <td align="center" style="padding:12px 20px; font-family:Arial,Helvetica,sans-serif; font-size:10px; color:#999999; letter-spacing:0.5px; line-height:1.5;">
              &copy; __CURRENT_YEAR__ &nbsp;|&nbsp; __SENDER_NAME__ &nbsp;|&nbsp; 本函件含商业机密，请妥善保管
            </td>
          </tr>

        </table>
        <!-- 信纸卡片结束 -->

      </td>
    </tr>
  </table>

</div>
<!-- ===== 信件内容结束 ===== -->

</body>
</html>"""

    return (template
        .replace("__SENDER_NAME__", sender_name or "商务邮件")
        .replace("__BODY__", body)
        .replace("__FOOTER_NAME__", footer_name)
        .replace("__CURRENT_YEAR__", str(current_year))
        .replace("__REPLY_EMAIL__", ""))


def get_smtp_config() -> Optional[dict]:
    """从数据库读取SMTP配置，密码脱敏返回"""
    db = SessionLocal()
    try:
        config = db.query(SmtpConfig).filter(SmtpConfig.is_default == True).first()
        if not config:
            # 如果没有默认配置，取第一条
            config = db.query(SmtpConfig).first()
        if not config:
            return None
        return {
            "id": config.id,
            "host": config.host,
            "port": config.port,
            "username": config.username,
            "password": "******",  # 脱敏
            "sender_name": config.sender_name,
            "use_tls": config.use_tls,
            "is_default": config.is_default,
            "created_at": config.created_at,
            "_raw_password": _decode_password(config.password),  # 内部使用，不返回给前端
        }
    finally:
        db.close()


def save_smtp_config(host: str, port: int, username: str, password: str,
                     sender_name: str = "", use_tls: bool = True) -> dict:
    """保存SMTP配置，密码base64编码存储"""
    db = SessionLocal()
    try:
        config = db.query(SmtpConfig).filter(SmtpConfig.is_default == True).first()
        if not config:
            config = SmtpConfig(
                host=host,
                port=port,
                username=username,
                password=_encode_password(password),
                sender_name=sender_name,
                use_tls=use_tls,
                is_default=True,
                created_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            )
            db.add(config)
        else:
            config.host = host
            config.port = port
            config.username = username
            # 密码为空时保留原密码，****** 也视为空
            if password and password != "******":
                config.password = _encode_password(password)
            config.sender_name = sender_name
            config.use_tls = use_tls
        db.commit()
        db.refresh(config)
        return {"success": True, "id": config.id}
    except Exception as e:
        db.rollback()
        return {"success": False, "message": str(e)}
    finally:
        db.close()


def test_smtp_connection(host: str = None, port: int = None,
                         username: str = None, password: str = None,
                         use_tls: bool = True) -> dict:
    """测试SMTP连接是否可用，支持 SSL (port 465) 和 STARTTLS (port 587)"""
    # 如果未传参数，使用已保存的配置
    if not host:
        config = get_smtp_config()
        if not config:
            return {"success": False, "message": "未配置SMTP服务器，请先保存配置"}
        host = config["host"]
        port = config["port"]
        username = config["username"]
        password = config["_raw_password"]
        use_tls = config.get("use_tls", True)

    if password == "******":
        config = get_smtp_config()
        if config:
            password = config["_raw_password"]
            use_tls = config.get("use_tls", True)

    try:
        if use_tls and port == 465:
            server = smtplib.SMTP_SSL(host, port, timeout=10)
            server.ehlo()
        else:
            server = smtplib.SMTP(host, port, timeout=10)
            server.ehlo()
            if use_tls:
                server.starttls()
                server.ehlo()
        server.login(username, password)
        server.quit()
        return {"success": True, "message": "SMTP连接测试成功"}
    except smtplib.SMTPAuthenticationError:
        return {"success": False, "message": "SMTP认证失败，请检查账号和授权码"}
    except (smtplib.SMTPConnectError, ConnectionRefusedError, OSError) as e:
        return {"success": False, "message": f"无法连接到 {host}:{port}，请检查网络或防火墙设置"}
    except smtplib.SMTPException as e:
        return {"success": False, "message": f"SMTP错误: {str(e)}"}
    except Exception as e:
        return {"success": False, "message": f"连接失败: {str(e)}"}


def create_smtp_connection() -> Tuple[Optional[smtplib.SMTP], Optional[str]]:
    """创建SMTP连接，返回 (server, error_message)
    
    支持两种连接模式:
    - SSL (port 465): 使用 smtplib.SMTP_SSL 隐式加密
    - STARTTLS (port 587): 先明文连接，再升级到TLS
    """
    config = get_smtp_config()
    if not config:
        return None, "未配置SMTP服务器，请先在设置中配置"

    host = config["host"]
    port = config["port"]
    username = config["username"]
    password = config["_raw_password"]
    use_tls = config.get("use_tls", True)

    try:
        if use_tls and port == 465:
            # Port 465 通常使用隐式 SSL
            server = smtplib.SMTP_SSL(host, port, timeout=15)
            server.ehlo()
        else:
            # Port 587 或其他端口，先连接再 STARTTLS
            server = smtplib.SMTP(host, port, timeout=15)
            server.ehlo()
            if use_tls:
                server.starttls()
                server.ehlo()
        server.login(username, password)
        return server, None
    except smtplib.SMTPAuthenticationError:
        return None, "SMTP认证失败，请检查账号和授权码"
    except (smtplib.SMTPConnectError, ConnectionRefusedError, OSError) as e:
        return None, f"无法连接到 {host}:{port}，请检查网络或防火墙设置"
    except smtplib.SMTPException as e:
        return None, f"SMTP错误: {str(e)}"
    except Exception as e:
        return None, f"连接失败: {str(e)}"


def send_single_email(to: str, subject: str, body: str,
                      company_name: str = "", task_id: int = 0,
                      cc: str = "") -> dict:
    """发送单封邮件，记录发送结果到数据库"""
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # 创建SMTP连接
    server, error = create_smtp_connection()
    if error:
        # SMTP未配置或连接失败
        status = "发送失败"
        _save_record(task_id, company_name, to, subject, now, status, error)
        return {"success": False, "message": error, "status": status}

    try:
        # 构建邮件
        msg = MIMEMultipart()
        config = get_smtp_config()
        from_addr = config["username"] if config else ""
        sender_display = config.get("sender_name", "") if config else ""

        if sender_display:
            msg['From'] = f"{_rfc2047_encode(sender_display)} <{from_addr}>"
        else:
            msg['From'] = f"<{from_addr}>"
        msg['To'] = to
        msg['Subject'] = subject

        # CC处理
        cc_list = [addr.strip() for addr in cc.split(",") if addr.strip()] if cc else []
        if cc_list:
            msg['Cc'] = ", ".join(cc_list)

        # 将正文包装为美观的 HTML 邮件模板
        html_body = _wrap_html_body(body, sender_name=sender_display)
        msg.attach(MIMEText(html_body, 'html', 'utf-8'))

        # 发送
        all_recipients = [to] + cc_list
        server.sendmail(from_addr, all_recipients, msg.as_string())

        status = "已发送"
        _save_record(task_id, company_name, to, subject, now, status, "")
        return {"success": True, "message": f"邮件已发送至 {to}", "status": status}

    except smtplib.SMTPRecipientsRefused as e:
        error_msg = f"收件人被拒绝: {list(e.recipients.keys())}"
        status = "发送失败"
        _save_record(task_id, company_name, to, subject, now, status, error_msg)
        return {"success": False, "message": error_msg, "status": status}
    except Exception as e:
        error_msg = str(e)
        status = "发送失败"
        _save_record(task_id, company_name, to, subject, now, status, error_msg)
        return {"success": False, "message": error_msg, "status": status}
    finally:
        try:
            server.quit()
        except Exception:
            pass


def send_batch_emails(recipients: list, subject: str, body: str,
                      task_id: int = 0, interval: float = 1.5) -> dict:
    """批量发送邮件，逐封发送，每封间隔interval秒"""
    results = {"success": 0, "failed": 0, "total": len(recipients), "details": []}

    # 获取或创建任务
    db = SessionLocal()
    try:
        task = db.query(EmailTask).filter(EmailTask.id == task_id).first() if task_id else None
        if task:
            task.target_count = len(recipients)
            task.status = "发送中"
            db.commit()
    finally:
        db.close()

    for i, recipient in enumerate(recipients):
        to = recipient.get("email", "")
        company_name = recipient.get("name", "")

        result = send_single_email(
            to=to, subject=subject, body=body,
            company_name=company_name, task_id=task_id
        )

        if result["success"]:
            results["success"] += 1
        else:
            results["failed"] += 1
        results["details"].append({"email": to, "result": result})

        # 更新任务进度
        db = SessionLocal()
        try:
            task = db.query(EmailTask).filter(EmailTask.id == task_id).first() if task_id else None
            if task:
                task.sent_count = i + 1
                if i + 1 == len(recipients):
                    task.status = "已完成"
                db.commit()
        finally:
            db.close()

        # 间隔发送，避免频率限制
        if i < len(recipients) - 1:
            time.sleep(interval)

    return results


def retry_email(record_id: int) -> dict:
    """重试发送失败的邮件"""
    db = SessionLocal()
    try:
        record = db.query(EmailRecord).filter(EmailRecord.id == record_id).first()
        if not record:
            return {"success": False, "message": "记录不存在"}
        if record.status != "发送失败":
            return {"success": False, "message": "只能重试发送失败的邮件"}

        # 获取任务关联的模板信息来重建邮件内容
        subject = record.subject or ""
        body = ""

        # 尝试从模板获取body
        task = db.query(EmailTask).filter(EmailTask.id == record.task_id).first()
        if task:
            from app.models.db_models import EmailTemplate
            template = db.query(EmailTemplate).filter(EmailTemplate.id == task.template_id).first()
            if template:
                body = template.body
                if not subject:
                    subject = template.subject

        if not body:
            return {"success": False, "message": "无法获取邮件正文，请重新发送"}

        # 删除旧记录
        db.delete(record)
        db.commit()

    finally:
        db.close()

    # 重新发送
    return send_single_email(
        to=record.recipient,
        subject=subject,
        body=body,
        company_name=record.company_name,
        task_id=record.task_id
    )


def _save_record(task_id: int, company_name: str, recipient: str,
                 subject: str, sent_at: str, status: str, error_message: str):
    """保存发送记录到数据库"""
    db = SessionLocal()
    try:
        # 如果没有task_id，尝试获取或创建默认任务
        if not task_id:
            task = db.query(EmailTask).filter(EmailTask.template_name == "手动发送").first()
            if not task:
                task = EmailTask(
                    template_id=0,
                    template_name="手动发送",
                    target_count=0,
                    sent_count=0,
                    status="已完成",
                    created_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                )
                db.add(task)
                db.commit()
                db.refresh(task)
            task_id = task.id

        record = EmailRecord(
            task_id=task_id,
            company_name=company_name or recipient.split('@')[0],
            recipient=recipient,
            subject=subject,
            sent_at=sent_at,
            status=status,
            error_message=error_message
        )
        db.add(record)

        # 更新任务计数
        task = db.query(EmailTask).filter(EmailTask.id == task_id).first()
        if task:
            task.sent_count = (task.sent_count or 0) + 1

        db.commit()
    except Exception as e:
        db.rollback()
    finally:
        db.close()
