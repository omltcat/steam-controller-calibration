import subprocess
import unittest
from unittest import mock

from src import host_check


class SteamDetectionTests(unittest.TestCase):
    def test_windows_tasklist_hit_and_miss(self):
        hit = mock.Mock(stdout='"steam.exe","1234","Console","1","50 000 K"\n')
        miss = mock.Mock(stdout='INFO: No tasks are running which match the specified criteria.\n')
        with mock.patch.object(host_check.sys, 'platform', 'win32'):
            with mock.patch.object(host_check.subprocess, 'run', return_value=hit):
                self.assertTrue(host_check.steam_running())
            with mock.patch.object(host_check.subprocess, 'run', return_value=miss):
                self.assertFalse(host_check.steam_running())

    def test_detection_failure_is_never_a_new_error(self):
        with mock.patch.object(host_check.sys, 'platform', 'win32'):
            with mock.patch.object(host_check.subprocess, 'run',
                                   side_effect=subprocess.TimeoutExpired('tasklist', 5)):
                self.assertFalse(host_check.steam_running())

    def test_connect_warning_is_windows_only(self):
        with mock.patch.object(host_check, 'steam_running', return_value=True):
            with mock.patch.object(host_check.sys, 'platform', 'win32'):
                self.assertTrue(host_check.steam_conflict_likely())
            # The 0x1F conflict has only been seen on Windows so far.
            with mock.patch.object(host_check.sys, 'platform', 'linux'):
                self.assertFalse(host_check.steam_conflict_likely())

    def test_gui_messages_get_the_hint_only_when_steam_conflicts(self):
        from src import gui_worker, i18n
        i18n.configure('en')
        hint = i18n.tr('hint.steam_running')
        failed = RuntimeError('Reading response: Get Input/Feature Report DeviceIoControl: '
                              '(0x0000001F)')
        missing = ValueError('Expected one direct USB vendor collection; found 0')
        worker = gui_worker.ControllerWorker
        with mock.patch.object(gui_worker, 'steam_conflict_likely', return_value=True):
            self.assertIn(hint, worker.error_message(failed))
            self.assertIn(hint, worker.connection_wait_message(failed))
            self.assertNotIn(hint, worker.connection_wait_message(missing))
        with mock.patch.object(gui_worker, 'steam_conflict_likely', return_value=False):
            self.assertNotIn(hint, worker.error_message(failed))
            self.assertNotIn(hint, worker.connection_wait_message(failed))

    def test_feature_exchange_errors_are_recognized(self):
        # Exact wording seen on Windows 11 with Steam running (firmware 6AE90BC5).
        observed = ('Reading response: Get Input/Feature Report DeviceIoControl: '
                    '(0x0000001F) A device attached to the system is not functioning.')
        self.assertTrue(host_check.is_transfer_error(observed))
        self.assertTrue(host_check.is_transfer_error('Sending calibration phase 1: failed'))
        self.assertTrue(host_check.is_transfer_error('cal/joy_r returned an invalid calibration record'))
        self.assertFalse(host_check.is_transfer_error('Backup belongs to another controller'))
        self.assertFalse(host_check.is_transfer_error('Full travel was not observed on every axis'))


class QuitSteamTests(unittest.TestCase):
    def patched(self, platform, running):
        return (mock.patch.object(host_check.sys, 'platform', platform),
                mock.patch.object(host_check, 'steam_executable', return_value='C:/Steam/steam.exe'),
                mock.patch.object(host_check, 'steam_running', side_effect=running),
                mock.patch.object(host_check.subprocess, 'Popen'),
                mock.patch.object(host_check.time, 'sleep'))

    def test_never_starts_steam_when_it_is_not_running(self):
        # Steam quit by hand while the question was open: report it closed, start nothing.
        platform, exe, running, popen, sleep = self.patched('win32', lambda: False)
        with platform, exe, running, popen as started, sleep:
            self.assertTrue(host_check.quit_steam())
            started.assert_not_called()

    def test_does_nothing_outside_windows(self):
        platform, exe, running, popen, sleep = self.patched('linux', lambda: True)
        with platform, exe, running, popen as started, sleep:
            self.assertFalse(host_check.quit_steam())
            started.assert_not_called()

    def test_waits_for_steam_to_exit(self):
        platform, exe, running, popen, sleep = self.patched('win32', [True, True, False])
        with platform, exe, running, popen as started, sleep:
            self.assertTrue(host_check.quit_steam())
            self.assertEqual(started.call_args[0][0], ['C:/Steam/steam.exe', '-shutdown'])

    def test_reports_failure_when_steam_stays(self):
        platform, exe, running, popen, sleep = self.patched('win32', lambda: True)
        clock = mock.patch.object(host_check.time, 'monotonic', side_effect=[0.0, 0.0, 30.0, 61.0])
        with platform, exe, running, popen, sleep as waited, clock:
            self.assertFalse(host_check.quit_steam(timeout=60.0))
            self.assertEqual(waited.call_count, 2)


if __name__ == '__main__':
    unittest.main()
