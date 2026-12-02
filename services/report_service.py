'''
#！ /usr/bin/nev python
#  encoding:utf-8
报告服务 生成报告｜报告列表｜报告详情｜导出Excel｜发送邮件｜分享报告｜定时任务
@ author:xus
@ file:report_service.py
@ time:2026/8/14 15:22
'''
"""
        # 用途：执行完成后自动生成报告
        # 流程：

        # 2. 生成Excel报告
        # 3. 生成HTML报告
        # 4. 保存到 test_reports 表
        # 5. 返回报告对象
        # 1. 获取批次信息和执行结果

"""

"""
report_service.py - 测试报告服务
职责：查询报告、生成下载文件、生成分享链接
"""
"""
report_service.py - 测试报告服务
职责：查询报告、生成下载文件、生成分享链接
"""

import io
import json
import uuid
import openpyxl
from openpyxl.styles import PatternFill, Font
from datetime import datetime, timedelta
import streamlit as st

from utils.db_utils import execute_query, execute_one, execute_update


class ReportService:
    """测试报告服务"""

    def get_reports(self, project_id, limit=20):
        """获取历史报告列表"""
        sql = """
            SELECT report_id, batch_id, project_id, report_title, 
                   report_summary, email_sent, created_at
            FROM test_reports
            WHERE project_id = %s
            ORDER BY created_at DESC
            LIMIT %s
        """
        return execute_query(sql, (project_id, limit))

    def get_report_detail(self, report_id):
        """获取报告详情（包含用例执行明细）"""
        report = execute_one("SELECT * FROM test_reports WHERE report_id=%s", (report_id,))
        if not report:
            return None

        batch_id = report.get('batch_id')
        results = execute_query(
            "SELECT * FROM test_results WHERE batch_id=%s ORDER BY execution_order",
            (batch_id,)
        )

        return {
            'report': report,
            'results': results
        }

    def export_excel(self, report_id):
        """生成 Excel 报告并在 Streamlit 页面展示下载按钮"""
        data = self.get_report_detail(report_id)
        if not data:
            st.error("报告不存在")
            return

        report = data['report']
        results = data['results']

        # 解析摘要
        summary = report.get('report_summary', {})
        if isinstance(summary, str):
            try:
                summary = json.loads(summary)
            except:
                summary = {}

        # --- 创建 Excel ---
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "测试报告"

        # 标题和摘要
        ws.merge_cells('A1:H1')
        ws['A1'] = f"测试报告 - {report.get('report_title', '')}"
        ws['A1'].font = Font(size=16, bold=True)

        ws['A3'] = f"总用例: {summary.get('total', 0)}"
        ws['B3'] = f"通过: {summary.get('passed', 0)}"
        ws['C3'] = f"失败: {summary.get('failed', 0)}"
        ws['D3'] = f"异常: {summary.get('exception', 0)}"
        ws['E3'] = f"通过率: {summary.get('pass_rate', 0)}%"

        for col in ['A', 'B', 'C', 'D', 'E']:
            ws[f'{col}3'].font = Font(bold=True)

        # 表头
        headers = ['序号', '用例ID', '用例名称', '模块', '状态', '响应时间(ms)', '断言摘要', '错误信息']
        for col, h in enumerate(headers, 1):
            cell = ws.cell(5, col, h)
            cell.fill = PatternFill(start_color="4CAF50", end_color="4CAF50", fill_type="solid")
            cell.font = Font(bold=True, color="FFFFFF")

        # 数据行
        for idx, r in enumerate(results, 6):
            ws.cell(idx, 1, idx - 5)
            ws.cell(idx, 2, r.get('case_id'))
            ws.cell(idx, 3, r.get('case_name'))
            ws.cell(idx, 4, r.get('module'))

            status_cell = ws.cell(idx, 5, r.get('status'))
            if r.get('status') == 'passed':
                status_cell.fill = PatternFill(start_color="00FF00", end_color="00FF00", fill_type="solid")
            elif r.get('status') == 'failed':
                status_cell.fill = PatternFill(start_color="FF0000", end_color="FF0000", fill_type="solid")
            else:
                status_cell.fill = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")

            ws.cell(idx, 6, r.get('response_time'))
            ws.cell(idx, 7, r.get('assertion_summary'))
            ws.cell(idx, 8, r.get('error_message'))

        # 调整列宽
        widths = [6, 12, 25, 15, 10, 15, 40, 40]
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[chr(64 + i)].width = w

        # 保存到内存并生成下载按钮
        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)

        st.download_button(
            label="📥 点击下载 Excel 报告",
            data=buffer,
            file_name=f"{report_id}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=f"dl_excel_{report_id}"
        )

    def export_html(self, report_id):
        """生成 HTML 报告并展示/下载"""
        data = self.get_report_detail(report_id)
        if not data:
            st.error("报告不存在")
            return

        report = data['report']
        results = data['results']
        summary = report.get('report_summary', {})
        if isinstance(summary, str):
            try:
                summary = json.loads(summary)
            except:
                summary = {}

        # 生成 HTML 字符串
        html = f"""
        <html>
        <head>
            <meta charset="utf-8">
            <style>
                body {{ font-family: Arial; margin: 20px; }}
                .summary {{ background: #f0f0f0; padding: 15px; border-radius: 5px; margin-bottom: 20px; }}
                .stat {{ display: inline-block; margin-right: 30px; font-weight: bold; }}
                .pass {{ color: green; }}
                .fail {{ color: red; }}
                table {{ border-collapse: collapse; width: 100%; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                th {{ background-color: #4CAF50; color: white; }}
                tr:nth-child(even) {{ background-color: #f2f2f2; }}
                .status-passed {{ background-color: #d4edda; }}
                .status-failed {{ background-color: #f8d7da; }}
                .status-exception {{ background-color: #fff3cd; }}
            </style>
        </head>
        <body>
            <h1>测试报告: {report.get('report_title', '')}</h1>
            <div class="summary">
                <div class="stat">总用例: {summary.get('total', 0)}</div>
                <div class="stat pass">通过: {summary.get('passed', 0)}</div>
                <div class="stat fail">失败: {summary.get('failed', 0)}</div>
                <div class="stat">通过率: {summary.get('pass_rate', 0)}%</div>
            </div>
            <table>
                <tr>
                    <th>用例ID</th><th>用例名称</th><th>模块</th>
                    <th>状态</th><th>响应时间(ms)</th><th>错误信息</th>
                </tr>
        """

        for r in results:
            status_class = f"status-{r.get('status')}"
            html += f"""
                <tr class="{status_class}">
                    <td>{r.get('case_id')}</td>
                    <td>{r.get('case_name')}</td>
                    <td>{r.get('module')}</td>
                    <td>{r.get('status')}</td>
                    <td>{r.get('response_time')}</td>
                    <td>{r.get('error_message') or ''}</td>
                </tr>
            """
        html += "</table></body></html>"

        # 在页面展示
        st.components.v1.html(html, height=600, scrolling=True)

        # 提供下载按钮
        st.download_button(
            label="📥 点击下载 HTML 报告",
            data=html,
            file_name=f"{report_id}.html",
            mime="text/html",
            key=f"dl_html_{report_id}"
        )

    def generate_share_url(self, report_id, expire_days=7):
        """生成带 Token 的分享链接"""
        token = uuid.uuid4().hex[:16]
        expire_time = datetime.now() + timedelta(days=expire_days)

        sql = """
            UPDATE test_reports 
            SET share_token=%s, is_public=1, share_expire_at=%s
            WHERE report_id=%s
        """
        execute_update(sql, (token, expire_time, report_id))

        share_url = f"http://localhost:8501/?token={token}"
        return share_url