import unittest

import app


class TestGreet(unittest.TestCase):
    def test_greet_returns_greeting(self):
        self.assertEqual(app.greet("world"), "hello world")

    def test_greet_empty_name(self):
        self.assertEqual(app.greet(""), "hello ")


class TestClampValue(unittest.TestCase):
    def test_in_range_returns_value(self):
        self.assertEqual(app.clamp_value(5.0, 1.0, 10.0), 5.0)

    def test_below_low_returns_low(self):
        self.assertEqual(app.clamp_value(-3.0, 0.0, 10.0), 0.0)

    def test_above_high_returns_high(self):
        self.assertEqual(app.clamp_value(15.0, 0.0, 10.0), 10.0)

    def test_boundary_equality_returns_value(self):
        self.assertEqual(app.clamp_value(0.0, 0.0, 10.0), 0.0)
        self.assertEqual(app.clamp_value(10.0, 0.0, 10.0), 10.0)

    def test_low_greater_than_high_raises(self):
        with self.assertRaises(ValueError):
            app.clamp_value(5.0, 10.0, 1.0)


if __name__ == "__main__":
    unittest.main()
