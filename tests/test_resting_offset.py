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


class TouchDuringRestSampleTests(unittest.TestCase):
    def test_touch_bits_are_counted_while_sampling(self):
        import ctypes as C
        import struct
        from src import gui_worker

        def report(left_touch):
            data = bytearray(54)
            data[0] = 0x42
            struct.pack_into('<I', data, 2, (1 << 24) if left_touch else 0)
            struct.pack_into('<hhhh', data, 10, 10, -20, 30, -40)
            return bytes(data)

        reports = [report(False), report(True), report(False)]

        def read(device, buffer, size, timeout):
            if not reports:
                return 0
            data = reports.pop(0)
            C.memmove(buffer, data, len(data))
            return len(data)

        worker = gui_worker.ControllerWorker.__new__(gui_worker.ControllerWorker)
        worker.hid = type('H', (), {'s': type('S', (), {'SDL_hid_read_timeout': staticmethod(read)})()})()
        worker.device = object()
        worker.publish_sticks = lambda sticks: None
        touched = {'left': 0, 'right': 0}
        values = worker.sample_sticks(0.05, touched)
        self.assertEqual(touched, {'left': 1, 'right': 0})
        self.assertEqual(values['left_x'], [10, 10, 10])
