'''
#！ /usr/bin/nev python
#  encoding:utf-8
数据库连接工具
支持数据库连接
@ author:xus
@ file:db_utils.py
@ time:2026/8/14 15:05
'''
"""
db_utils.py - 数据库连接工具
职责：统一管理数据库连接
"""

import pymysql
import os
from dotenv import load_dotenv
from urllib.parse import urlparse

# 加载环境变量
load_dotenv()


def get_db_config():
    """获取数据库配置（支持 URL 和单独配置）"""
    # 优先使用 DATABASE_URL
    database_url = os.getenv('DATABASE_URL')
    if database_url:
        parsed = urlparse(database_url)
        params = {}
        if parsed.query:
            for param in parsed.query.split('&'):
                if '=' in param:
                    key, value = param.split('=', 1)
                    params[key] = value
        return {
            'host': parsed.hostname or 'localhost',
            'port': parsed.port or 3306,
            'user': parsed.username or 'root',
            'password': parsed.password or '',
            'database': parsed.path.lstrip('/') or 'test_platform',
            'charset': params.get('charset', 'utf8mb4'),
            'autocommit': False,
            'cursorclass': pymysql.cursors.DictCursor
        }

    # 否则使用单独配置
    return {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': int(os.getenv('DB_PORT', 3306)),
        'user': os.getenv('DB_USER', 'root'),
        'password': os.getenv('DB_PASSWORD', ''),
        'database': os.getenv('DB_NAME', 'test_platform'),
        'charset': 'utf8mb4',
        'autocommit': False,
        'cursorclass': pymysql.cursors.DictCursor
    }


def get_db_connection():
    """获取数据库连接"""
    try:
        conn = pymysql.connect(**get_db_config())
        return conn
    except pymysql.Error as e:
        print(f"连接数据库失败: {e}")
        raise


def execute_query(sql, params=None):
    """执行查询，返回所有结果（字典列表）"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params or ())
        result = cursor.fetchall()
        cursor.close()
        return result
    finally:
        conn.close()


def execute_one(sql, params=None):
    """执行查询，返回第一条结果（字典）"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params or ())
        result = cursor.fetchone()
        cursor.close()
        return result
    finally:
        conn.close()


def execute_insert(sql, params=None):
    """执行插入，返回自增 ID"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params or ())
        last_id = cursor.lastrowid
        conn.commit()
        cursor.close()
        return last_id
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def execute_update(sql, params=None):
    """执行更新，返回影响行数"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        affected = cursor.execute(sql, params or ())
        conn.commit()
        cursor.close()
        return affected
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def execute_delete(sql, params=None):
    """执行删除，返回影响行数"""
    return execute_update(sql, params)


def execute_many(sql, params_list):
    """批量执行，返回影响行数"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        affected = cursor.executemany(sql, params_list)   # ✅ 修正：executemany
        conn.commit()
        cursor.close()
        return affected
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def test_connection():
    """测试数据库连接是否正常"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        result = cursor.fetchone()
        cursor.close()
        conn.close()
        return result is not None
    except Exception as e:
        print(f"数据库连接测试失败: {e}")
        return False


# ============================================================
# 自测代码
# ============================================================
if __name__ == "__main__":
    print("=" * 60)
    print("🧪 db_utils 自测")
    print("=" * 60)

    # 1. 连接测试
    print("\n1️⃣ 数据库连接测试")
    if test_connection():
        print("   ✅ 连接成功")
    else:
        print("   ❌ 连接失败")
        exit(1)

    # 2. 查询测试
    print("\n2️⃣ execute_query 查询测试")
    results = execute_query("SELECT * FROM projects")
    print(f"   ✅ 查询到 {len(results)} 条数据")
    for row in results[:3]:   # 只显示前3条
        print(f"   - {row}")

    # 3. execute_one 测试
    print("\n3️⃣ execute_one 查询测试")
    one = execute_one("SELECT * FROM projects LIMIT 1")
    print(f"   ✅ 查询结果: {one}")

    # 4. execute_insert 测试（注释掉，避免污染数据库）
    # print("\n4️⃣ execute_insert 插入测试")
    # new_id = execute_insert(
    #     "INSERT INTO projects (project_name, project_key) VALUES (%s, %s)",
    #     ("测试项目", "TEST_PROJECT")
    # )
    # print(f"   ✅ 插入成功，新ID: {new_id}")

    # 5. execute_update 测试（注释掉，避免污染数据库）
    # print("\n5️⃣ execute_update 更新测试")
    # affected = execute_update(
    #     "UPDATE projects SET project_key = %s WHERE id = %s",
    #     ("new_key", 1)
    # )
    # print(f"   ✅ 更新成功，影响行数: {affected}")

    print("\n" + "=" * 60)
    print("✅ 测试完成")
    print("=" * 60)