import unittest

from app import greet, reverse_words, slugify


class TestGreet(unittest.TestCase):
    def test_greet(self):
        self.assertEqual(greet("x"), "hello x")


class TestReverseWords(unittest.TestCase):
    def test_multiple_words(self):
        self.assertEqual(reverse_words("hello world"), "world hello")

    def test_extra_whitespace(self):
        self.assertEqual(reverse_words("  a   b  c "), "c b a")

    def test_single_word(self):
        self.assertEqual(reverse_words("word"), "word")

    def test_empty_string(self):
        self.assertEqual(reverse_words(""), "")


class TestSlugify(unittest.TestCase):
    def test_normal_words(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_mixed_case(self):
        self.assertEqual(slugify("MiXeD CaSe"), "mixed-case")

    def test_leading_trailing_spaces(self):
        self.assertEqual(slugify("  Trim Me  "), "trim-me")

    def test_punctuation_and_spaces(self):
        self.assertEqual(slugify("a--b, c!"), "a-b-c")

    def test_leading_trailing_hyphens_stripped(self):
        self.assertEqual(slugify("-leading-"), "leading")

    def test_empty_string(self):
        self.assertEqual(slugify(""), "")

    def test_punctuation_only(self):
        self.assertEqual(slugify("!!! ..."), "")

    def test_whitespace_only(self):
        self.assertEqual(slugify("   "), "")


if __name__ == "__main__":
    unittest.main()
