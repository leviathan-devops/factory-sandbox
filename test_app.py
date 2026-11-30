import unittest
from app import greet


class TestApp(unittest.TestCase):
    def test_greet(self) -> None:
        self.assertEqual(greet("factory"), "hello factory")


if __name__ == "__main__":
    unittest.main()
