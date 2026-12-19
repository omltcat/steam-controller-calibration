import unittest

from src.sample_analysis import stick_offsets, summarize


class RestingOffsetTests(unittest.TestCase):
    def test_offsets_from_a_real_drifting_controller(self):
        # Medians measured at rest on a drifting controller before calibration.
        values = dict(left_x=[-775], left_y=[-742], right_x=[-377], right_y=[1731])
        self.assertEqual(stick_offsets(summarize(values)), dict(left=3.27, right=5.41))

    def test_centered_sticks_have_no_offset(self):
        values = dict(left_x=[-5, 0, 5], left_y=[0], right_x=[0], right_y=[3, -3, 0])
        self.assertEqual(stick_offsets(summarize(values)), dict(left=0.0, right=0.0))


if __name__ == '__main__':
    unittest.main()
