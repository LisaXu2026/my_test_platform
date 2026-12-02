'''
#！ /usr/bin/nev python
#  encoding:utf-8
用例管理：列表展示以及用例的增删改查
@ author:xus
@ file:case_service.py
@ time:2026/8/14 15:03
'''
"""
excel_service.py - Excel处理服务
职责：模板生成、解析、导入
"""

import json
from utils.db_utils import execute_query, execute_one, execute_insert, execute_update, execute_delete


class CaseService:

    def get_cases(self, project_id, module=None, test_type=None, enabled=None, keyword=None):
        """获取用例列表（支持筛选和搜索）"""
        sql = """
        SELECT id, project_id, case_id, case_name, module, test_type, priority, target, action_mode,
               action, locator, input_value, operations, request_method, request_data, headers, assertions, 
               expected_result, dependencies, execution_order, timeout, retry_times, description, tags, preconditions, 
               post_actions, enabled, created_by, created_at, updated_at 
        FROM test_cases 
        WHERE project_id = %s
        """
        params = [project_id]

        # 注意：AND 前面必须要有空格！
        if module and module != '全部':
            sql += " AND module = %s"
            params.append(module)
        if test_type and test_type != '全部':
            sql += " AND test_type = %s"
            params.append(test_type)
        if enabled is not None:
            sql += " AND enabled = %s"
            params.append(enabled)
        if keyword:
            sql += " AND (case_id LIKE %s OR case_name LIKE %s)"
            params.extend([f'%{keyword}%', f'%{keyword}%'])

        sql += " ORDER BY execution_order, id"
        # 注意：这里是获取列表，必须用 execute_query，不能用 execute_one
        return execute_query(sql, params)

    def get_case_by_id(self, project_id, case_id):
        """获取单个用例详情"""
        # 表名修正为 test_cases
        sql = "SELECT * FROM test_cases WHERE project_id = %s AND case_id = %s"
        return execute_one(sql, (project_id, case_id))

    def create_case(self, project_id, data):
        """创建新用例"""
        existing = self.get_case_by_id(project_id, data.get("case_id"))
        if existing:
            raise ValueError(f"用例ID {data.get('case_id')} 已存在")

        # 表名修正为 test_cases
        sql = """
        INSERT INTO test_cases(
            project_id, case_id, case_name, module, test_type, priority, target, action_mode, action, locator,
            input_value, operations, request_method, request_data, headers, assertions, expected_result,
            dependencies, execution_order, timeout, retry_times, description, tags, preconditions, post_actions,
            enabled, created_by
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 
            %s, %s, %s, %s, %s, %s, %s, 
            %s, %s, %s, %s, %s, %s, %s, %s, 
            %s, %s
        )
        """
        params = (
            project_id,
            data.get('case_id'),
            data.get('case_name'),
            data.get('module', '未分类'),
            data.get('test_type', 'API'),
            data.get('priority', 'P2'),
            data.get('target'),
            data.get('action_mode', 'single'),
            data.get('action'),
            data.get('locator'),
            data.get('input_value'),
            self._to_json(data.get('operations')),
            data.get('request_method'),
            self._to_json(data.get('request_data')),
            self._to_json(data.get('headers')),
            self._to_json(data.get('assertions')),
            self._to_json(data.get('expected_result')),
            data.get('dependencies'),
            data.get('execution_order', 0),
            data.get('timeout', 30),  # 修正为 timeout
            data.get('retry_times', 0),
            data.get('description'),
            data.get('tags'),
            data.get('preconditions'),
            data.get('post_actions'),
            data.get('enabled', True),
            data.get('created_by', 'admin'),
        )
        return execute_insert(sql, params)

    def update_case(self, project_id, case_id, data):
        """更新用例"""
        # 表名、timeout、updated_by、updated_at 修正
        sql = """
        UPDATE test_cases SET 
            case_name = %s, module = %s, test_type = %s, priority = %s, target = %s, action_mode = %s, action = %s,
            locator = %s, input_value = %s, operations = %s, request_method = %s, request_data = %s, headers = %s,
            assertions = %s, expected_result = %s, dependencies = %s, execution_order = %s, timeout = %s, retry_times = %s,
            description = %s, tags = %s, preconditions = %s, post_actions = %s, enabled = %s, updated_by = %s, updated_at = NOW()
        WHERE project_id = %s AND case_id = %s
        """
        params = (
            data.get('case_name'),
            data.get('module'),
            data.get('test_type'),
            data.get('priority'),
            data.get('target'),
            data.get('action_mode', 'single'),
            data.get('action'),
            data.get('locator'),
            data.get('input_value'),
            self._to_json(data.get('operations')),
            data.get('request_method'),
            self._to_json(data.get('request_data')),
            self._to_json(data.get('headers')),
            self._to_json(data.get('assertions')),
            self._to_json(data.get('expected_result')),
            data.get('dependencies'),
            data.get('execution_order', 0),
            data.get('timeout', 30),  # 修正为 timeout
            data.get('retry_times', 0),
            data.get('description'),
            data.get('tags'),
            data.get('preconditions'),
            data.get('post_actions'),
            data.get('enabled', True),
            data.get('updated_by', 'admin'),  # 修正为 updated_by
            project_id,
            case_id
        )
        return execute_update(sql, params)

    def delete_case(self, project_id, case_id):
        """删除用例"""
        # 表名、WHERE 修正
        sql = "DELETE FROM test_cases WHERE project_id = %s AND case_id = %s"
        return execute_delete(sql, (project_id, case_id))

    def get_modules(self, project_id):
        """获取所有模块列表（用于筛选下拉）"""
        sql = "SELECT DISTINCT module FROM test_cases WHERE project_id = %s AND module IS NOT NULL"
        return [r['module'] for r in execute_query(sql, (project_id,)) if r.get('module')]

    def _to_json(self, data):
        if data is None:
            return None
        if isinstance(data, str):
            return data
        if isinstance(data, (dict, list)):
            return json.dumps(data, ensure_ascii=False, default=str)
        return str(data)