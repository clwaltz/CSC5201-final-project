import os
from urllib.parse import urlparse

import pymysql

def connect():
    url = urlparse(os.environ['DATABASE_URL'])
    return pymysql.connect(
        host=url.hostname,
        port=url.port or 3306,
        user=url.username,
        password=url.password,
        database=url.path.lstrip('/'),
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True
    )
