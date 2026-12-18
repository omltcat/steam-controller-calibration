import unittest

from src.protocol import decode_pressure, decode_trigger, read_request, setting_request


class AnalogRecordTests(unittest.TestCase):
    # Bytes read from a stock controller, firmware 6AE90BC5.
    def test_trigger_records_from_a_real_controller(self):
        left = decode_trigger(bytes.fromhex('81006005170201'))
        self.assertEqual(left, dict(type=129, pressed=1376, idle=535, inverted=1, valid=True))
        right = decode_trigger(bytes.fromhex('81006305df0101'))
        self.assertEqual((right['pressed'], right['idle']), (1379, 479))

    def test_pressure_records_from_a_real_controller(self):
        left = decode_pressure(bytes.fromhex('80008c24a326f401'))
        self.assertEqual(left, dict(mode=128, min=9356, max=9891, pressure_scale=500, valid=True))
        self.assertTrue(decode_pressure(bytes.fromhex('8000cb12c814f401'))['valid'])

    def test_invalid_and_truncated_records(self):
        # idle and pressed only 50 apart
        self.assertFalse(decode_trigger(bytes.fromhex('81006400320001'))['valid'])
        # scale 0
        self.assertFalse(decode_pressure(bytes.fromhex('80008c24a3260000'))['valid'])
        with self.assertRaises(ValueError):
            decode_trigger(bytes(6))
        with self.assertRaises(ValueError):
            decode_pressure(bytes(7))

    def test_stage_and_commit_requests_for_analog_records(self):
        trigger = bytes.fromhex('81006005170201')
        staged = setting_request('stage', 'cal/trg_l', trigger)
        self.assertEqual(staged[:13], b'\x01\xee\x11cal/trg_l\0')
        self.assertEqual(staged[13:20], trigger)
        self.assertEqual(len(staged), 64)
        self.assertEqual(setting_request('commit', 'cal/prs_r')[:13], b'\x01\xef\x0acal/prs_r\0')
        self.assertEqual(setting_request('stage', 'cal/prs_l', bytes.fromhex('80008c24a326f401'))[:3],
                         b'\x01\xee\x12')
        for args in (('stage', 'cal/trg_l', bytes.fromhex('81006400320001')),   # 50 apart
                     ('stage', 'cal/prs_l', bytes.fromhex('80008c24a3260000')),  # scale 0
                     ('stage', 'cal/trg_r', bytes.fromhex('80008c24a326f401')),  # pressure bytes
                     ('stage', 'cal/trg_x', trigger)):
            with self.assertRaises(ValueError):
                setting_request(*args)

    def test_read_request_allows_analog_paths_only(self):
        request = read_request('cal/trg_l')
        self.assertEqual(request[:3], bytes([1, 0xED, 10]))
        self.assertEqual(len(request), 64)
        with self.assertRaises(ValueError):
            read_request('cal/unknown')


if __name__ == '__main__':
    unittest.main()
