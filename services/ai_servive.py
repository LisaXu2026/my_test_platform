'''
#！ /usr/bin/nev python
#  encoding:utf-8
解析需求文档，生成传统的测试用例
@ author:xus
@ file:ai_servive.py
@ time:2026/10/18 10:18
'''

import os
import json
import requests
from dotenv import load_dotenv

load_dotenv()


class AIService:
    def __init__(self):
        self.api_key = os.getenv('LLM_API_KEY', '')
        self.base_url = os.getenv('LLM_BASE_URL', 'https://api.deepseek.com/v1')
        self.model = os.getenv('LLM_MODEL', 'deepseek-chat')

    def generate_manual_cases(self, requirement_text):
        """将需求文本发送给大模型，返回传统测试用例列表"""
        if not self.api_key:
            raise ValueError("未配置 LLM_API_KEY，请在 .env 中配置大模型 API Key")

        system_prompt = """
        你是一个资深的测试工程师。请根据用户提供的需求文档，提取业务逻辑，生成功能测试用例。
        必须严格按照以下 JSON 数组格式输出，不要有任何 Markdown 代码块标记（如 ```json），直接输出纯 JSON 字符串。
        每个用例包含以下字段：
        - req_code: 需求编码 (如果文档里没有，暂时留空，后续系统会自动填)
        - test_code: 测试编码，如 TC_001
        - test_module: 测试模块，如 登录模块
        - test_type: 测试类型，如 功能测试/边界测试/异常测试
        - preconditions: 前置条件，如 用户已注册
        - steps: 操作步骤，用数字标号，如 1.打开登录页 2.输入账号密码 3.点击登录
        - test_data: 测试数据，如 账号:admin, 密码:123456
        - expected_result: 预期结果，如 登录成功，跳转至首页
        - actual_result: 留空
        - status: "未执行"

        示例输出格式：
        [
          {
            "req_code": "", "test_code": "TC_001", "test_module": "登录模块", "test_type": "功能测试",
            "preconditions": "用户已注册", "steps": "1.打开登录页 2.输入账号密码 3.点击登录",
            "test_data": "账号:admin, 密码:123456", "expected_result": "登录成功，跳转至首页", "actual_result": "", "status": "未执行"
          }
        ]
        """

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"以下是我的需求文档：\n\n{requirement_text}"}
            ],
            "temperature": 0.1
        }

        api_url = f"{self.base_url.rstrip('/')}/chat/completions"
        response = requests.post(api_url, headers=headers, json=payload, timeout=120)

        if response.status_code != 200:
            raise Exception(f"AI 接口调用失败: {response.text}")

        ai_content = response.json()['choices'][0]['message']['content']
        ai_content = ai_content.replace("```json", "").replace("```", "").strip()

        try:
            return json.loads(ai_content)
        except Exception:
            raise Exception(f"AI 返回的数据不是标准的 JSON 格式，解析失败。原始内容：\n{ai_content}")