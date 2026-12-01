import unittest

from app import greet, is_palindrome


class TestGreet(unittest.TestCase):
    def test_greet(self):
        self.assertEqual(greet("world"), "hello world")


class TestIsPalindrome(unittest.TestCase):
    def test_classic_phrase(self):
        self.assertTrue(is_palindrome("A man, a plan, a canal: Panama"))

    def test_simple_word(self):
        self.assertTrue(is_palindrome("racecar"))

    def test_non_palindrome(self):
        self.assertFalse(is_palindrome("hello"))

    def test_empty_string(self):
        self.assertTrue(is_palindrome(""))

    def test_mixed_case_punctuation(self):
        self.assertTrue(is_palindrome("Madam, I'm Adam"))
        self.assertFalse(is_palindrome("Hello, World!"))

    def test_punctuation_only(self):
        self.assertTrue(is_palindrome("!!!"))


if __name__ == "__main__":
    unittest.main()
