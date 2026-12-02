'''
#！ /usr/bin/nev python
#  encoding:utf-8
测试用例的执行：执行以及结果保存
选择用例范围，开始执行、实时进度、执行统计、停止执行、执行历史
@ author:xus
@ file:execution_service.py
@ time:2026/8/14 15:05
'''
import json
from datetime import datetime
from utils.db_utils import execute_query, execute_one, execute_insert, execute_update
from utils.id_generator import generate_batch_id, generate_report_id
from executors.api_executor import APIExecutor
from executors.ui_executor import UIExecutor


class ExecutionService:
    """测试执行服务"""

    def __init__(self):
        self.batch_id = None
        self.is_running = False

    def execute_batch(self, project_id, case_ids=None, environment='test', triggered_by='manual'):
        """执行测试批次（核心功能）"""
        cases = self._get_cases(project_id, case_ids)
        if not cases:
            return {'success': False, 'message': '没有可执行的用例'}

        batch_id = generate_batch_id()
        self.batch_id = batch_id
        self.is_running = True
        self._create_batch(batch_id, project_id, len(cases), environment, triggered_by)

        project = self._get_project(project_id)
        base_url = project.get('base_url', '') if project else ''

        api_executor = APIExecutor(base_url)
        ui_executor = UIExecutor(headless=True)

        passed = failed = exception = 0
        results = []

        for idx, case in enumerate(cases):
            if not self.is_running:
                break

            test_type = case.get('test_type', 'API')
            try:
                if test_type == 'API':
                    result = api_executor.execute(case)
                elif test_type == 'UI':
                    result = ui_executor.execute(case)
                else:
                    result = api_executor.execute(case)
            except Exception as e:
                # 如果执行器内部崩溃，兜底捕获
                result = {
                    'status': 'exception',
                    'error_message': str(e),
                    'error_type': 'executor_error',
                    'response_time': 0,
                    'assertion_results': [],
                    'assertion_summary': ''
                }

            # 拼装结果，供保存使用
            result['execution_order'] = idx + 1
            result['case_id'] = case.get('case_id')
            result['case_name'] = case.get('case_name')
            result['test_type'] = test_type

            # 统计
            if result['status'] == 'passed':
                passed += 1
            elif result['status'] == 'failed':
                failed += 1
            else:
                exception += 1

            # 落盘保存执行结果
            self._save_result(batch_id, project_id, case, result)
            results.append(result)

            # 实时更新批次进度
            self._update_batch_progress(batch_id, idx + 1, passed, failed, exception)

        # 执行收尾工作
        total = len(cases)
        executed = len(results)

        # 更新批次表最终统计
        self._update_batch_complete(batch_id, total, executed, passed, failed, exception)

        # 生成报告记录（只调用一次！）
        try:
            self._create_report(batch_id, project_id, total, passed, failed, exception)
        except Exception as e:
            print(f"生成报告记录失败: {e}")

        # 资源清理
        try:
            ui_executor._close_browser()
        except Exception:
            pass

        self.is_running = False

        return {
            'success': True,
            'batch_id': batch_id,
            'total': total,
            'executed': executed,
            'passed': passed,
            'failed': failed,
            'exception': exception,
            'pass_rate': round(passed / total * 100, 2) if total else 0,
            'results': results
        }

    def stop_execution(self):
        """停止执行"""
        self.is_running = False
        if self.batch_id:
            execute_update("UPDATE execution_batches SET status='cancelled' WHERE batch_id=%s", (self.batch_id,))

    def get_progress(self, batch_id):
        """获取批次进度"""
        return execute_one("SELECT * FROM execution_batches WHERE batch_id=%s", (batch_id,))

    def get_batch_summary(self, batch_id):
        return self.get_progress(batch_id)

    def get_batch_results(self, batch_id):
        """获取批次的详细执行结果"""
        return execute_query("SELECT * FROM test_results WHERE batch_id=%s ORDER BY execution_order", (batch_id,))

    def get_execution_history(self, project_id, limit=50):
        """获取执行历史列表"""
        sql = """
            SELECT batch_id, execution_name, execution_type, triggered_by,
                   environment, total_cases, executed_cases, passed_cases,
                   failed_cases, exception_cases, pass_rate, status,
                   started_at, finished_at, duration_seconds
            FROM execution_batches WHERE project_id=%s ORDER BY started_at DESC LIMIT %s
        """
        return execute_query(sql, (project_id, limit))

    # ==================== 内部辅助方法 ====================

    def _get_cases(self, project_id, case_ids=None):
        """获取要执行的用例"""
        if case_ids:
            placeholders = ','.join(['%s'] * len(case_ids))
            sql = f"SELECT * FROM test_cases WHERE project_id=%s AND case_id IN ({placeholders}) AND enabled=1 ORDER BY execution_order"
            return execute_query(sql, [project_id] + list(case_ids))
        return execute_query("SELECT * FROM test_cases WHERE project_id=%s AND enabled=1 ORDER BY execution_order",
                             (project_id,))

    def _get_project(self, project_id):
        """获取项目配置"""
        return execute_one("SELECT * FROM projects WHERE id=%s", (project_id,))

    def _create_batch(self, batch_id, project_id, total, environment, triggered_by):
        """创建执行批次"""
        sql = """
            INSERT INTO execution_batches
            (batch_id, project_id, total_cases, environment, triggered_by, execution_type, status, started_at)
            VALUES (%s, %s, %s, %s, %s, 'manual', 'running', NOW())
        """
        execute_insert(sql, (batch_id, project_id, total, environment, triggered_by))

    def _update_batch_progress(self, batch_id, executed, passed, failed, exception):
        """实时更新进度"""
        sql = """
            UPDATE execution_batches 
            SET executed_cases=%s, passed_cases=%s, failed_cases=%s, exception_cases=%s 
            WHERE batch_id=%s
        """
        execute_update(sql, (executed, passed, failed, exception, batch_id))

    def _update_batch_complete(self, batch_id, total, executed, passed, failed, exception):
        """更新完成后的最终统计"""
        pass_rate = round(passed / total * 100, 2) if total else 0

        # 判断最终批次状态
        if exception > 0:
            final_status = 'exception'
        elif failed > 0:
            final_status = 'failed'
        else:
            final_status = 'completed'

        sql = """
            UPDATE execution_batches SET
                executed_cases=%s, passed_cases=%s, failed_cases=%s, exception_cases=%s,
                pass_rate=%s, status=%s, finished_at=NOW(), duration_seconds=TIMESTAMPDIFF(SECOND, started_at, NOW())
            WHERE batch_id=%s
        """
        execute_update(sql, (executed, passed, failed, exception, pass_rate, final_status, batch_id))

    def _save_result(self, batch_id, project_id, case, result):
        """保存用例执行快照"""
        sql = """
        INSERT INTO test_results (
            batch_id, project_id, case_id, case_name, module, test_type, priority, target, action_mode, action, locator, input_value,
            operations, request_method, request_data, headers, assertions, expected_result, dependencies, timeout, retry_times, 
            description, tags, preconditions, post_actions, status, execution_order, actual_result, response_time,
            assertion_results, assertion_summary, error_message, error_type, screenshot_path, started_at, finished_at, duration_seconds, executed_by
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
        """
        params = (
            batch_id, project_id, case.get('case_id'), case.get('case_name'), case.get('module'),
            case.get('test_type', 'API'),
            case.get('priority', 'P2'), case.get('target'), case.get('action_mode', 'single'), case.get('action'),
            case.get('locator'), case.get('input_value'),
            self._to_json(case.get('operations')), case.get('request_method'), self._to_json(case.get('request_data')),
            self._to_json(case.get('headers')),
            self._to_json(case.get('assertions')), self._to_json(case.get('expected_result')), case.get('dependencies'),
            case.get('timeout', 30), case.get('retry_times', 0),
            case.get('description'), case.get('tags'), case.get('preconditions'), case.get('post_actions'),
            result.get('status'), result.get('execution_order'),
            self._to_json(result.get('actual_result')), result.get('response_time', 0),
            self._to_json(result.get('assertion_results')), result.get('assertion_summary'),
            result.get('error_message'), result.get('error_type'), result.get('screenshot_path'),
            result.get('started_at', datetime.now()), result.get('finished_at'),
            result.get('duration_seconds'), 'admin'
        )
        return execute_insert(sql, params)

    def _create_report(self, batch_id, project_id, total, passed, failed, exception):
        """生成报告记录"""
        summary = {
            'total': total, 'passed': passed, 'failed': failed, 'exception': exception,
            'pass_rate': round(passed / total * 100, 2) if total else 0,
            'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        report_id = generate_report_id()
        sql = """
            INSERT INTO test_reports (report_id, batch_id, project_id, report_title, report_summary, status, created_by, created_at)
            VALUES (%s, %s, %s, %s, %s, 'completed', 'admin', NOW())
        """
        execute_insert(sql, (report_id, batch_id, project_id, f"测试报告-{datetime.now().strftime('%Y-%m-%d %H:%M')}",
                             json.dumps(summary, ensure_ascii=False)))

    def _to_json(self, data):
        """转为JSON字符串"""
        if data is None:
            return None
        if isinstance(data, str):
            return data
        if isinstance(data, (dict, list)):
            return json.dumps(data, ensure_ascii=False, default=str)
        return str(data)