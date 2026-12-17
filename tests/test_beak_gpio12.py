import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from software import beak_gpio12 as beak


class BeakTests(unittest.TestCase):
    def test_refuse_wrong_pin_mux(self):
        with tempfile.TemporaryDirectory() as tmp:
            chip = Path(tmp) / 'pwmchip0'
            chip.mkdir()
            (chip / 'device').symlink_to(Path(tmp) / 'fe20c000.pwm')
            with patch.object(Path, 'glob', return_value=[chip]), patch('subprocess.check_output') as mode:
                mode.return_value = '12: ip pd | lo // GPIO12 = input'
                with self.assertRaises(RuntimeError):
                    beak.find_chip()
                mode.return_value = '12: a0 pd | lo // GPIO12 = PWM0_0'
                self.assertEqual(beak.find_chip(), chip)

    def test_probe_neutral_nudge_return(self):
        pulses = []
        with patch.object(beak.time, 'sleep'):
            beak.probe(pulses.append, -25)
        self.assertEqual(pulses, [1500, 1475, 1500])

    def test_reject_before_access(self):
        with patch.object(beak, 'pwm') as hardware:
            for args in (['--step', '500'], ['--wav', 'a.wav'],
                         ['--wav', 'a.wav', '--endpoints', '1500', '2400']):
                with self.assertRaises(SystemExit), patch('sys.stderr'):
                    beak.main(['--live'] + args)
            hardware.assert_not_called()

    def test_wav_uses_repo_envelope_both_directions(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / 'normal__test.wav'
            with wave.open(str(wav), 'wb') as w:
                w.setparams((1, 2, 8000, 0, 'NONE', ''))
                w.writeframes(b'\x00\x00' * 320 + b'\x00\x40' * 1600)
            for end in (1400, 1600):
                pulses = []
                with patch('subprocess.Popen', side_effect=AssertionError):
                    beak.speak(pulses.append, wav, 1500, end, live=False)
                self.assertEqual(pulses[-1], 1500)
                fractions = [(p - 1500) / (end - 1500) for p in pulses]
                self.assertGreater(max(fractions), 0.1)
                self.assertLessEqual(max(fractions), 0.35)
                self.assertGreaterEqual(min(fractions), 0)

    def test_pwm_cleanup_on_interrupt(self):
        with tempfile.TemporaryDirectory() as tmp:
            chip = Path(tmp)
            channel = chip / 'pwm0'
            channel.mkdir()
            (channel / 'enable').write_text('0')
            with patch.object(beak, 'find_chip', return_value=chip):
                with self.assertRaises(KeyboardInterrupt), beak.pwm() as send:
                    send(1500)
                    self.assertEqual((channel / 'period').read_text(), '20000000')
                    self.assertEqual((channel / 'duty_cycle').read_text(), '1500000')
                    self.assertEqual((channel / 'enable').read_text(), '1')
                    raise KeyboardInterrupt
            self.assertEqual((channel / 'enable').read_text(), '0')
            self.assertEqual((chip / 'unexport').read_text(), '0')

    def test_busy_channel_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            chip = Path(tmp)
            (chip / 'export').mkdir()  # export write fails, like a busy channel
            with patch.object(beak, 'find_chip', return_value=chip):
                with self.assertRaises(OSError), beak.pwm():
                    self.fail('unexpected claim')
            self.assertFalse((chip / 'unexport').exists())
