import unittest

from src.sample_analysis import FULL_SCALE, drift_report


class DriftReportTests(unittest.TestCase):
    def test_offset_is_distance_of_median_rest_point(self):
        values = dict(left_x=[3000, 3000, 3000], left_y=[4000, 4000, 4000],
                      right_x=[-100, 0, 100], right_y=[0, 0, 0])
        report = drift_report(values)
        # 3-4-5 triangle: the resting point is 5000 units from the center.
        self.assertEqual(report['left']['offset_percent'], round(5000 * 100 / FULL_SCALE, 2))
        self.assertEqual(report['left']['noise_percent'], 0.0)
        self.assertEqual(report['right']['offset_percent'], 0.0)
        # Noise is half of the largest peak-to-peak spread: 200 / 2 units.
        self.assertEqual(report['right']['noise_percent'], round(100 * 100 / FULL_SCALE, 2))
        self.assertEqual(report['right']['samples'], 3)

    def test_empty_capture_is_an_error(self):
        empty = dict(left_x=[], left_y=[], right_x=[], right_y=[])
        with self.assertRaises(RuntimeError):
            drift_report(empty)


if __name__ == '__main__':
    unittest.main()
