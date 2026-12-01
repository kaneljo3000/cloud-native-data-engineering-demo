import os
import unittest
from unittest import mock

from sqlalchemy.engine import make_url

import config


class DatabaseUrlTests(unittest.TestCase):
    def test_password_with_special_characters_survives(self):
        password = 'p\\w%41@:/#"x'
        env = {"DB_HOST": "db.example", "DB_USER": "admin", "DB_PASSWORD": password, "DB_NAME": "classicmodels"}
        with mock.patch.dict(os.environ, env, clear=False):
            os.environ.pop("DATABASE_URL", None)
            url = make_url(config.build_database_url())
        self.assertEqual(url.password, password)
        self.assertEqual(url.host, "db.example")
        self.assertEqual(url.username, "admin")
        self.assertEqual(url.database, "classicmodels")

    def test_defaults_when_nothing_is_set(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            url = make_url(config.build_database_url())
        self.assertEqual(url.drivername, "mysql+mysqlconnector")
        self.assertEqual((url.host, url.port, url.username, url.database), ("localhost", 3306, "root", "classicmodels"))
        self.assertIsNone(url.password)

    def test_empty_password_means_no_password(self):
        with mock.patch.dict(os.environ, {"DB_PASSWORD": ""}, clear=True):
            self.assertIsNone(make_url(config.build_database_url()).password)

    def test_database_url_env_wins(self):
        with mock.patch.dict(os.environ, {"DATABASE_URL": "sqlite://"}):
            self.assertEqual(config.build_database_url(), "sqlite://")


if __name__ == "__main__":
    unittest.main()
