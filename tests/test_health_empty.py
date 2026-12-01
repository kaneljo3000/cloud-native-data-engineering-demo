import os
import unittest

os.environ["DATABASE_URL"] = "sqlite://"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app as app_module  # noqa: E402


class HealthWithoutDataTests(unittest.TestCase):
    """Health must still pass when the database is reachable but the customers table is missing."""

    def setUp(self):
        empty = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        session = sessionmaker(bind=empty)

        def override():
            db = session()
            try:
                yield db
            finally:
                db.close()

        app_module.app.dependency_overrides[app_module.get_db] = override

    def tearDown(self):
        app_module.app.dependency_overrides.clear()

    def test_health_ok_with_zero_customers_when_table_missing(self):
        r = TestClient(app_module.app).get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["customer_count"], 0)


class HealthFailureTests(unittest.TestCase):
    def tearDown(self):
        app_module.app.dependency_overrides.clear()

    def test_database_error_does_not_leak_details(self):
        class Broken:
            def execute(self, *_):
                raise RuntimeError("secret-host.rds.amazonaws.com user admin")

            def close(self):
                pass

        def override():
            yield Broken()

        app_module.app.dependency_overrides[app_module.get_db] = override
        r = TestClient(app_module.app).get("/api/health")
        self.assertEqual(r.status_code, 500)
        self.assertNotIn("secret-host", r.text)


if __name__ == "__main__":
    unittest.main()
