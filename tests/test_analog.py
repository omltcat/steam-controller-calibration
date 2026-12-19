import json
import os
import tempfile
import types
import unittest
from unittest import mock

from src import cli_actions
from src.calibration_store import (make_analog_backup, read_analog_state,
                                   validate_analog_backup)
from src.protocol import (decode_pressure, decode_trigger, read_request,
                          setting_request)

# Bytes read from a stock controller, firmware 6AE90BC5.
REAL = {'cal/trg_l': '81006005170201', 'cal/trg_r': '81006305df0101',
        'cal/prs_l': '80008c24a326f401', 'cal/prs_r': '8000cb12c814f401'}
BUILD = 0x6AE90BC5
INFO = dict(vid=0x28DE, pid=0x1302, release=0x100, serial='FXA123', name='Steam Controller',
            bus=1, usage_page=0xFF00, path='fake')


class FakeController:
    """Holds active records; stage changes them, commit marks them persisted."""
    def __init__(self, ignore_stage=False):
        self.active = {path: bytes.fromhex(value) for path, value in REAL.items()}
        self.ignore_stage = ignore_stage
        self.sent = []

    def read_query(self, device, kind):
        if kind == 'attributes':
            return b'', bytes([4]) + BUILD.to_bytes(4, 'little')
        return b'', self.active[kind]

    def setting(self, device, operation, path, data=None):
        self.sent.append((operation, path))
        setting_request(operation, path, data)
        if operation == 'stage' and not self.ignore_stage:
            self.active[path] = bytes(data)


def fresh_read(hid, info, reader=None):
    return reader(hid, None)


class AnalogBackupTests(unittest.TestCase):
    def backup(self, records=None):
        hid = FakeController()
        if records:
            hid.active.update({path: bytes.fromhex(value) for path, value in records.items()})
        return make_analog_backup(INFO, read_analog_state(hid, None))

    def test_backup_round_trip_and_tamper_detection(self):
        value = self.backup()
        self.assertIs(validate_analog_backup(value), value)
        edited = json.loads(json.dumps(value))
        edited['records']['cal/trg_l']['payload'] = '81006005180201'   # idle 536
        with self.assertRaises(ValueError):
            validate_analog_backup(edited)
        other = json.loads(json.dumps(value))
        other['device']['serial'] = 'OTHER'
        with self.assertRaises(ValueError):
            validate_analog_backup(other)

    def test_restore_stages_verifies_then_commits(self):
        target = self.backup({'cal/trg_l': '81006005180201'})
        hid = FakeController()
        with tempfile.TemporaryDirectory() as folder:
            backup_path = os.path.join(folder, 'b.json')
            with open(backup_path, 'w', encoding='utf-8') as stream:
                json.dump(target, stream)
            args = types.SimpleNamespace(backup=backup_path, apply=True,
                                         output=os.path.join(folder, 's.json'))
            answers = iter(['RESTORE TRIGGERS FXA123', 'COMMIT TRIGGERS'])
            with mock.patch.object(cli_actions, 'read_calibration_state_fresh', fresh_read), \
                    mock.patch('builtins.input', lambda prompt: next(answers)):
                cli_actions.analog_restore(hid, None, INFO, args)
            with open(args.output, encoding='utf-8') as stream:
                session = json.load(stream)
        self.assertTrue(session['committed'] and session['verified'])
        self.assertEqual([op for op, path in hid.sent], ['stage'] * 4 + ['commit'] * 4)
        self.assertEqual(hid.active['cal/trg_l'].hex(), '81006005180201')

    def test_restore_never_commits_when_staging_does_not_verify(self):
        target = self.backup({'cal/trg_l': '81006005180201'})
        hid = FakeController(ignore_stage=True)
        with tempfile.TemporaryDirectory() as folder:
            backup_path = os.path.join(folder, 'b.json')
            with open(backup_path, 'w', encoding='utf-8') as stream:
                json.dump(target, stream)
            args = types.SimpleNamespace(backup=backup_path, apply=True,
                                         output=os.path.join(folder, 's.json'))
            with mock.patch.object(cli_actions, 'read_calibration_state_fresh', fresh_read), \
                    mock.patch('builtins.input', lambda prompt: 'RESTORE TRIGGERS FXA123'):
                with self.assertRaises(RuntimeError):
                    cli_actions.analog_restore(hid, None, INFO, args)
        self.assertNotIn('commit', [op for op, path in hid.sent])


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
