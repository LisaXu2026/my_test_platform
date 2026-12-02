'''
#！ /usr/bin/nev python
#  encoding:utf-8
执行基类（公共方法）
职责：提供公共方法和接口规范
executors/base_executor.py - 基类-----所有执行器的父类

@ author:xus
@ file:base_executor.py
@ time:2026/8/14 15:09
'''

import json
import time
import re
from datetime import datetime


class BaseExecutor:
    """
    执行器基类
    公共功能：
    - before_execute() / after_execute()
    - parse_assertions()
    - execute_assertion()
    """

    def __init__(self):
        self.start_time = None
        self.end_time = None
        self.result = {
            'status': 'pending',
            'request_snapshot': {},
            'response_snapshot': {},
            'response_time': 0,
            'assertion_results': [],  # ✅ 修复复数
            'assertion_summary': '',
            'error_message': '',
            'error_type': '',
            'screenshot_path': '',
            'started_at': None,
            'finished_at': None,
            'duration_seconds': 0,
            'actual_result': None
        }

    def execute(self, case):
        """强制规范，子类必须实现"""
        raise NotImplementedError("子类必须实现 execute 方法")

    def before_execute(self):
        """执行前准备工作"""
        self.start_time = time.time()
        self.result['started_at'] = datetime.now()  # ✅ 修复拼写
        self.result['status'] = 'running'

    def after_execute(self):
        """执行后的收尾工作"""
        self.end_time = time.time()
        self.result['finished_at'] = datetime.now()  # ✅ 修复拼写
        self.result['duration_seconds'] = round(self.end_time - self.start_time, 3)
        self.result['response_time'] = round((self.end_time - self.start_time) * 1000, 2)

    def parse_assertions(self, assertions):
        """智能解析器，把不同格式的断言规则统一处理为 Python 列表"""
        if isinstance(assertions, str):
            try:
                return json.loads(assertions)
            except Exception:
                return []
        return assertions or []

    def _get_json_value(self, data, path):
        """从 JSON 中按路径取值"""
        if data is None:
            return None
        if not path:
            return data

        if path.startswith('$.'):
            path = path[2:]
        elif path.startswith('$'):
            path = path[1:]

        path = re.sub(r'\[(\d+)\]', r'.\1', path)
        keys = path.split('.')
        current = data

        for key in keys:
            if key == '':
                continue
            if isinstance(current, dict):
                if key in current:
                    current = current[key]
                else:
                    return None
            elif isinstance(current, list):
                try:
                    idx = int(key)
                    if 0 <= idx < len(current):
                        current = current[idx]
                    else:
                        return None
                except ValueError:
                    return None
            else:
                return None
        return current

    def execute_assertion(self, assertion, actual_result):
        """执行单个断言"""
        assert_type = assertion.get('type')
        passed = False
        message = ''
        actual_value = None
        expected = assertion.get('expect')
        path = assertion.get('path', '')

        # ================= API断言 =================
        if assert_type == 'status_code':
            actual_value = actual_result.get("status_code")
            passed = (actual_value == expected)
            message = f"状态码：期望 {expected}, 实际 {actual_value}"

        elif assert_type == 'json_path':
            actual_value = self._get_json_value(actual_result.get('body'), path)
            passed = (actual_value == expected)
            message = f"JSON路径 '{path}': 期望 {expected}, 实际 {actual_value}"

        elif assert_type == 'json_path_not_null':
            actual_value = self._get_json_value(actual_result.get('body'), path)
            passed = (actual_value is not None and actual_value != '')
            message = f"JSON路径 '{path}': 值 {'存在' if passed else '不存在或为空'}"

        elif assert_type == 'json_path_type':
            expected_type = assertion.get('type_name', 'string')
            actual_value = self._get_json_value(actual_result.get('body'), path)
            type_map = {
                'string': str, 'number': (int, float), 'int': int,
                'float': float, 'bool': bool, 'list': list,
                'dict': dict, 'null': type(None)
            }
            expected_class = type_map.get(expected_type, str)
            passed = isinstance(actual_value, expected_class)
            message = f"JSON路径 '{path}': 期望类型 {expected_type}, 实际 {type(actual_value).__name__}"

        elif assert_type == 'contains':
            actual_value = str(actual_result.get('body', ''))
            passed = str(expected) in actual_value
            message = f"包含：期望包含 '{expected}'"

        elif assert_type == 'regex':
            pattern = assertion.get('pattern', '')
            actual_value = str(actual_result.get('body', ''))
            try:
                passed = bool(re.search(pattern, actual_value))
            except Exception:
                passed = False
            message = f"正则匹配: '{pattern}' -> {'匹配 ✅' if passed else '不匹配 ❌'}"

        elif assert_type == 'response_time':
            actual_value = self.result.get('response_time', 0)
            max_time = assertion.get('max', 1000)
            passed = (actual_value <= max_time)
            message = f"响应时间: {actual_value}ms <= {max_time}ms {'✅' if passed else '❌'}"

        # ================= UI断言 =================
        elif assert_type == 'url_contains':
            actual_value = actual_result.get('url', '')
            passed = expected in actual_value
            message = f"URL: 期望包含 '{expected}', 实际 '{actual_value}'"

        elif assert_type == 'element_exists':
            actual_value = actual_result.get('element_found', False)
            passed = actual_value
            locator = assertion.get('locator', '')
            message = f"元素: 期望存在 '{locator}' -> {'存在 ✅' if passed else '不存在 ❌'}"

        elif assert_type == 'element_text':
            actual_value = actual_result.get('element_text', '')
            passed = (actual_value == expected)
            message = f"元素文本: 期望 '{expected}', 实际 '{actual_value}'"

        elif assert_type == 'element_text_contains':
            actual_value = actual_result.get('element_text', '')
            passed = expected in actual_value
            message = f"元素文本包含: 期望 '{expected}', 实际 '{actual_value}'"

        elif assert_type == 'title_contains':
            actual_value = actual_result.get('title', '')
            passed = expected in actual_value
            message = f"标题包含：期望 '{expected}', 实际 '{actual_value}'"

        # ================= 未知断言 =================
        else:
            passed = True
            message = f"⚠️ 未知断言类型: '{assert_type}'（跳过验证）"

        return {
            'type': assert_type,
            'passed': passed,
            'expect': expected,
            'actual': actual_value,
            'path': path,
            'message': message
        }

    def execute_assertions(self, assertions, actual_result):
        """批量执行所有断言"""
        if not assertions:
            return {
                'all_passed': True,
                'results': [],
                'summary': '无断言，默认通过',
                'error_message': None
            }

        assertion_results = []
        all_passed = True

        for assertion in assertions:
            result = self.execute_assertion(assertion, actual_result)
            assertion_results.append(result)
            if not result['passed']:
                all_passed = False  # ✅ 修复：不能用字符串 "False"

        if all_passed:
            summary = f"所有断言通过 ({len(assertion_results)}个)"
            error_message = None
        else:
            failed_msgs = [r['message'] for r in assertion_results if not r['passed']]
            summary = f"❌ 失败: {', '.join(failed_msgs[:3])}"
            error_message = failed_msgs[0] if failed_msgs else '断言失败'

        return {
            'all_passed': all_passed,
            'results': assertion_results,
            'summary': summary,
            'error_message': error_message
        }

    def _to_json(self, data):
        """转为JSON字符串"""
        if isinstance(data, str):
            return data
        if isinstance(data, (dict, list)):
            return json.dumps(data, ensure_ascii=False, default=str)
        if data is None:
            return 'null'
        return str(data)


# ============================================================
# 自测代码（保持不变）
# ============================================================
if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("🧪 BaseExecutor 自测")
    print("=" * 70)

    executor = BaseExecutor()
    executor.result['response_time'] = 350

    response_body = {
        "msg": "操作成功", "code": 200,
        "data": {
            "todoCount": 640, "token": "abc123def456",
            "list": [{"id": 1, "name": "项目A"}, {"id": 2, "name": "项目B"}],
            "nested": {"level1": {"level2": {"level3": "深层值"}}}
        },
        "empty_dict": {}, "empty_list": []
    }

    actual_result = {
        'status_code': 200,
        'body': response_body,
        'url': 'https://example.com/dashboard/welcome'
    }

    # 简单抽验几个核心断言
    print("\n📌 测试核心断言执行")
    test_assertions = [
        {"type": "status_code", "expect": 200},
        {"type": "json_path", "path": "code", "expect": 404},  # 故意错一个
        {"type": "element_exists", "locator": "id=welcome", "expect": True}
    ]

    res = executor.execute_assertions(test_assertions, actual_result)
    print(f"状态: {res['all_passed']} (期望 False)")
    print(f"摘要: {res['summary']}")
    print("=" * 70 + "\n")