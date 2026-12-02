'''
#！ /usr/bin/nev python
#  encoding:utf-8
主要程序（页面展示），不包含业务逻辑、数据库操作、文件处理(正在用的模块）
@ author:xus
@ file:app.py.py
@ time:2026/8/14 14:56
'''
# 页面1: 用例管理 (page_cases)
# - 显示操作按钮（下载模板、上传Excel、新增用例）
# - 显示筛选条件（模块、类型、状态）
# - 显示用例列表（表格）
# - 显示上传弹窗（expander）
# - 显示新增用例表单（expander）
# - 点击"执行"触发执行

# 页面2: 执行控制台 (page_execution)
# - 显示执行配置（用例范围、环境、邮件通知）
# - 显示执行按钮（开始/停止）
# - 显示进度条
# - 显示实时日志
# - 显示执行统计
# - 执行完成显示"查看报告"按钮

# 页面3: 报告查看 (page_reports)
# - 显示历史报告列表
# - 显示报告详情（摘要、结果表格）
# - 显示操作按钮（导出、发送邮件、分享）

# app.py - 测试平台主程序
# 页面：AI生成手工用例、自动化用例管理、执行控制台、执行历史与报告

# app.py - 测试平台主程序
# 页面：AI生成手工用例、自动化用例管理、执行控制台、执行历史与报告

# app.py - 测试平台主程序

# app.py - 测试平台主程序

import streamlit as st
import time
import threading
import pandas as pd
import io
import json
from datetime import datetime

from utils.db_utils import execute_query, execute_one, execute_insert, execute_update
from services.case_service import CaseService
from services.excel_service import ExcelService
from services.execution_service import ExecutionService
from services.report_service import ReportService
from services.email_service import EmailService
from services.ai_servive import AIService
from services.record_service import RecordService

# ========== 页面配置 ==========
st.set_page_config(page_title="自动化测试平台", page_icon="🚀", layout="wide", initial_sidebar_state="expanded")

# ========== 初始化服务实例 ==========
case_service = CaseService()
excel_service = ExcelService()
execution_service = ExecutionService()
report_service = ReportService()
email_service = EmailService()
ai_service = AIService()

# ========== 初始化 Session State ==========
if 'page' not in st.session_state: st.session_state.page = 'ai'
if 'execution_status' not in st.session_state: st.session_state.execution_status = 'idle'
if 'execution_result' not in st.session_state: st.session_state.execution_result = None
if 'show_upload' not in st.session_state: st.session_state.show_upload = False
if 'current_batch_id' not in st.session_state: st.session_state.current_batch_id = None
if 'ai_manual_cases' not in st.session_state: st.session_state.ai_manual_cases = None
if 'record_state' not in st.session_state: st.session_state.record_state = 'idle'  # 录制状态

# 获取项目列表
projects = execute_query("SELECT id, project_name FROM projects WHERE is_active=1")
if not projects:
    st.error("⚠️ 数据库 projects 表为空，请先在数据库中插入项目数据！")
    st.stop()

if 'current_project_id' not in st.session_state:
    st.session_state.current_project_id = projects[0]['id']

