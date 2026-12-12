"""The landing page renders every string from languages.json, so each language needs them all."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = json.loads((ROOT / "data/languages.json").read_text(encoding="utf-8"))
HOME = (ROOT / "frontend/pages/home.html").read_text(encoding="utf-8")
SCRIPT = (ROOT / "frontend/js/home.js").read_text(encoding="utf-8")


class LandingStrings(unittest.TestCase):
    def test_thirteen_languages(self):
        self.assertEqual(len(LANGUAGES), 13)

    def test_every_language_has_every_landing_string(self):
        expected = set(LANGUAGES["en"]["home"])
        for code, pack in LANGUAGES.items():
            with self.subTest(language=code):
                strings = pack.get("home", {})
                self.assertEqual(set(strings) ^ expected, set(), "keys differ from English")
                empty = [key for key, text in strings.items() if not str(text).strip()]
                self.assertEqual(empty, [], "empty strings")

    def test_page_only_uses_known_keys(self):
        english = LANGUAGES["en"]["home"]
        used = set(re.findall(r'data-i18n(?:-aria|-accent)?="([^"]+)"', HOME))
        for case in re.findall(r'data-case="([A-Za-z]+)"', HOME):
            used |= {"uc" + case, "q" + case, "a" + case}
        used |= set(re.findall(r'data-(?:line|topic)="([A-Za-z]+)"', HOME))
        used |= set(re.findall(r"""\bt\('([A-Za-z]+)'\)""", SCRIPT))
        used |= set(re.findall(r"""lineIn\([^,]+, '([A-Za-z]+)'\)""", SCRIPT))
        self.assertTrue(used)
        self.assertEqual(sorted(used - set(english)), [])

    def test_english_button_text(self):
        self.assertEqual(LANGUAGES["en"]["home"]["ctaDesk"], "Open voice desk")
        self.assertIn('data-i18n="ctaDesk">Open voice desk<', HOME)

    def test_demo_has_six_use_cases(self):
        self.assertEqual(re.findall(r'data-case="([A-Za-z]+)"', HOME),
                         ["Lost", "Balance", "Txns", "Emi", "Fd", "Human"])

    def test_serif_accent_only_on_the_hero_word(self):
        for code, pack in LANGUAGES.items():
            for key, text in pack["home"].items():
                with self.subTest(language=code, key=key):
                    stars = text.count("*")
                    self.assertIn(stars, (0, 2) if key == "heroTitle" else (0,))
        self.assertEqual(HOME.count('class="accent"'), 1)

    def test_self_hosted_fonts_exist(self):
        fonts = ROOT / "public" / "fonts"
        for name in ["instrument-sans-latin", "instrument-serif-italic"] + [
                "noto-sans-" + s for s in ("devanagari", "tamil", "bengali", "gujarati", "gurmukhi",
                                           "kannada", "malayalam", "telugu", "oriya")]:
            with self.subTest(font=name):
                self.assertEqual((fonts / (name + ".woff2")).read_bytes()[:4], b"wOF2")

    def test_english_markup_matches_english_strings(self):
        english = LANGUAGES["en"]["home"]
        for key, text in re.findall(r'data-i18n="([^"]+)"[^>]*>([^<]*)<', HOME):
            with self.subTest(key=key):
                self.assertEqual(text, english[key])


if __name__ == "__main__":
    unittest.main()
