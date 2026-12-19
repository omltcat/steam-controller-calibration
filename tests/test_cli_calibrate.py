import json
import os
import tempfile
import types
import unittest
from unittest import mock

from src import cli_actions
from src.protocol import AXES

INFO = dict(vid=0x28DE, pid=0x1302, release=0x100, serial='FXA123', name='Steam Controller',
            bus=1, usage_page=0xFF00, path='fake')
RECORD = '020035016a0b2d0634061e01350b14061b06'
# 6A628345 is hardware-tested, so calibrate accepts it with or without #8.
BEFORE = dict(attributes={4: 0x6A628345},
              records={path: dict(payload=RECORD) for path in ('cal/joy_l', 'cal/joy_r')})


class FakeHID:
    def __init__(self, range_value):
        self.phases = []
        self.range_value = range_value

    def calibration_phase(self, device, phase):
        self.phases.append(phase)

    def sample_sticks(self, device, seconds):
        # Center samples first, then whatever the range phase observes.
        value = 0 if len(self.phases) < 2 else self.range_value
        return {axis: [value, -value] for axis in AXES}


class CliCalibrationCancelTests(unittest.TestCase):
    def run_calibrate(self, hid, answers):
        with tempfile.TemporaryDirectory() as folder:
            args = types.SimpleNamespace(
                serial='FXA123', output=os.path.join(folder, 's.json'), backup=None, apply=True,
                center_seconds=0.5, range_seconds=5, center_limit=5000, center_noise_limit=3000,
                range_threshold=20000)
            replies = iter(answers)
            with mock.patch.object(cli_actions, 'read_calibration_state', lambda h, d: BEFORE), \
                    mock.patch.object(cli_actions.time, 'sleep', lambda s: None), \
                    mock.patch('builtins.input', lambda prompt: next(replies)):
                with self.assertRaises(RuntimeError):
                    cli_actions.calibrate(hid, None, INFO, args)
            with open(args.output, encoding='utf-8') as stream:
                return json.load(stream)

    def test_short_range_cancels_firmware_calibration(self):
        hid = FakeHID(range_value=1000)
        session = self.run_calibrate(hid, ['FXA123'])
        self.assertEqual(hid.phases, [1, 2, 0])
        self.assertTrue(session['cancel_phase_sent'])
        self.assertFalse(session['committed'])

    def test_declined_commit_cancels_firmware_calibration(self):
        hid = FakeHID(range_value=30000)
        session = self.run_calibrate(hid, ['FXA123', 'no'])
        self.assertEqual(hid.phases, [1, 2, 0])
        self.assertTrue(session['cancel_phase_sent'])

    def test_ctrl_c_cancels_firmware_calibration(self):
        hid = FakeHID(range_value=30000)

        def interrupted(prompt):
            if prompt.startswith('Type COMMIT'):
                raise KeyboardInterrupt
            return 'FXA123'

        with tempfile.TemporaryDirectory() as folder:
            args = types.SimpleNamespace(
                serial='FXA123', output=os.path.join(folder, 's.json'), backup=None, apply=True,
                center_seconds=0.5, range_seconds=5, center_limit=5000, center_noise_limit=3000,
                range_threshold=20000)
            with mock.patch.object(cli_actions, 'read_calibration_state', lambda h, d: BEFORE), \
                    mock.patch.object(cli_actions.time, 'sleep', lambda s: None), \
                    mock.patch('builtins.input', interrupted):
                with self.assertRaises(KeyboardInterrupt):
                    cli_actions.calibrate(hid, None, INFO, args)
            with open(args.output, encoding='utf-8') as stream:
                self.assertTrue(json.load(stream)['cancel_phase_sent'])
        self.assertEqual(hid.phases, [1, 2, 0])