# ========== 侧边栏 ==========
with st.sidebar:
    st.title("🚀 测试平台")
    st.markdown("---")

    st.subheader("📁 当前项目")
    project_dict = {p['project_name']: p['id'] for p in projects}
    current_project_name = next((k for k, v in project_dict.items() if v == st.session_state.current_project_id),
                                projects[0]['project_name'])

    selected_name = st.selectbox("切换项目", options=list(project_dict.keys()),
                                 index=list(project_dict.keys()).index(current_project_name),
                                 label_visibility="collapsed")
    if project_dict[selected_name] != st.session_state.current_project_id:
        st.session_state.current_project_id = project_dict[selected_name]
        st.rerun()

    st.markdown("---")

    if st.button("🤖 AI 生成手工用例", use_container_width=True,
                 type="primary" if st.session_state.page == 'ai' else "secondary"):
        st.session_state.page = 'ai';
        st.rerun()

    if st.button("🎥 智能录制用例", use_container_width=True,
                 type="primary" if st.session_state.page == 'record' else "secondary"):
        st.session_state.page = 'record';
        st.rerun()

    if st.button("📋 自动化用例", use_container_width=True,
                 type="primary" if st.session_state.page == 'cases' else "secondary"):
        st.session_state.page = 'cases';
        st.rerun()

    if st.button("▶️ 执行控制台", use_container_width=True,
                 type="primary" if st.session_state.page == 'execution' else "secondary"):
        st.session_state.page = 'execution';
        st.rerun()

    if st.button("📄 执行历史与报告", use_container_width=True,
                 type="primary" if st.session_state.page == 'history' else "secondary"):
        st.session_state.page = 'history';
        st.rerun()

    st.markdown("---")
    st.caption(f"📁 当前项目ID: {st.session_state.current_project_id}")
    st.caption(f"⏱️ {datetime.now().strftime('%Y-%m-%d %H:%M')}")

project_id = st.session_state.current_project_id


# ============================================================
# 页面：智能录制用例
# ============================================================
def page_record():
    st.title("🎥 智能录制测试用例")
    st.info("💡 输入网址，系统自动弹出浏览器。您在网页上的点击和输入将被自动抓取，生成草稿。")

    # 1. 录制控制区
    col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
    with col1:
        url = st.text_input("目标网址", placeholder="例如: https://example.com/login", label_visibility="collapsed")
    with col2:
        if st.button("▶️ 开始录制", type="primary", use_container_width=True):
            if not url:
                st.error("请输入目标网址！")
            else:
                execute_update("DELETE FROM record_logs")  # 清空之前的草稿
                RecordService.start_recording(url)
                st.session_state.is_recording = True
                st.success("已在后台启动浏览器，请操作弹出的窗口！")
    with col3:
        if st.button("⏹️ 结束录制", use_container_width=True):
            with st.spinner("正在提取数据..."):
                RecordService.stop_recording()
                time.sleep(1.5)  # 等后台数据落盘
            st.session_state.is_recording = False
            st.success("录制已结束，浏览器已关闭，请查看下方草稿。")
            st.rerun()
    with col4:
        if st.button("🗑️ 清空草稿", use_container_width=True):
            execute_update("DELETE FROM record_logs")
            st.rerun()

    st.markdown("---")

    if st.session_state.get('is_recording', False):
        st.warning("🔴 正在录制中... 请在弹出的浏览器中操作，完成后回到这里点击【⏹️ 结束录制】。")

    # 2. 草稿预览与修改区
    st.subheader("📝 录制草稿 (双击单元格可直接修改定位器或数据)")
    logs = execute_query("SELECT id, action, locator, input_value FROM record_logs ORDER BY id ASC")

    if logs:
        df_logs = pd.DataFrame(logs)
        df_logs.rename(columns={'action': '操作类型', 'locator': '元素定位', 'input_value': '输入值'}, inplace=True)

        # 渲染表格供用户确认修改
        edited_df = st.data_editor(
            df_logs,
            num_rows="dynamic",
            use_container_width=True,
            column_config={"id": None},
            key="record_editor"
        )

        st.markdown("### 💾 确认并生成")
        col_a, col_b = st.columns(2)

        with col_a:
            if st.button("✅ 确认无误，保存到自动化用例库", type="primary", use_container_width=True):
                try:
                    operations = []
                    for _, row in edited_df.iterrows():
                        op = {"action": row['操作类型'], "locator": row['元素定位']}
                        if pd.notna(row['输入值']) and str(row['输入值']).strip():
                            op["value"] = row['输入值']
                        operations.append(op)

                    case_data = {
                        'case_id': f"REC_{int(time.time())}", 'case_name': "录制生成的UI用例",
                        'test_type': 'UI', 'module': '录制模块', 'priority': 'P1',
                        'target': url, 'action_mode': 'sequence',
                        'operations': operations, 'assertions': [], 'enabled': True
                    }

                    case_service.create_case(project_id, case_data)
                    st.success("✅ 成功存入自动化用例库！请前往【自动化用例】查看。")
                    execute_update("DELETE FROM record_logs")
                    time.sleep(1)
                    st.rerun()
                except Exception as e:
                    st.error(f"保存失败: {e}")

        with col_b:
            if st.button("📥 导出为自动化标准Excel", use_container_width=True):
                # ⭐ 关键：把草稿拼装成 JSON 序列
                operations = []
                for _, row in edited_df.iterrows():
                    op = {"action": row['操作类型'], "locator": row['元素定位']}
                    if pd.notna(row['输入值']) and str(row['输入值']).strip():
                        op["value"] = row['输入值']
                    operations.append(op)

                operations_json = json.dumps(operations, ensure_ascii=False)

                # ⭐ 关键：严格按照标准模板字段生成字典
                standard_data = {
                    '用例ID': f"REC_{int(time.time())}", '用例名称': "录制生成的UI用例", '测试类型': 'UI',
                    '模块': '录制模块', '优先级': 'P1', '目标地址': url, '操作模式': 'sequence',
                    '操作类型': '', '元素定位': '', 'UI输入值': '', '操作序列': operations_json,
                    '请求方法': '', '请求体': '', '请求头': '', '断言规则': '[]',
                    '预期结果': '', '依赖用例': '', '执行顺序': 1, '超时时间': 30, '是否启用': '是', '备注': ''
                }

                df_export = pd.DataFrame([standard_data])
                excel_buffer = io.BytesIO()
                df_export.to_excel(excel_buffer, index=False)
                excel_buffer.seek(0)
                st.download_button(
                    label="点击下载 Excel",
                    data=excel_buffer,
                    file_name=f"录制用例_{int(time.time())}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="download_record_excel"
                )
    else:
        st.info("📭 暂无录制草稿，请点击上方【开始录制】。")
