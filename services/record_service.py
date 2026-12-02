'''
#！ /usr/bin/nev python
#  encoding:utf-8
调用playwright，通过手动操作页面，来自动生成对应的元素定位方法，生成测试用例
生成后，支持测试用例的修改、删除
确认后，选择保存到数据库正式表，或者支持excel导出
@ author:xus
@ file:record_service.py
@ time:2026/10/18 11:15
'''
import time
import threading
from playwright.sync_api import sync_playwright
from utils.db_utils import execute_insert


class RecordService:
    _browser_instance = None
    _stop_signal = False

    @classmethod
    def start_recording(cls, url):
        cls._stop_signal = False

        def record():
            with sync_playwright() as p:
                cls._browser_instance = p.chromium.launch(headless=False)
                page = cls._browser_instance.new_page()

                # 接收前端 JS 发过来的动作
                def handle_record(action, locator, value):
                    sql = "INSERT INTO record_logs (action, locator, input_value) VALUES (%s, %s, %s)"
                    execute_insert(sql, (action, locator, value))

                page.expose_function("recordAction", handle_record)

                # ⭐ 1. 自动注入：把打开网页和等待页面加载直接塞进数据库作为前两步
                handle_record('open', '', url)
                handle_record('wait', '', '2')  # 默认等 2 秒，防止页面没加载完就操作

                # ⭐ 2. 核心注入：智能生成定位器 + 监听 input/change
                page.add_init_script("""
                    window.isRecording = true;

                    function getLocator(el) {
                        if (!el) return '';
                        // 1. ID 优先
                        if (el.id) return '#' + el.id;
                        // 2. data-testid 其次
                        if (el.getAttribute('data-testid')) return '[data-testid="' + el.getAttribute('data-testid') + '"]';
                        // 3. name 属性
                        if (el.name) return '[name="' + el.name + '"]';
                        // 4. placeholder 属性
                        if (el.getAttribute('placeholder')) return '[placeholder="' + el.getAttribute('placeholder') + '"]';
                        // 5. class (取第一个)
                        if (el.className && typeof el.className === 'string') {
                            let cls = el.className.trim().split(/\\s+/)[0];
                            if (cls) return '.' + cls;
                        }
                        // 6. 最终兜底标签名
                        return el.tagName.toLowerCase();
                    }

                    document.addEventListener('click', function(e) {
                        if (!window.isRecording) return;
                        window.recordAction('click', getLocator(e.target), '');
                    }, true);

                    document.addEventListener('change', function(e) {
                        if (!window.isRecording) return;
                        let el = e.target;
                        if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT') {
                            window.recordAction('input', getLocator(el), el.value);
                        }
                    }, true);
                """)

                try:
                    page.goto(url)
                    while not cls._stop_signal:
                        time.sleep(0.5)
                except Exception:
                    pass
                finally:
                    try:
                        cls._browser_instance.close()
                    except:
                        pass
                    cls._browser_instance = None

        threading.Thread(target=record, daemon=True).start()

    @classmethod
    def stop_recording(cls):
        cls._stop_signal = True