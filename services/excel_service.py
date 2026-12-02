'''
#！ /usr/bin/nev python
#  encoding:utf-8
Excel的处理，解析/导入/导出
下载模版 上传Excel
@ author:xus
@ file:excel_service.py
@ time:2026/8/14 15:04
'''

import io
import json
import pandas as pd
import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
import streamlit as st

from services.case_service import CaseService


class ExcelService:
    """Excel处理服务：上传｜下载｜导入｜导出"""

    REQUIRED_COLUMNS = ['用例ID', '用例名称', '测试类型', '目标地址', '操作模式', '断言规则']

    # 完整列顺序
    ALL_COLUMNS = [
        '用例ID', '用例名称', '测试类型', '模块', '优先级',
        '目标地址', '操作模式', '操作类型', '元素定位', 'UI输入值', '操作序列',
        '请求方法', '请求体', '请求头', '断言规则', '预期结果', '依赖用例',
        '执行顺序', '超时时间', '是否启用', '备注'
    ]

    # 数据库字段 → 中文列名 (用于导出)
    DB_TO_EXCEL = {
        'case_id': '用例ID', 'case_name': '用例名称', 'test_type': '测试类型',
        'module': '模块', 'priority': '优先级', 'target': '目标地址',
        'action_mode': '操作模式', 'action': '操作类型', 'locator': '元素定位',
        'input_value': 'UI输入值', 'operations': '操作序列', 'request_method': '请求方法',
        'request_data': '请求体', 'headers': '请求头', 'assertions': '断言规则',
        'expected_result': '预期结果', 'dependencies': '依赖用例', 'execution_order': '执行顺序',
        'timeout': '超时时间', 'enabled': '是否启用', 'remark': '备注',
    }

    def download_template(self):
        """生成并下载Excel模板"""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = '测试用例'

        # 颜色定义
        red_fill = PatternFill(start_color='FF6B6B', end_color='FF6B6B', fill_type='solid')
        yellow_fill = PatternFill(start_color='FFEB3B', end_color='FFEB3B', fill_type='solid')
        orange_fill = PatternFill(start_color='FF9800', end_color='FF9800', fill_type='solid')
        green_fill = PatternFill(start_color='81C784', end_color='81C784', fill_type='solid')

        # 每个字段对应的颜色
        colors = {
            '用例ID': red_fill, '用例名称': red_fill, '测试类型': red_fill,
            '模块': None, '优先级': red_fill, '目标地址': red_fill, '操作模式': red_fill,
            '操作类型': yellow_fill, '元素定位': yellow_fill, 'UI输入值': yellow_fill,
            '操作序列': orange_fill, '请求方法': green_fill, '请求体': green_fill, '请求头': green_fill,
            '断言规则': red_fill, '预期结果': None, '依赖用例': None, '执行顺序': None,
            '超时时间': None, '是否启用': red_fill, '备注': None
        }

        header_font = Font(name='Arial', color='000000', size=11, bold=True)

        # 表头
        for col, name in enumerate(self.ALL_COLUMNS, 1):
            cell = ws.cell(1, col, name)
            if colors.get(name):
                cell.fill = colors[name]
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)

        # 列宽
        widths = [10, 16, 10, 12, 8, 30, 10, 10, 20, 15, 60, 10, 35, 30, 55, 20, 15, 10, 10, 10, 20]
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[chr(64 + i)].width = w
        ws.freeze_panes = 'A2'

        # 数据验证（下拉框）
        dv_type = DataValidation(type='list', formula1='"API,UI,MIXED"', allow_blank=False)
        ws.add_data_validation(dv_type)
        dv_type.add('C2:C1000')

        dv_priority = DataValidation(type='list', formula1='"P0,P1,P2,P3"', allow_blank=False)
        ws.add_data_validation(dv_priority)
        dv_priority.add('E2:E1000')  # 修正：绑定到 dv_priority

        dv_mode = DataValidation(type='list', formula1='"single,sequence,login,assert,wait_and_assert"',
                                 allow_blank=False)
        ws.add_data_validation(dv_mode)
        dv_mode.add('G2:G1000')

        dv_action = DataValidation(type='list',
                                   formula1='"open,click,input,scroll,wait,hover,select,clear,press,assert"',
                                   allow_blank=True)
        ws.add_data_validation(dv_action)
        dv_action.add('H2:H1000')

        dv_method = DataValidation(type='list', formula1='"GET,POST,PUT,DELETE,PATCH"', allow_blank=True)
        ws.add_data_validation(dv_method)
        dv_method.add('L2:L1000')

        dv_enabled = DataValidation(type='list', formula1='"是,否"', allow_blank=False)
        ws.add_data_validation(dv_enabled)
        dv_enabled.add("T2:T1000")

        # 输出到内存
        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)

        st.download_button(
            label='📥 下载测试用例模板',
            data=buffer,
            file_name='测试用例模板.xlsx',
            mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            key='template_download'
        )

    def parse_and_validate(self, file):
        """解析并校验Excel文件"""
        try:
            df = pd.read_excel(file)

            # 1. 检查必须的列
            missing = [c for c in self.REQUIRED_COLUMNS if c not in df.columns]
            if missing:
                return {'is_valid': False, 'error': f'缺少必需列:{",".join(missing)}', 'error_details': []}

            # 2. 遍历校验（注意：这里的缩进必须与 if missing 平级）
            cases = []
            errors = []
            for idx, row in df.iterrows():
                case, error = self._validate_row(row, idx)
                if error:
                    errors.append({'row': idx + 2, 'case_id': row.get('用例ID', ''), 'error': error})
                elif case:
                    cases.append(case)

            # 3. 返回结果
            if errors:
                return {
                    "is_valid": False,
                    "error": f'发现{len(errors)}个错误',
                    'error_details': errors,
                    'preview_data': df.head(10)
                }
            return {
                "is_valid": True,
                'total': len(cases),
                'cases': cases,
                'preview_data': df.head(10)
            }
        except Exception as e:
            return {'is_valid': False, 'error': f'解析失败:{e}', 'error_details': []}

    def _validate_row(self, row, idx):
        """校验单行数据并组装成字典"""
        try:
            case_id = self._safe_str(row.get('用例ID'))
            case_name = self._safe_str(row.get('用例名称'))
            target = self._safe_str(row.get('目标地址'))

            if not case_id:
                return None, "用例ID不能为空"
            if not case_name:
                return None, "用例名称不能为空"
            if not target:
                return None, "目标地址不能为空"

            case = {
                'case_id': case_id,
                'case_name': case_name,
                'test_type': self._safe_str(row.get('测试类型')) or 'API',
                'module': self._safe_str(row.get('模块')) or '未分类',
                'priority': self._safe_str(row.get('优先级')) or 'P2',
                'target': target,
                'action_mode': self._safe_str(row.get('操作模式')) or 'single',
                'action': self._safe_str(row.get('操作类型')),
                'locator': self._safe_str(row.get('元素定位')),
                'input_value': self._safe_str(row.get('UI输入值')),
                'operations': self._parse_json(row.get('操作序列')),
                'request_method': self._safe_str(row.get('请求方法')),
                'request_data': self._parse_json(row.get('请求体')),
                'headers': self._parse_json(row.get('请求头')),
                'assertions': self._parse_json(row.get('断言规则')),
                'expected_result': self._parse_json(row.get('预期结果')),
                'dependencies': self._safe_str(row.get('依赖用例')),
                'execution_order': self._safe_int(row.get('执行顺序'), 0),
                'timeout': self._safe_int(row.get('超时时间'), 30),
                'retry_times': 0,
                'enabled': (self._safe_str(row.get('是否启用')) or '是') == '是',
                'remark': self._safe_str(row.get('备注'))
            }

            if  case['assertions'] is not None and not isinstance(case['assertions'], list):
                return None, "断言规则必须是JSON数组格式"

            return case, None
        except Exception as e:
            return None, str(e)

    def import_cases(self, cases, project_id):
        """批量导入用例到数据库"""
        case_service = CaseService()
        success = 0
        failed = 0

        for case_data in cases:
            try:
                case_service.create_case(project_id, case_data)
                success += 1
            except Exception as e:
                print(f'导入失败{case_data.get("case_id")}: {e}')
                failed += 1
        return success

    def export_cases(self, cases, file_name='测试用例导出.xlsx'):
        """导出用例到Excel"""
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = '测试用例'

        # 写表头
        for col, name in enumerate(self.ALL_COLUMNS, 1):
            cell = ws.cell(1, col, name)
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal='center')

        # 写数据
        for row_idx, case in enumerate(cases, 2):
            for col_idx, col_name in enumerate(self.ALL_COLUMNS, 1):
                # 通过中文列名反向找到数据库字段名
                db_key = next((k for k, v in self.DB_TO_EXCEL.items() if v == col_name), None)
                val = case.get(db_key, '') if db_key else ''

                # 如果是字典或列表，转成JSON字符串
                if isinstance(val, (dict, list)):
                    val = json.dumps(val, ensure_ascii=False)

                ws.cell(row_idx, col_idx, val)

        # 保存到内存
        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        return buffer

    # ========== 辅助工具方法 ==========
    def _safe_str(self, value):
        if pd.isna(value) or value is None:
            return None
        return str(value).strip()

    def _safe_int(self, value, default=0):
        try:
            if pd.isna(value):
                return default
            return int(value)
        except Exception:
            return default

    def _parse_json(self, value):
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return None
        if isinstance(value, (dict, list)):
            return value
        s = str(value).strip()
        if not s:
            return None
        try:
            return json.loads(s)
        except Exception:
            return None