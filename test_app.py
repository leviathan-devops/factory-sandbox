import unittest

from app import greet, slugify


class TestGreet(unittest.TestCase):
    def test_greet(self):
        self.assertEqual(greet("Ada"), "hello Ada")


class TestSlugify(unittest.TestCase):
    def test_normal_words(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_leading_trailing_spaces(self):
        self.assertEqual(slugify("  Trim Me  "), "trim-me")

    def test_runs_collapse_to_single_hyphen(self):
        self.assertEqual(slugify("a--b, c!"), "a-b-c")
        self.assertEqual(slugify("a  b"), "a-b")

    def test_mixed_case(self):
        self.assertEqual(slugify("MiXeD CaSe"), "mixed-case")

    def test_empty_string(self):
        self.assertEqual(slugify(""), "")

    def test_whitespace_only(self):
        self.assertEqual(slugify("   "), "")

    def test_punctuation_only(self):
        self.assertEqual(slugify("!!! ..."), "")

    def test_leading_trailing_hyphens_stripped(self):
        self.assertEqual(slugify("-leading-"), "leading")


if __name__ == "__main__":
    unittest.main()
