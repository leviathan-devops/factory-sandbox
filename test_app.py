import unittest

from app import greet, truncate_label


class TestGreet(unittest.TestCase):
    def test_greet(self):
        self.assertEqual(greet("x"), "hello x")

    def test_greet_name(self):
        self.assertEqual(greet("Ada"), "hello Ada")


class TestTruncateLabel(unittest.TestCase):
    def test_unchanged_when_shorter(self):
        self.assertEqual(truncate_label("hi", 5), "hi")

    def test_exact_fit(self):
        self.assertEqual(truncate_label("hello", 5), "hello")

    def test_truncated_with_ellipsis(self):
        result = truncate_label("hello world", 8)
        self.assertEqual(result, "hello...")
        self.assertLessEqual(len(result), 8)

    def test_max_len_small_returns_raw_slice(self):
        self.assertEqual(truncate_label("hello world", 3), "hel")
        self.assertEqual(truncate_label("hello world", 2), "he")
        self.assertEqual(truncate_label("hello world", 1), "h")

    def test_empty_string(self):
        self.assertEqual(truncate_label("", 1), "")

    def test_max_len_less_than_one_raises(self):
        with self.assertRaises(ValueError):
            truncate_label("hello", 0)
        with self.assertRaises(ValueError):
            truncate_label("hello", -1)


if __name__ == "__main__":
    unittest.main()
