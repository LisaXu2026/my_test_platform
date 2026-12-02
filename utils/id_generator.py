'''
#！ /usr/bin/nev python
#  encoding:utf-8
ID 生成工具（批次ID，报告ID,分享的token）
这个生成工具只生成：batch_id(批次id),report_id(报告id），share_token(报告分享的token)
其他例如，数据库表字段自增：项目ID、用例唯一id
需要读excel或者用户自己添加的：project_key,case_id
@ author:xus
@ file:id_generator.py
@ time:2026/8/14 15:05
'''
"""
id_generator.py - ID 生成工具
职责：生成系统自动需要的唯一 ID（批次号、报告号、分享令牌）
"""

"""
id_generator.py - ID生成工具
职责：生成系统自动需要的唯一 ID（批次号、报告号）
"""

import uuid
from datetime import datetime


def generate_batch_id():
    """生成批次ID，格式: BATCH_20260115_A7F"""
    timestamp = datetime.now().strftime('%Y%m%d')
    suffix = uuid.uuid4().hex[:3].upper()
    return f"BATCH_{timestamp}_{suffix}"


def generate_report_id():
    """生成报告ID，格式: RPT_20260115_A7F"""
    timestamp = datetime.now().strftime('%Y%m%d')
    suffix = uuid.uuid4().hex[:3].upper()
    return f"RPT_{timestamp}_{suffix}"


def generate_share_token():
    """生成分享令牌，16位随机字符串"""
    return uuid.uuid4().hex[:16]


if __name__ == '__main__':
    print("=" * 40)
    print("🧪 IDGenerator 自测")
    print("=" * 40)
    print(f"批次ID:   {generate_batch_id()}")
    print(f"报告ID:   {generate_report_id()}")
    print(f"分享令牌: {generate_share_token()}")
    print("=" * 40)