"""Regression checks for concurrent rate budgets and deployment initialization."""
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import MagicMock, patch
import server
from backend import mobile_auth, storage


class VoiceScale(unittest.TestCase):
    def test_bucket_atomicity_and_expiry(self):
        with tempfile.TemporaryDirectory() as d, patch.object(server, "DB", Path(d)/"sandbox.db"), patch.dict(os.environ, DATABASE_URL="", VERCEL="", SWAR_CUSTOMER_MODE=""):
            server.init()
            with patch.object(mobile_auth.time, "time", return_value=100):
                with ThreadPoolExecutor(max_workers=6) as pool:
                    self.assertEqual(sum(pool.map(lambda _: mobile_auth.limit("trial", 3, 10), range(10))), 3)
                self.assertTrue(mobile_auth.limit("separate", 1, 10))
            with patch.object(mobile_auth.time, "time", return_value=110):
                self.assertTrue(mobile_auth.limit("trial", 3, 10))

    def test_refused_audio_does_not_exhaust_other_users(self):
        with tempfile.TemporaryDirectory() as d, patch.object(server,"DB",Path(d)/"demo.db"), patch.dict(os.environ,DATABASE_URL="",VERCEL="",SWAR_CUSTOMER_MODE=""):
            server.init()
            def reserve(user):
                return mobile_auth.within_limits((user,1,60),("shared",2,60))
            self.assertTrue(reserve("first"))
            self.assertFalse(reserve("first"))
            self.assertTrue(reserve("second"))
            self.assertFalse(reserve("third"))

    def test_bootstrap_skips_only_matching_deployment(self):
        db = MagicMock(spec=storage.Postgres)
        with patch.dict(os.environ, VERCEL_DEPLOYMENT_ID="deploy-a"), patch.object(storage, "connect", return_value=db), patch.object(server.chats, "create_tables") as schema, patch.object(server.customers, "seed"):
            db.execute.return_value.fetchone.return_value=("deploy-a",)
            server.init()
            schema.assert_not_called()
            db.execute.return_value.fetchone.return_value=("deploy-b",)
            server.init()
            schema.assert_called_once()
