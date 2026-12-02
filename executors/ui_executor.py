'''
#！ /usr/bin/nev python
#  encoding:utf-8
UI测试执行器 -playwright 方法
@ author:xus
@ file:ui_executor.py
@ time:2026/8/14 15:10
'''
"""
executors/ui_executor.py - UI执行器
执行UI界面自动化测试
    # 功能：
    # - 初始化浏览器 (Selenium)
    # - 执行UI操作 (open/click/input/scroll/wait)
    # - 执行操作序列 (sequence)
    # - 执行登录 (login)
    # - 执行断言 (element_exists, element_text, url_contains)
    # - 失败时截图
    # - 关闭浏览器
"""

"""
executors/ui_executor.py - UI执行器
"""
import os
import time
import json
from datetime import datetime
from executors.base_executor import BaseExecutor


class UIExecutor(BaseExecutor):
    """UI 测试执行器"""

    def __init__(self, headless=True, browser_type='chromium'):
        super().__init__()
        self.headless = headless
        self.browser_type = browser_type
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None

        BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.screenshot_dir = os.path.join(BASE_DIR, 'data', 'screenshots')
        os.makedirs(self.screenshot_dir, exist_ok=True)

    # =====================浏览器初始化和关闭=====================
    def _init_browser(self):
        if self.page is not None:
            return
        try:
            from playwright.sync_api import sync_playwright
            self.playwright = sync_playwright().start()

            launcher = {
                'firefox': self.playwright.firefox,
                'webkit': self.playwright.webkit,
            }.get(self.browser_type, self.playwright.chromium)

            self.browser = launcher.launch(
                headless=self.headless,
                args=['--no-sandbox', '--disable-dev-shm-usage']
            )
            self.context = self.browser.new_context(
                viewport={'width': 1920, 'height': 1080},
                ignore_https_errors=True
            )
            self.page = self.context.new_page()
            self.page.set_default_timeout(15000)  # ⭐ 调整默认超时为 15 秒，避免等待太久
            self.page.set_default_navigation_timeout(30000)
        except ImportError:
            raise ImportError("请安装 playwright")

    def _close_browser(self):
        try:
            if self.page:
                self.page.close()
                self.page = None
            if self.context:
                self.context.close()
                self.context = None
            if self.browser:
                self.browser.close()
                self.browser = None
            if self.playwright:
                self.playwright.stop()
                self.playwright = None
        except Exception:
            pass

    # ====================执行入口===================
    def execute(self, case):
        self.before_execute()

        try:
            self._init_browser()

            self.result['request_snapshot'] = {
                'target': case.get('target'),
                'action_mode': case.get('action_mode', 'single'),
                'action': case.get('action'),
                'locator': case.get('locator'),
                'input_value': case.get('input_value')
            }

            action_mode = case.get('action_mode', 'single')

            if action_mode == 'single':
                op_result = self._execute_single(case)
            elif action_mode == 'sequence':
                op_result = self._execute_sequence(case)
            elif action_mode == 'login':
                op_result = self._execute_login(case)
            elif action_mode == 'assert':
                op_result = {'action': "assert", 'success': True}
            elif action_mode == 'wait_and_assert':
                seconds = float(case.get('timeout', 3))
                self.page.wait_for_timeout(int(seconds * 1000))
                op_result = {'action': 'wait_and_assert', 'waited': seconds, 'success': True}
            else:
                raise ValueError(f'不支持的操作模式:{action_mode}')

            self.result['actual_result'] = op_result

            # 执行断言
            assertions = self.parse_assertions(case.get('assertions'))
            actual = self._build_actual_result(assertions)
            result = self.execute_assertions(assertions, actual)

            self.result['assertion_results'] = result['results']
            self.result['assertion_summary'] = result['summary']

            if result['all_passed']:
                self.result['status'] = 'passed'
            else:
                self.result['status'] = 'failed'
                self.result['error_message'] = result['error_message']
                self.result['error_type'] = 'assertion'
                self.result['screenshot_path'] = self._take_screenshot(case.get('case_id', 'unknown'))

        except Exception as e:
            self.result['status'] = 'exception'
            self.result['error_type'] = 'exception'
            self.result['error_message'] = str(e)
            try:
                self.result['screenshot_path'] = self._take_screenshot(case.get('case_id', 'unknown'))
            except Exception:
                pass
        finally:
            self.after_execute()
            self._close_browser()

        return self.result

    # =====================操作实现=====================
    def _execute_single(self, case):
        action = case.get('action')
        locator = case.get('locator')
        value = case.get('input_value')
        target = case.get('target')

        if action == 'open':
            self.page.goto(target, wait_until='domcontentloaded')
            self.page.wait_for_timeout(1000)
            return {'action': 'open', 'url': target, 'success': True}
        elif action == 'click':
            self._locator(locator).click()
            self.page.wait_for_timeout(500)
            return {'action': 'click', 'locator': locator, 'success': True}
        elif action == 'input':
            self._locator(locator).fill(value or "")
            return {'action': 'input', 'locator': locator, 'value': value, 'success': True}
        elif action == 'scroll':
            self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            return {'action': 'scroll', 'success': True}
        elif action == 'wait':
            self.page.wait_for_timeout(int(float(value or 1) * 1000))
            return {"action": 'wait', 'success': True}
        elif action == 'hover':
            self._locator(locator).hover()
            return {"action": 'hover', 'success': True}
        elif action == 'select':
            self._locator(locator).select_option(value)
            return {"action": 'select', 'success': True}
        elif action == 'press':
            self._locator(locator).press(value)
            return {"action": 'press', 'success': True}
        elif action == 'assert':
            return {"action": 'assert', 'success': True}
        else:
            raise ValueError(f'不支持的操作:{action}')

    # ============序列操作 ==========
    def _execute_sequence(self, case):
        operations = self._parse_json(case.get('operations')) or []
        if isinstance(operations, dict):
            operations = [operations]

        results = []
        for op in operations:
            action = op.get('action')
            locator = op.get('locator')
            value = op.get('value')

            if action == 'open':
                # ⭐ 关键优化：如果用例的 target 有值，就强制用 target，忽略录制时的旧网址
                open_url = case.get('target') if case.get('target') else value
                self.page.goto(open_url, wait_until='domcontentloaded')
                self.page.wait_for_timeout(1000)
            elif action == 'click':
                self._locator(locator).click()
                self.page.wait_for_timeout(500)
            elif action == 'input':
                self._locator(locator).fill(value or "")
            elif action == 'wait':
                self.page.wait_for_timeout(int(float(value or 1) * 1000))
            elif action == 'hover':
                self._locator(locator).hover()
            elif action == 'select':
                self._locator(locator).select_option(value)
            elif action == 'clear':
                self._locator(locator).clear()
            elif action == 'press':
                self._locator(locator).press(value)
            elif action == 'scroll':
                self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            else:
                raise ValueError(f'序列操作不支持的操作:{action}')

            results.append({'action': action, 'success': True})

        return {'success': True, 'results': results}

    def _execute_login(self, case):
        ops = self._parse_json(case.get('operations'))
        if isinstance(ops, dict) and 'username' in ops:
            username = ops.get('username')
            password = ops.get('password')
            username_locator = ops.get('username_locator', '#username')
            password_locator = ops.get('password_locator', '#password')
            login_btn_locator = ops.get('login_btn_locator', '#loginBtn')

            self._locator(username_locator).fill(username)
            self._locator(password_locator).fill(password)
            self._locator(login_btn_locator).click()
            self.page.wait_for_timeout(2000)
            return {'action': 'login', 'username': username, 'success': True}
        else:
            return self._execute_sequence(case)

    # =========================元素定位方法 =========================
    def _locator(self, locator):
        if not locator:
            raise ValueError("元素定位器不能为空")

        # 兼容 Selenium 风格的前缀
        if locator.startswith('id='):
            return self.page.locator(f'#{locator[3:]}')
        elif locator.startswith('name='):
            return self.page.locator(f'[name="{locator[5:]}"]')
        elif locator.startswith('class='):
            return self.page.locator(f".{locator[6:]}")
        elif locator.startswith('css='):
            return self.page.locator(locator[4:])
        elif locator.startswith('xpath='):
            return self.page.locator(locator)
        elif locator.startswith('text='):
            return self.page.locator(locator)
        elif locator.startswith('link='):
            return self.page.locator(f"text={locator[5:]}")
        elif locator.startswith('//'):
            return self.page.locator(f"xpath={locator}")
        else:
            # Playwright 原生 CSS / 属性选择器格式
            return self.page.locator(locator)

    # ==========================断言结果==========================
    def _build_actual_result(self, assertions):
        actual = {
            'url': self.page.url,
            'title': self.page.title(),
            'element_found': False,
            'element_visible': False,
            'element_text': ''
        }
        for a in assertions:
            if a.get('type') in ['element_exists', 'element_visible', 'element_text', 'element_text_contains']:
                locator = a.get('locator')
                found, visible, text = self._get_element_info(locator)
                if found:
                    actual['element_found'] = True
                    actual['element_visible'] = visible
                    actual['element_text'] = text
        return actual

    def _get_element_info(self, locator):
        try:
            elem = self._locator(locator)
            elem.wait_for(state='attached', timeout=3000)
            found = elem.count() > 0
            visible = elem.is_visible() if found else False
            text = elem.inner_text() if found else ''
            return found, visible, text
        except Exception:
            return False, False, ''

    # =========================错误截图返回=========================
    def _take_screenshot(self, case_id):
        if not self.page:
            return ''
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filepath = os.path.join(self.screenshot_dir, f"{case_id}_{timestamp}.png")
        try:
            self.page.screenshot(path=filepath, full_page=True)
            return filepath
        except Exception:
            return ''

    # ========== 工具 ==========
    def _parse_json(self, data):
        if data is None:
            return None
        if isinstance(data, str):
            try:
                return json.loads(data) if data.strip() else None
            except Exception:
                return None
        return data


if __name__ == '__main__':
    print("=" * 60)
    print("🧪 UIExecutor 自测")
    print("=" * 60)

    executor = UIExecutor(headless=True)

    case = {
        'case_id': 'UI001',
        'case_name': 'SauceDemo 登录测试',
        'test_type': 'UI',
        'target': 'https://www.saucedemo.com',
        'action_mode': 'sequence',
        'operations': [
            {'action': 'open', 'value': 'https://www.saucedemo.com'},
            {'action': 'wait', 'value': 2},
            {'action': 'input', 'locator': '#user-name', 'value': 'standard_user'},
            {'action': 'input', 'locator': '#password', 'value': 'secret_sauce'},
            {'action': 'click', 'locator': '#login-button'},
            {'action': 'wait', 'value': 2}
        ],
        'assertions': [
            {'type': 'url_contains', 'expect': 'inventory.html'},
            {'type': 'element_exists', 'locator': '.inventory_list'}
        ]
    }

    result = executor.execute(case)
    print(f"状态: {result['status']}")
    print(f"响应时间: {result['response_time']}ms")
    print(f"断言摘要: {result['assertion_summary']}")
    if result.get('error_message'):
        print(f"错误: {result['error_message']}")
