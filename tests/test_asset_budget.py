"""Public UI bundles do not share the banking request budget."""
import unittest
from unittest.mock import patch
from flask import Flask
from backend import mobile_auth


class AssetBudget(unittest.TestCase):
    def test_only_exact_public_get_is_excluded(self):
        app = Flask(__name__)
        mobile_auth.install(app)
        with patch.object(mobile_auth, "limit", return_value=False) as budget:
            for path in ("/metrics.js", "/assistance.js", "/fonts/instrument-sans-latin.woff2", "/saathi.css"):
                with app.test_request_context(path):
                    self.assertIsNone(app.preprocess_request())
            budget.assert_not_called()
            for path, method in (("/metrics.js","POST"),("/api/turn","POST"),("/desk","GET"),
                                 ("/api/sample/login","POST"),("/api/other.js","GET")):
                with app.test_request_context(path, method=method):
                    self.assertEqual(app.preprocess_request()[1],429)
