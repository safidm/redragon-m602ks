"""Exercise CLI commands against a receiver simulated at the ioctl boundary."""

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import cli
from hid_functions import buttons, constants, device, lighting


class Receiver:
    def __init__(self):
        self.blocks = {}
        for command in (device.LIGHTING_COMMAND, device.BUTTON_COMMAND):
            block = bytearray(i % 256 for i in range(constants.REPORT_SIZE))
            block[:4] = bytes((8, command, 0, 0))
            self.blocks[command] = block
        self.blocks[device.BUTTON_COMMAND][96] = 0
        self.command = None
        self.read_length = constants.REPORT_SIZE
        self.accept_write = True
        self.writes = []

    def ioctl(self, handle, request, buf):
        if request == constants.HIDIOCSFEATURE_8:
            self.command = buf[1]
            return len(buf)
        if request == constants.HIDIOCGFEATURE_520:
            buf[:self.read_length] = self.blocks[self.command][:self.read_length]
            return self.read_length
        if request == constants.HIDIOCSFEATURE_520:
            self.writes.append(bytes(buf))
            if self.accept_write:
                self.blocks[self.command][:] = buf
            return len(buf)
        raise AssertionError(f"Unexpected ioctl {request:x}")


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.receiver = Receiver()
        self.handles = []

        def open_device(vendor_id, product_id):
            self.assertEqual((vendor_id, product_id), (0x258a, 0x002f))
            handle = tempfile.TemporaryFile()
            self.handles.append(handle)
            return handle

        for change in (
            patch.object(device, '_build_device', side_effect=open_device),
            patch.object(device.fcntl, 'ioctl', side_effect=self.receiver.ioctl),
            patch.object(device.time, 'sleep'),
        ):
            change.start()
            self.addCleanup(change.stop)

    def run_cli(self, *args):
        with patch.object(sys, 'argv', ['cli.py', *args]), redirect_stdout(io.StringIO()) as output:
            code = cli.main()
        self.assertTrue(all(handle.closed for handle in self.handles))
        return code, output.getvalue()

    def test_only_requested_lighting_bytes_change(self):
        expected = self.receiver.blocks[device.LIGHTING_COMMAND].copy()
        expected[lighting.WRITE_FLAG_OFFSET] = lighting.WRITE_FLAG
        expected[lighting.MODE_OFFSET] = 2
        start = lighting.STEADY_COLOUR_OFFSET
        expected[start:start + 3] = bytes((0, 0, 255))
        self.assertEqual(self.run_cli('lighting', 'steady', 'colour', '0', '0', '255')[0], 0)
        self.assertEqual(self.receiver.writes, [expected])

    def test_short_read_rejects_writes(self):
        self.receiver.read_length = 154
        for args in (('lighting', 'off', 'set'), ('buttons', 'set', 'back', 'forward')):
            code, message = self.run_cli(*args)
            self.assertEqual(code, 1)
            self.assertIn('154/520', message)
        self.assertEqual(self.receiver.writes, [])

    def test_wrong_report_rejects_write(self):
        self.receiver.blocks[device.LIGHTING_COMMAND][1] = device.BUTTON_COMMAND
        self.assertEqual(self.run_cli('lighting', 'off', 'set')[0], 1)
        self.assertEqual(self.receiver.writes, [])

    def test_collision_rejects_whole_command(self):
        # Construct a collision so this test remains valid after the layout is corrected.
        with patch.object(lighting, 'OFFSET_FLICKER_COLOURS', lighting.OFFSET_TRAIL_SPEED):
            with patch.object(lighting, 'AMBIGUOUS_OFFSETS', lighting._ambiguous_offsets()):
                code, message = self.run_cli('lighting', 'flicker', 'colour', '1', 'red')
        self.assertNotEqual(code, 0)
        self.assertIn('multiple settings', message)
        self.assertEqual(self.receiver.writes, [])

    def test_remap_preserves_other_buttons_and_is_read_back(self):
        expected = self.receiver.blocks[device.BUTTON_COMMAND].copy()
        expected[3] = 0x50
        expected[96] = 0xa5
        expected[32:36] = bytes((34, 8, 0, 0))
        args = ('buttons', 'set', 'dpi_minus', 'play_pause')
        self.assertEqual(self.run_cli(*args)[0], 0)
        self.assertEqual(self.receiver.writes, [expected])
        code, display = self.run_cli('buttons')
        self.assertEqual(code, 0)
        self.assertRegex(display, r'dpi_minus\s+→ play_pause')
        self.assertIn('unknown (08 09 0a 0b)', display)

    def test_receiver_ignores_remap(self):
        self.receiver.accept_write = False
        code, message = self.run_cli('buttons', 'set', 'dpi_minus', 'play_pause')
        self.assertEqual(code, 1)
        self.assertNotIn('✓', message)
        self.receiver.accept_write = True
        original = self.receiver.blocks[device.BUTTON_COMMAND][32:36]
        self.assertEqual(self.run_cli('buttons', 'set', 'forward', 'back')[0], 0)
        self.assertEqual(self.receiver.writes[-1][32:36], original)

    def test_failed_button_transfer(self):
        with patch.object(buttons, '_write_report', side_effect=OSError('device disconnected')):
            code, message = self.run_cli('buttons', 'set', 'dpi_minus', 'play_pause')
        self.assertEqual(code, 1)
        self.assertNotIn('✓', message)
        self.assertEqual(self.receiver.writes, [])

    def test_help_and_mode_listing_without_battery_dependency(self):
        with patch.dict(sys.modules, {'hid': None}):
            for args in (('lighting',), ('lighting', 'steady')):
                self.assertEqual(self.run_cli(*args)[0], 0)
            self.assertEqual(self.run_cli('lighting', 'breathing', 'set')[0], 0)
            code, message = self.run_cli('battery')
        self.assertEqual(code, 1)
        self.assertIn('native HIDAPI', message)

    def test_battery_skips_inapplicable_reports_and_closes_interfaces(self):
        interfaces = [MagicMock() for _ in range(3)]
        replies = (bytes((5, 0x90)), bytes((5, 0x90, 0x11, 255)), bytes((5, 0x90, 0x11, 70)))
        for handle, reply in zip(interfaces, replies):
            handle.__enter__.return_value.get_feature_report.return_value = reply
        hid = SimpleNamespace(
            enumerate=lambda *_: [{'path': str(i)} for i in range(3)],
            Device=MagicMock(side_effect=interfaces),
            HIDException=RuntimeError,
        )
        with patch.dict(sys.modules, {'hid': hid}):
            code, message = self.run_cli('battery')
        self.assertEqual(code, 0)
        self.assertIn('70%', message)
        for handle in interfaces:
            handle.__exit__.assert_called_once()

    def test_incomplete_configuration_write_returns_failure(self):
        def short_write(handle, request, buf):
            if request == constants.HIDIOCSFEATURE_520:
                return len(buf) - 1
            return self.receiver.ioctl(handle, request, buf)

        with patch.object(device.fcntl, 'ioctl', side_effect=short_write):
            code, message = self.run_cli('lighting', 'off', 'set')
        self.assertEqual(code, 1)
        self.assertIn('519/520', message)

    def test_every_lighting_help_example_runs(self):
        for mode in range(10):
            code, help_text = self.run_cli('lighting', str(mode))
            self.assertEqual(code, 0)
            examples = help_text.split("Examples:", 1)[1].splitlines()
            for line in examples:
                if line.strip().startswith('python3 cli.py'):
                    args = line.split()[2:]
                    with self.subTest(args=args):
                        self.assertEqual(self.run_cli(*args)[0], 0)

    def test_invalid_speed_before_open(self):
        self.assertEqual(self.run_cli('lighting', 'wave', 'speed', 'typo')[0], 2)
        self.assertEqual(self.handles, [])


if __name__ == '__main__':
    unittest.main()
