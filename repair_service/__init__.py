# Use PyMySQL as MySQLdb driver (helps on Windows if mysqlclient fails to build).
try:
    import pymysql

    pymysql.install_as_MySQLdb()
except ImportError:
    pass
