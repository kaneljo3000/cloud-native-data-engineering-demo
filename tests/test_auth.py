import os
import unittest

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SESSION_SECRET"] = "test-secret"
os.environ["DEMO_USER"] = "demo"
os.environ["DEMO_PASSWORD"] = "classic-demo"

from fastapi.testclient import TestClient  # noqa: E402

import app as app_module  # noqa: E402
import auth  # noqa: E402

TTL = 8 * 3600


class TokenTests(unittest.TestCase):
    def test_token_round_trip(self):
        self.assertEqual(auth.verify_token(auth.create_token("demo")), "demo")

    def test_tampered_token_rejected(self):
        token = auth.create_token("demo")
        flipped = token[:-1] + ("A" if token[-1] != "A" else "B")
        self.assertIsNone(auth.verify_token(flipped))

    def test_garbage_token_rejected(self):
        for bad in ("", "abc", "a.b.c", "....", "not base64!.sig"):
            self.assertIsNone(auth.verify_token(bad))

    def test_expired_token_rejected(self):
        token = auth.create_token("demo", now=1000.0)
        self.assertEqual(auth.verify_token(token, now=1000.0 + TTL - 1), "demo")
        self.assertIsNone(auth.verify_token(token, now=1000.0 + TTL + 1))

    def test_wrong_signing_key_rejected(self):
        token = auth.create_token("demo")
        os.environ["SESSION_SECRET"] = "other-secret"
        try:
            self.assertIsNone(auth.verify_token(token))
        finally:
            os.environ["SESSION_SECRET"] = "test-secret"


class CredentialTests(unittest.TestCase):
    def test_correct_credentials_accepted(self):
        self.assertTrue(auth.check_credentials("demo", "classic-demo"))

    def test_wrong_user_or_password_rejected(self):
        self.assertFalse(auth.check_credentials("demo", "wrong"))
        self.assertFalse(auth.check_credentials("other", "classic-demo"))
        self.assertFalse(auth.check_credentials("", ""))


class EndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app_module.Base.metadata.create_all(app_module.engine)
        cls.client = TestClient(app_module.app)

    def test_login_success_returns_token(self):
        r = self.client.post("/api/login", json={"username": "demo", "password": "classic-demo"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(auth.verify_token(r.json()["token"]), "demo")

    def test_login_wrong_password_401_without_token(self):
        r = self.client.post("/api/login", json={"username": "demo", "password": "nope"})
        self.assertEqual(r.status_code, 401)
        self.assertNotIn("token", r.json())

    def test_customers_require_token(self):
        for headers in ({}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer"},
                        {"Authorization": "Bearer garbage"}):
            for method, url in (("get", "/api/customers"), ("get", "/api/customers/103"),
                                ("put", "/api/customers/103")):
                kwargs = {"json": {"city": "X"}} if method == "put" else {}
                r = getattr(self.client, method)(url, headers=headers, **kwargs)
                self.assertEqual(r.status_code, 401, (method, url, headers))

    def test_health_and_login_open(self):
        self.assertEqual(self.client.get("/api/health").status_code, 200)
        self.assertNotEqual(self.client.post("/api/login", json={}).status_code, 401)


if __name__ == "__main__":
    unittest.main()
