import unittest

import app


class TestGreet(unittest.TestCase):
    def test_greet_returns_hello_name(self):
        self.assertEqual(app.greet("Ada"), "hello Ada")

    def test_greet_empty_name(self):
        self.assertEqual(app.greet(""), "hello ")


class TestNormalizeWhitespace(unittest.TestCase):
    def test_normal_spaces_collapsed(self):
        self.assertEqual(
            app.normalize_whitespace("  hello   world  "), "hello world"
        )

    def test_tabs_and_newlines_collapsed(self):
        self.assertEqual(app.normalize_whitespace("a\tb\nc"), "a b c")

    def test_leading_trailing_whitespace_stripped(self):
        self.assertEqual(
            app.normalize_whitespace("\t\n lead \t"), "lead"
        )

    def test_empty_string(self):
        self.assertEqual(app.normalize_whitespace(""), "")

    def test_whitespace_only(self):
        self.assertEqual(app.normalize_whitespace("   "), "")


if __name__ == "__main__":
    unittest.main()
