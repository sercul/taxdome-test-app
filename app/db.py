from psycopg_pool import ConnectionPool

from app.config import DATABASE_URL

# Opened when the app starts (main.py) or when the tests start (conftest.py).
pool = ConnectionPool(DATABASE_URL, min_size=2, max_size=10, open=False)
