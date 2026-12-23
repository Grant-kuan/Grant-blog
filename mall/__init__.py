"""MySQL 驱动适配。

Django 的 MySQL 后端要求 mysqlclient；本地用 pymysql 功能等价，
这里把它伪装成 MySQLdb 驱动并补上版本号。
"""
try:
    import pymysql

    pymysql.version_info = (2, 2, 1, 'final', 0)
    pymysql.install_as_MySQLdb()
except ImportError:
    pass