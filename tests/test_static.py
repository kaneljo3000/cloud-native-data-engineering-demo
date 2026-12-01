import os
import unittest

os.environ["DATABASE_URL"] = "sqlite://"

from fastapi.testclient import TestClient  # noqa: E402

import app as app_module  # noqa: E402


class StaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app_module.Base.metadata.create_all(app_module.engine)
        cls.client = TestClient(app_module.app)

    def test_root_serves_html(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("<form", r.text)
        self.assertIn("logo.png", r.text)

    def test_static_assets_served(self):
        for path in ("/app.js", "/style.css", "/logo.png"):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_api_routes_not_shadowed_by_static(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.json()["status"], "ok")

    def test_unknown_api_path_is_404_not_html(self):
        r = self.client.get("/api/nope")
        self.assertEqual(r.status_code, 404)

    def test_frontend_never_writes_data_with_innerhtml(self):
        js = self.client.get("/app.js").text
        self.assertNotIn("innerHTML", js)


if __name__ == "__main__":
    unittest.main()
