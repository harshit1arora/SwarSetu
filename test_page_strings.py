"""The working pages translate from languages.json "pages", so every language needs every string."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LANGUAGES = json.loads((ROOT / "languages.json").read_text(encoding="utf-8"))
PAGES = ["index.html", "account.html", "history.html", "bank.html", "operator.html", "explore.html"]


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


class PageStrings(unittest.TestCase):
    def test_every_language_has_every_page_string(self):
        expected = set(LANGUAGES["en"]["pages"])
        for code, pack in LANGUAGES.items():
            with self.subTest(language=code):
                strings = pack.get("pages", {})
                self.assertEqual(set(strings) ^ expected, set(), "keys differ from English")
                self.assertEqual([k for k, v in strings.items() if not str(v).strip()], [], "empty strings")

    def test_pages_only_use_known_keys(self):
        english = set(LANGUAGES["en"]["pages"]) | set(LANGUAGES["en"]["home"])
        used = set()
        for name in PAGES:
            used |= set(re.findall(r'data-i18n(?:-aria|-placeholder|-title)?="([^"]+)"', read(name)))
        script = read("site.js")
        used |= set(re.findall(r'data-i18n="([^"]+)"', script))
        used |= set(re.findall(r"""\bt\('([A-Za-z]+)'\)""", script))
        used |= set(re.findall(r"""word\('([A-Za-z]+)',""", read("operator.js")))
        self.assertTrue(used)
        self.assertEqual(sorted(used - english), [])

    def test_operator_words_cover_every_case_value(self):
        pages = LANGUAGES["en"]["pages"]
        for stage in ("Open", "Claimed", "Resolved"):
            self.assertIn("stage" + stage, pages)
        for state in ("idle", "pending", "succeeded", "declined", "expired", "cancelled"):
            self.assertIn("state" + state.capitalize(), pages)

    def test_every_page_loads_the_shared_design(self):
        for name in PAGES:
            with self.subTest(page=name):
                html = read(name)
                self.assertIn('href="/css/base.css"', html)
                self.assertIn('href="/css/pages.css"', html)
                self.assertIn('<script src="/site.js" defer></script>', html)
                self.assertIn('class="workspace"' if name != "explore.html" else 'workspace', html)
        self.assertIn('href="/css/base.css"', read("home.html"))

    def test_page_scripts_keep_their_elements(self):
        ids = {
            "index.html": ["start", "end", "voice-status", "lang", "log", "words", "send", "turn", "replay", "new-chat",
                           "sample", "testmic", "audio-result", "hint", "state", "clock", "retry", "dial-info"],
            "account.html": ["signin", "signup", "account-title", "account-help", "account-form", "submit-account",
                             "account-message", "google-auth", "google-status", "mobile-form", "send-otp", "mobile-status"],
            "history.html": ["chats", "history-title", "history-status", "history-log"],
            "bank.html": ["login", "wallet", "clock", "cards", "review", "approve", "decline", "notice"],
            "operator.html": ["unlock", "key", "queue", "lock", "cases", "message"],
        }
        for name, wanted in ids.items():
            html = read(name)
            for element in wanted:
                with self.subTest(page=name, id=element):
                    self.assertEqual(html.count(f'id="{element}"'), 1)


if __name__ == "__main__":
    unittest.main()
