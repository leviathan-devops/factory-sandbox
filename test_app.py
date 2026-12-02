import unittest

from app import greet, reverse_words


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


if __name__ == "__main__":
    unittest.main()
