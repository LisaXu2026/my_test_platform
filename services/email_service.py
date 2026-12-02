'''
#！ /usr/bin/nev python
#  encoding:utf-8
发送邮件通知
@ author:xus
@ file:email_service.py
@ time:2026/8/14 15:20
'''
"""
report_service.py - 测试报告服务
职责：查询报告、生成下载文件、生成分享链接
"""

"""
email_service.py - 邮件发送服务
职责：发送测试报告邮件、执行完成通知、失败告警
"""

import os
import io
import openpyxl
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
from dotenv import load_dotenv

from utils.db_utils import execute_one
from services.report_service import ReportService

# 加载环境变量
load_dotenv()


class EmailService:
    """邮件服务"""

    def __init__(self):
        # 从 .env 读取邮件配置
        self.smtp_host = os.getenv('SMTP_HOST', 'smtp.qq.com')
        self.smtp_port = int(os.getenv('SMTP_PORT', 465))
        self.username = os.getenv('SMTP_USERNAME', '')
        self.password = os.getenv('SMTP_PASSWORD', '')
        # 判断是否使用 SSL（QQ/163 默认 465 端口）
        self.use_ssl = self.smtp_port == 465

    def send_report(self, report_id, recipients, cc=None):
        """发送测试报告邮件（附带 Excel 和 HTML）"""
        if not self.username or not self.password:
            return False, "未配置 SMTP 邮件账号或密码，请在 .env 中配置"

        # 1. 获取报告数据
        report_service = ReportService()
        data = report_service.get_report_detail(report_id)
        if not data:
            return False, "报告不存在"

        report = data['report']
        summary = report.get('report_summary', {})
        if isinstance(summary, str):
            import json
            try:
                summary = json.loads(summary)
            except:
                summary = {}

        # 2. 构造邮件内容
        msg = MIMEMultipart()
        msg['From'] = self.username
        msg['To'] = ', '.join(recipients) if isinstance(recipients, list) else recipients
        if cc:
            msg['Cc'] = ', '.join(cc) if isinstance(cc, list) else cc
        msg['Subject'] = f"🚀 自动化测试报告 - {report.get('report_title', report_id)}"

        # HTML 邮件正文
        body_html = f"""
        <h2>测试报告通知</h2>
        <p>您好，本次自动化测试执行完毕，摘要如下：</p>
        <ul>
            <li><b>报告编号：</b> {report_id}</li>
            <li><b>总用例数：</b> {summary.get('total', 0)}</li>
            <li style="color: green;"><b>通过数：</b> {summary.get('passed', 0)}</li>
            <li style="color: red;"><b>失败数：</b> {summary.get('failed', 0)}</li>
            <li style="color: orange;"><b>异常数：</b> {summary.get('exception', 0)}</li>
            <li><b>通过率：</b> {summary.get('pass_rate', 0)}%</li>
        </ul>
        <p>详细测试明细请查看附件。</p>
        <br>
        <p><i>此为系统自动发送，请勿直接回复。</i></p>
        """
        msg.attach(MIMEText(body_html, 'html', 'utf-8'))

        # 3. 生成并附加 Excel 报告
        try:
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "测试结果"
            ws.append(['用例ID', '用例名称', '模块', '状态', '错误信息'])
            for r in data['results']:
                ws.append(
                    [r.get('case_id'), r.get('case_name'), r.get('module'), r.get('status'), r.get('error_message')])

            excel_buffer = io.BytesIO()
            wb.save(excel_buffer)
            excel_buffer.seek(0)

            # 附加到邮件
            part = MIMEBase('application', 'octet-stream')
            part.set_payload(excel_buffer.read())
            encoders.encode_base64(part)
            part.add_header(
                'Content-Disposition',
                f'attachment; filename="{report_id}.xlsx"'
            )
            msg.attach(part)
        except Exception as e:
            print(f"生成邮件附件失败: {e}")

        # 4. 发送邮件
        return self._send_mail(msg, recipients, cc)

    def send_execution_notification(self, batch_id, recipients):
        """发送执行完成通知"""
        if not self.username or not self.password:
            return False, "未配置 SMTP 邮件账号或密码"

        batch = execute_one("SELECT * FROM execution_batches WHERE batch_id=%s", (batch_id,))
        if not batch:
            return False, "执行批次不存在"

        msg = MIMEMultipart()
        msg['From'] = self.username
        msg['To'] = ', '.join(recipients) if isinstance(recipients, list) else recipients
        msg['Subject'] = f"ℹ️ 测试执行完成通知 - {batch_id}"

        body_html = f"""
        <h2>测试执行完成</h2>
        <p>执行批次 <b>{batch_id}</b> 已执行完毕。</p>
        <ul>
            <li>总用例：{batch.get('total_cases')}</li>
            <li>通过：{batch.get('passed_cases')}</li>
            <li>失败：{batch.get('failed_cases')}</li>
            <li>异常：{batch.get('exception_cases')}</li>
            <li>通过率：<b>{batch.get('pass_rate')}%</b></li>
        </ul>
        """
        msg.attach(MIMEText(body_html, 'html', 'utf-8'))

        return self._send_mail(msg, recipients)

    def send_failure_alert(self, batch_id, recipients):
        """发送失败告警"""
        if not self.username or not self.password:
            return False, "未配置 SMTP 邮件账号或密码"

        batch = execute_one("SELECT * FROM execution_batches WHERE batch_id=%s", (batch_id,))
        if not batch:
            return False, "执行批次不存在"

        msg = MIMEMultipart()
        msg['From'] = self.username
        msg['To'] = ', '.join(recipients) if isinstance(recipients, list) else recipients
        msg['Subject'] = f"🚨 【高危告警】测试通过率异常 - {batch_id}"

        body_html = f"""
        <h2 style="color: red;">测试失败告警</h2>
        <p>执行批次 <b>{batch_id}</b> 通过率低于 80%，请紧急排查！</p>
        <ul>
            <li>总用例：{batch.get('total_cases')}</li>
            <li>通过：{batch.get('passed_cases')}</li>
            <li>失败：<span style="color: red;">{batch.get('failed_cases')}</span></li>
            <li>异常：<span style="color: orange;">{batch.get('exception_cases')}</span></li>
            <li>通过率：<b>{batch.get('pass_rate')}%</b></li>
        </ul>
        """
        msg.attach(MIMEText(body_html, 'html', 'utf-8'))

        return self._send_mail(msg, recipients)

    # ================= 内部公共发送方法 =================
    def _send_mail(self, msg, recipients, cc=None):
        try:
            if self.use_ssl:
                server = smtplib.SMTP_SSL(self.smtp_host, self.smtp_port)
            else:
                server = smtplib.SMTP(self.smtp_host, self.smtp_port)
                server.starttls()

            server.login(self.username, self.password)

            # 合并收件人和抄送人
            all_recipients = list(recipients) if isinstance(recipients, list) else [recipients]
            if cc:
                all_recipients += list(cc) if isinstance(cc, list) else [cc]

            server.sendmail(self.username, all_recipients, msg.as_string())
            server.quit()
            return True, "发送成功"
        except Exception as e:
            return False, f"发送失败: {e}"