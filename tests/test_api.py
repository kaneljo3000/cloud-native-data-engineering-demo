import os
import unittest

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SESSION_SECRET"] = "test-secret"

from fastapi.testclient import TestClient  # noqa: E402

import app as app_module  # noqa: E402
import auth  # noqa: E402

CUSTOMERS = [
    (103, "Atelier graphique", "Schmitt", "Carine", "Nantes", None, "France"),
    (112, "Signal Gift Stores", "King", "Jean", "Las Vegas", "NV", "USA"),
    (114, "Australian Collectors, Co.", "Ferguson", "Peter", "Melbourne", "Victoria", "Australia"),
]


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app_module.Base.metadata.create_all(app_module.engine)
        with app_module.SessionLocal() as db:
            for cid, name, last, first, city, state, country in CUSTOMERS:
                db.add(app_module.Customer(
                    id=cid, customername=name, contactLastName=last,
                    contactFirstName=first, city=city, state=state, country=country))
            db.commit()
        cls.client = TestClient(app_module.app)
        cls.client.headers["Authorization"] = f"Bearer {auth.create_token('demo')}"

    def test_health_reports_customer_count(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["customer_count"], 3)

    def test_list_customers(self):
        r = self.client.get("/api/customers")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 3)
        self.assertEqual(
            set(r.json()[0]),
            {"id", "customername", "contactFirstName", "contactLastName", "city", "state", "country"},
        )

    def test_get_customer(self):
        r = self.client.get("/api/customers/112")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["customername"], "Signal Gift Stores")

    def test_get_missing_customer_404(self):
        self.assertEqual(self.client.get("/api/customers/999999").status_code, 404)

    def test_get_non_numeric_id_422(self):
        self.assertEqual(self.client.get("/api/customers/abc").status_code, 422)

    def test_update_customer_changes_fields(self):
        r = self.client.put("/api/customers/103", json={"city": "Lyon"})
        self.assertEqual(r.status_code, 200)
        got = self.client.get("/api/customers/103").json()
        self.assertEqual(got["city"], "Lyon")
        self.assertEqual(got["customername"], "Atelier graphique")

    def test_update_missing_customer_404(self):
        self.assertEqual(self.client.put("/api/customers/999999", json={"city": "X"}).status_code, 404)

    def test_update_too_long_value_is_422_not_500(self):
        r = self.client.put("/api/customers/103", json={"city": "x" * 51})
        self.assertEqual(r.status_code, 422)

    def test_update_state_keeps_other_fields(self):
        r = self.client.put("/api/customers/114", json={"state": "VIC"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["state"], "VIC")
        self.assertEqual(r.json()["country"], "Australia")


if __name__ == "__main__":
    unittest.main()
