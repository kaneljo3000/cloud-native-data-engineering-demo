import os

from sqlalchemy.engine import URL


def build_database_url() -> str:
    """DATABASE_URL wins; otherwise build a MySQL URL from the DB_* variables.

    The password is read straight from DB_PASSWORD (never formatted into a string)
    so characters like \\ % @ survive.
    """
    if os.getenv("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    url = URL.create(
        "mysql+mysqlconnector",
        username=os.getenv("DB_USER") or "root",
        password=os.getenv("DB_PASSWORD") or None,
        host=os.getenv("DB_HOST") or "localhost",
        port=3306,
        database=os.getenv("DB_NAME") or "classicmodels",
    )
    return url.render_as_string(hide_password=False)
