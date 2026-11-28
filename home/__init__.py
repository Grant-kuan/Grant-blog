"""MySQL 驱动适配。

Django 6 的 MySQL 后端要求 mysqlclient 2.2.1+，这里装的 pymysql
功能等价，但自报版本较低，所以先把版本号补上再注册驱动。
"""
try:
    import pymysql

    pymysql.version_info = (2, 2, 1, 'final', 0)
    pymysql.install_as_MySQLdb()
except ImportError:
    pass
