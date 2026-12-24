from unittest.mock import patch
import unittest
from src.text_pilot import mask, clean


class NaturalTest(unittest.TestCase):
    @patch("src.text_pilot.local_rules", return_value=["(?!)", "(?!)"])
    def test_mask(self, mock):
        self.assertEqual(mask("My name is Alex. I am 27 years old."), "My name is [name]. I am [age] years old.")
        self.assertEqual(mask("a@b.com 1234567890"), "[contact] [contact]")
        h = [("seeker", "I lost my job and I worry about rent.")]
        self.assertEqual(clean(h), h)