# ============================================================
# 页面：AI 智能生成手工测试用例
# ============================================================
def page_ai():
    st.title("🤖 AI 生成功能测试用例")
    st.info("💡 上传需求文档，大模型将自动分析并生成包含前置条件、操作步骤的传统用例。")

    default_req_code = f"REQ_{datetime.now().strftime('%Y%m%d_%H%M')}"
    req_code_input = st.text_input("当前需求编码/名称 *", value=default_req_code)

    uploaded_file = st.file_uploader("上传需求文件 (支持 .txt, .docx)", type=['txt', 'docx'])

    req_text = ""
    if uploaded_file:
        file_type = uploaded_file.name.split('.')[-1]
        try:
            if file_type == 'txt':
                req_text = uploaded_file.read().decode('utf-8')
            elif file_type == 'docx':
                import docx
                doc = docx.Document(uploaded_file)
                paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
                for table in doc.tables:
                    for row in table.rows:
                        row_text = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                        if row_text:
                            paragraphs.append(" | ".join(row_text))
                req_text = "\n".join(paragraphs)

            if not req_text.strip():
                st.warning("⚠️ 文件解析成功，但里面没有提取到文本内容。")
            else:
                st.success(f"✅ 文件解析成功，共提取 {len(req_text)} 个字符。")
                with st.expander("预览解析出的需求文本"):
                    st.text_area("需求原文", req_text, height=150, disabled=True)
        except Exception as e:
            st.error(f"文件解析失败: {e}")

    if st.button("✨ 开始生成测试用例", type="primary"):
        if not req_code_input or not req_code_input.strip():
            st.error("❌ 需求编码/名称不能为空，请填写后再生成！")
        elif not req_text.strip():
            st.warning("⚠️ 请先上传需求文件，解析出内容后再生成！")
        else:
            with st.spinner("大模型正在深度思考并生成用例，预计需要 10-30 秒..."):
                try:
                    cases = ai_service.generate_manual_cases(req_text)
                    for c in cases:
                        c['req_code'] = req_code_input.strip()
                    st.session_state.ai_manual_cases = cases
                    st.success(f"🎉 生成成功！共生成 {len(cases)} 条用例。")
                except Exception as e:
                    st.error(f"生成失败：{e}")

    if st.session_state.get('ai_manual_cases'):
        st.markdown("---")
        st.subheader("📝 用例列表（双击单元格修改，勾选最左侧可删除）")

        df = pd.DataFrame(st.session_state.ai_manual_cases)
        ordered_cols = ['req_code', 'test_code', 'test_module', 'test_type', 'preconditions', 'steps', 'test_data',
                        'expected_result', 'actual_result', 'status']
        for col in ordered_cols:
            if col not in df.columns:
                df[col] = ''
        df = df[ordered_cols]

        edited_df = st.data_editor(df, num_rows="dynamic", use_container_width=True, key="ai_case_editor")

        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("💾 保存并导入数据库", type="primary", use_container_width=True):
                try:
                    st.session_state.ai_manual_cases = edited_df.to_dict('records')
                    count = 0
                    for case in st.session_state.ai_manual_cases:
                        sql = """
                            INSERT INTO manual_test_cases 
                            (project_id, req_code, test_code, test_module, test_type, preconditions, steps, test_data, expected_result, actual_result, status)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """
                        execute_insert(sql, (
                            project_id, case.get('req_code', req_code_input), case.get('test_code', ''),
                            case.get('test_module', ''), case.get('test_type', ''), case.get('preconditions', ''),
                            case.get('steps', ''), case.get('test_data', ''), case.get('expected_result', ''),
                            case.get('actual_result', ''), case.get('status', '未执行')
                        ))
                        count += 1
                    st.success(f"✅ 成功保存 {count} 条用例到数据库！")
                    st.session_state.ai_manual_cases = None
                    st.rerun()
                except Exception as e:
                    st.error(f"入库失败：{e}")

        with col2:
            if st.button("📥 导出为 Excel", use_container_width=True):
                st.session_state.ai_manual_cases = edited_df.to_dict('records')
                excel_buffer = io.BytesIO()
                edited_df.to_excel(excel_buffer, index=False)
                excel_buffer.seek(0)
                st.download_button(
                    label="点击下载 Excel 文件",
                    data=excel_buffer,
                    file_name=f"手工测试用例_{req_code_input}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )

        with col3:
            if st.button("🗑️ 清空当前列表", use_container_width=True):
                st.session_state.ai_manual_cases = None
                st.rerun()

    st.markdown("---")
    st.subheader("🗄️ 数据库已存手工用例")
    db_cases = execute_query("SELECT * FROM manual_test_cases WHERE project_id = %s ORDER BY id DESC", (project_id,))
    if db_cases:
        db_df = pd.DataFrame(db_cases)
        display_cols = ['req_code', 'test_code', 'test_module', 'test_type', 'preconditions', 'steps', 'test_data',
                        'expected_result', 'actual_result', 'status']
        st.dataframe(db_df[display_cols], use_container_width=True)

        st.markdown("### 🗑️ 按需求批量删除")
        del_req = st.text_input("输入要删除的需求编码", placeholder="例如：REQ-2026-登录模块")
        if st.button("确认删除", type="secondary"):
            if del_req:
                affected = execute_update("DELETE FROM manual_test_cases WHERE project_id=%s AND req_code=%s",
                                          (project_id, del_req))
                st.success(f"✅ 已删除需求【{del_req}】下的 {affected} 条用例！")
                time.sleep(1)
                st.rerun()
    else:
        st.info("暂无已保存的手工用例。")


# ============================================================
# 页面：自动化用例管理
# ============================================================
def page_cases():
    st.title("📋 自动化测试用例管理")

    col1, col2, col3, col4 = st.columns([1, 1, 1, 3])
    with col1:
        if st.button("📥 下载模板", use_container_width=True):
            excel_service.download_template()
    with col2:
        if st.button("📤 上传Excel", use_container_width=True):
            st.session_state.show_upload = not st.session_state.show_upload
    with col3:
        st.write("")
    with col4:
        keyword = st.text_input("🔍", placeholder="搜索用例ID或名称", label_visibility="collapsed")

    if st.session_state.show_upload:
        with st.expander("📤 上传测试用例", expanded=True):
            uploaded_file = st.file_uploader("选择Excel文件", type=['xlsx', 'xls'], key="upload_file")
            if uploaded_file:
                with st.spinner("正在解析..."):
                    result = excel_service.parse_and_validate(uploaded_file)

                if result.get('is_valid'):
                    st.success(f"✅ 解析成功！共 {result.get('total', 0)} 条用例")
                    preview = result.get('preview_data')
                    if preview is not None:
                        st.dataframe(preview, use_container_width=True)

                    col1, col2 = st.columns(2)
                    with col1:
                        if st.button("✅ 确认导入", type="primary"):
                            try:
                                count = excel_service.import_cases(result.get('cases', []), project_id)
                                st.success(f"✅ 成功导入 {count} 条用例")
                                st.session_state.show_upload = False
                                time.sleep(0.5)
                                st.rerun()
                            except Exception as e:
                                st.error(f"❌ 导入失败: {e}")
                    with col2:
                        if st.button("❌ 取消"):
                            st.session_state.show_upload = False;
                            st.rerun()
                else:
                    st.error(f"❌ {result.get('error', '解析失败')}")
                    errors = result.get('error_details', [])
                    if errors:
                        st.dataframe(errors, use_container_width=True)

    col1, col2, col3 = st.columns(3)
    with col1:
        modules = ["全部"] + case_service.get_modules(project_id)
        module_filter = st.selectbox("模块", modules)
    with col2:
        type_filter = st.selectbox("测试类型", ["全部", "API", "UI", "MIXED"])
    with col3:
        status_filter = st.selectbox("状态", ["全部", "启用", "禁用"])

    st.subheader("📋 用例列表")
    enabled = 1 if status_filter == "启用" else (0 if status_filter == "禁用" else None)

    cases = case_service.get_cases(
        project_id,
        module=module_filter if module_filter != '全部' else None,
        test_type=type_filter if type_filter != '全部' else None,
        enabled=enabled,
        keyword=keyword if keyword else None
    )

    if cases:
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("总用例", len(cases))
        with col2:
            st.metric("API", len([c for c in cases if c['test_type'] == 'API']))
        with col3:
            st.metric("UI", len([c for c in cases if c['test_type'] == 'UI']))
        with col4:
            st.metric("已启用", len([c for c in cases if c['enabled']]))

        table_data = []
        for c in cases:
            table_data.append({
                '用例ID': c['case_id'], '用例名称': c['case_name'][:30], '模块': c['module'] or '-',
                '类型': c['test_type'], '优先级': c['priority'], '操作模式': c['action_mode'],
                '状态': '✅' if c['enabled'] else '❌', '顺序': c['execution_order']
            })
        st.dataframe(table_data, use_container_width=True, hide_index=True)
    else:
        st.info("📭 暂无用例，请上传Excel或新增")


# ============================================================
# 页面：执行控制台
# ============================================================
def page_execution():
    st.title("▶️ 执行控制台")

    all_cases = case_service.get_cases(project_id, enabled=1)
    case_options = [c['case_id'] for c in all_cases]

    if not all_cases:
        st.warning("⚠️ 当前项目没有启用的自动化用例，请先在【自动化用例】中导入！")
        return

    is_running = st.session_state.execution_status == 'running'

    col1, col2 = st.columns(2)
    with col1:
        case_range = st.radio("用例范围", ["全部用例", "指定用例"], horizontal=True, disabled=is_running)
        selected_cases = []
        if case_range == "指定用例":
            selected_cases = st.multiselect("选择用例", case_options,
                                            default=case_options[:3] if len(case_options) > 3 else case_options,
                                            disabled=is_running)
    with col2:
        environment = st.selectbox("执行环境", ["test", "pre", "prod"], disabled=is_running)
        total_to_run = len(all_cases) if case_range == '全部用例' else len(selected_cases)
        st.info(f"📊 将执行 {total_to_run} 个用例")

    col1, col2 = st.columns(2)
    with col1:
        if st.session_state.execution_status == 'idle':
            if st.button("▶️ 开始执行", type="primary", use_container_width=True):
                case_ids = None if case_range == "全部用例" else selected_cases
                if case_range == "指定用例" and not case_ids:
                    st.warning("请至少选择一个用例")
                else:
                    st.session_state.execution_status = 'running'
                    st.session_state.execution_result = None
                    st.session_state.current_batch_id = None

                    def run():
                        try:
                            result = execution_service.execute_batch(project_id, case_ids=case_ids,
                                                                     environment=environment)
                            st.session_state.execution_result = result
                        except Exception as e:
                            import traceback
                            st.session_state.execution_result = {
                                'error': f"执行崩溃: {str(e)}\n{traceback.format_exc()}"}
                        finally:
                            st.session_state.execution_status = 'completed'

                    threading.Thread(target=run, daemon=True).start()
                    st.rerun()
        elif st.session_state.execution_status == 'running':
            if st.button("⏹️ 停止执行", use_container_width=True):
                execution_service.stop_execution()
                st.session_state.execution_status = 'idle'
                st.rerun()
        else:
            if st.button("🔄 重新执行", use_container_width=True):
                st.session_state.execution_status = 'idle'
                st.session_state.execution_result = None
                st.rerun()

    if st.session_state.execution_status == 'running':
        if not st.session_state.current_batch_id:
            latest = execute_one("SELECT batch_id FROM execution_batches ORDER BY id DESC LIMIT 1")
            if latest:
                st.session_state.current_batch_id = latest['batch_id']

        batch_id = st.session_state.current_batch_id
        st.info(f"⏳ 正在执行中，批次ID: {batch_id}")

        with st.expander("📝 实时执行明细（点击展开/折叠）", expanded=True):
            if batch_id:
                details = execution_service.get_batch_results(batch_id)
                display_list = []
                executed_ids = set()

                for d in details:
                    executed_ids.add(d.get('case_id'))
                    icon = "✅" if d.get('status') == 'passed' else ("❌" if d.get('status') == 'failed' else "⚠️")
                    display_list.append(
                        f"{icon} **{d.get('case_id')}** - {d.get('case_name')} (耗时: {d.get('response_time', 0):.0f}ms)")

                pending_cases = [c for c in all_cases if c['case_id'] not in executed_ids]
                if case_range == "指定用例":
                    pending_cases = [c for c in pending_cases if c['case_id'] in selected_cases]

                if pending_cases:
                    display_list.append(
                        f"⏳ **{pending_cases[0]['case_id']}** - {pending_cases[0]['case_name']} (执行中...)")
                    for p in pending_cases[1:]:
                        display_list.append(f"⌛ {p['case_id']} - {p['case_name']} (等待中)")

                for text in display_list:
                    st.markdown(text)
            else:
                st.write("正在初始化测试批次...")

        time.sleep(1)
        st.rerun()

    if st.session_state.execution_status == 'completed' and st.session_state.execution_result:
        result = st.session_state.execution_result
        st.markdown("---")
        st.subheader("📊 执行结果")

        if result.get('error'):
            st.error(result.get('error'))
        else:
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("总用例", result.get('total', 0))
            with col2:
                st.metric("✅ 通过", result.get('passed', 0))
            with col3:
                st.metric("❌ 失败", result.get('failed', 0))
            with col4:
                st.metric("📈 通过率", f"{result.get('pass_rate', 0)}%")

            results = result.get('results', [])
            if results:
                detail = []
                for r in results:
                    detail.append({
                        '用例ID': r.get('case_id'), '用例名称': (r.get('case_name') or '')[:20],
                        '状态': '✅' if r.get('status') == 'passed' else '❌',
                        '响应时间': f"{r.get('response_time', 0):.0f}ms", '错误': (r.get('error_message') or '')[:40]
                    })
                st.dataframe(detail, use_container_width=True, hide_index=True)

            if st.button("📄 去历史记录查看完整报告"):
                st.session_state.page = 'history'
                st.rerun()


# ============================================================
# 页面：执行历史与报告
# ============================================================
def page_history():
    st.title("📄 执行历史与报告")

    history = execution_service.get_execution_history(project_id, limit=50)

    if history:
        table_data = []
        for h in history:
            start_time = h.get('started_at')
            time_str = str(start_time)[:16] if start_time else '-'
            table_data.append({
                '执行ID': (h.get('batch_id') or '')[-12:], '时间': time_str, '环境': h.get('environment', ''),
                '总用例': h.get('total_cases', 0), '通过': h.get('passed_cases', 0), '失败': h.get('failed_cases', 0),
                '异常': h.get('exception_cases', 0), '通过率': f"{h.get('pass_rate', 0)}%",
            })
        st.dataframe(table_data, use_container_width=True, hide_index=True)

        st.markdown("---")
        st.subheader("🔍 选择执行批次查看报告")
        batch_ids = [h.get('batch_id') for h in history]
        selected_batch = st.selectbox("选择执行批次", batch_ids)

        if selected_batch:
            reports = report_service.get_reports(project_id, limit=100)
            current_report = next((r for r in reports if r['batch_id'] == selected_batch), None)

            if current_report:
                report_id = current_report['report_id']
                st.success(f"✅ 报告已生成，报告ID: {report_id}")
            else:
                report_id = None
                st.warning("⚠️ 未找到该批次的报告记录，但以下是用例执行明细：")

            details = execution_service.get_batch_results(selected_batch)
            if details:
                detail_data = []
                for d in details:
                    detail_data.append({
                        '用例ID': d.get('case_id'), '用例名称': (d.get('case_name') or '')[:20],
                        '类型': d.get('test_type'), '状态': d.get('status'),
                        '响应时间': f"{d.get('response_time', 0):.0f}ms",
                        '错误信息': (d.get('error_message') or '')[:50]
                    })
                st.dataframe(detail_data, use_container_width=True, hide_index=True)

            if report_id:
                st.markdown("### 📥 报告操作")
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    if st.button("📊 导出 Excel", use_container_width=True):
                        report_service.export_excel(report_id)
                with col2:
                    if st.button("🌐 查看 HTML", use_container_width=True):
                        report_service.export_html(report_id)
                with col3:
                    if st.button("✉️ 发送邮件", use_container_width=True):
                        to_email = st.session_state.get('to_email_input', '')
                        if not to_email:
                            st.warning("请先在下方输入收件人邮箱！")
                        else:
                            with st.spinner("正在发送邮件..."):
                                ok, msg = email_service.send_report(report_id, recipients=[to_email])
                                if ok:
                                    st.success(f"✅ 邮件发送成功")
                                else:
                                    st.error(f"❌ 邮件发送失败: {msg}")
                with col4:
                    if st.button("🔗 生成分享链接", use_container_width=True):
                        url = report_service.generate_share_url(report_id)
                        st.success(f"分享链接: {url}")

                st.text_input("邮件收件人 (输入后点击上方'发送邮件'按钮)", key="to_email_input",
                              placeholder="例如: test@qq.com")
    else:
        st.info("📭 暂无执行历史，请先去控制台执行测试。")


# ========== 路由 ==========
if st.session_state.page == 'ai':
    page_ai()
elif st.session_state.page == 'record':
    page_record()
elif st.session_state.page == 'cases':
    page_cases()
elif st.session_state.page == 'execution':
    page_execution()
else:
    page_history()