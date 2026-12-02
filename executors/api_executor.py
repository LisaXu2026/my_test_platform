'''
#！ /usr/bin/nev python
#  encoding:utf-8
API 执行器 待阅读
@ author:xus
@ file:api_executor.py
@ time:2026/9/15 16:12
'''


import requests
import json
import time
from executors.base_executor import BaseExecutor


class APIExecutor(BaseExecutor):
    """API测试执行器"""

    def __init__(self, base_url=''):
        super().__init__()
        self.base_url = (base_url or '').rstrip('/')
        self.session = requests.Session()


    def execute(self, case):
        """执行API测试"""
        self.before_execute()

        try:
            # 1. 构建请求
            target = case.get('target', '')
            if target.startswith('http://') or target.startswith('https://'):
                url = target
            else:
                url = self.base_url + target

            method = (case.get('request_method') or 'GET').upper()
            headers = self._parse_json(case.get('headers'))
            request_data = self._parse_json(case.get('request_data'))
            timeout = case.get('timeout', 30)

            # 请求快照
            self.result['request_snapshot'] = {
                'url': url, 'method': method,
                'headers': headers, 'body': request_data
            }

            # 2. 发送请求
            start = time.time()
            response = self._send_request(method, url, headers, request_data, timeout)
            elapsed_ms = round((time.time() - start) * 1000, 2)

            # 3. 解析响应
            try:
                response_body = response.json()
            except Exception:
                response_body = response.text

            self.result['response_snapshot'] = {
                'status_code': response.status_code,
                'headers': dict(response.headers),
                'body': response_body
            }
            self.result['response_time'] = elapsed_ms
            self.result['actual_result'] = response_body

            # 4. 执行断言
            assertions = self.parse_assertions(case.get('assertions'))
            actual = {
                'status_code': response.status_code,
                'body': response_body,
                'url': url,
                'headers': dict(response.headers)
            }

            result = self.execute_assertions(assertions, actual)
            self.result['assertion_results'] = result['results']
            self.result['assertion_summary'] = result['summary']

            if result['all_passed']:
                self.result['status'] = 'passed'
            else:
                self.result['status'] = 'failed'
                self.result['error_message'] = result['error_message']
                self.result['error_type'] = 'assertion'

        except requests.exceptions.Timeout:
            self.result['status'] = 'exception'
            self.result['error_type'] = 'timeout'
            self.result['error_message'] = f"请求超时: {case.get('timeout', 30)}秒"

        except requests.exceptions.ConnectionError as e:
            self.result['status'] = 'exception'
            self.result['error_type'] = 'connection'
            self.result['error_message'] = f"连接失败: {e}"

        except Exception as e:
            self.result['status'] = 'exception'
            self.result['error_type'] = 'exception'
            self.result['error_message'] = str(e)

        self.after_execute()
        return self.result

    def _send_request(self, method, url, headers, data, timeout):
        """发送HTTP请求"""
        method = method.upper()
        if method == 'GET':
            return self.session.get(url, headers=headers, params=data, timeout=timeout)
        elif method == 'POST':
            return self.session.post(url, headers=headers, json=data, timeout=timeout)
        elif method == 'PUT':
            return self.session.put(url, headers=headers, json=data, timeout=timeout)
        elif method == 'DELETE':
            return self.session.delete(url, headers=headers, json=data, timeout=timeout)
        elif method == 'PATCH':
            return self.session.patch(url, headers=headers, json=data, timeout=timeout)
        else:
            raise ValueError(f"不支持的请求方法: {method}")

    def _parse_json(self, data):
        """解析JSON字段"""
        if data is None:
            return {}
        if isinstance(data, str):
            try:
                return json.loads(data) if data.strip() else {}
            except Exception:
                return {}
        return data


# ============================================================
# 自测
# ============================================================
if __name__ == "__main__":
    executor = APIExecutor(base_url='https://httpbin.org')

    case = {
        'case_id': 'TC001',
        'case_name': '测试GET请求',
        'target': '/get',
        'request_method': 'GET',
        'timeout': 10,
        'assertions': [
            {'type': 'status_code', 'expect': 200},
            {'type': 'json_path_not_null', 'path': 'url'}
        ]
    }

    result = executor.execute(case)
    print(f"状态: {result['status']}")
    print(f"响应时间: {result['response_time']}ms")
    print(f"断言: {result['assertion_summary']}")
    print(f"错误: {result.get('error_message', '')}")