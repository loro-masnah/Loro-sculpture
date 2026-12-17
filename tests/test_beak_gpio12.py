import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import Mock, call, patch

from software import beak_gpio12 as beak


class BeakTests(unittest.TestCase):
    def test_bench_finite_pulses_and_release(self):
        gpio = Mock()
        gpio.gpiochip_open.return_value = 7
        gpio.gpio_get_chip_info.return_value = [0, 58, 'gpiochip0', 'pinctrl-bcm2711']
        gpio.gpio_get_line_info.return_value = [0, 12, 65536, 'GPIO12', '']
        with patch.dict('sys.modules', lgpio=gpio), patch('subprocess.check_output') as mode, \
                patch.object(beak.time, 'sleep'):
            mode.return_value = '12: ip pd | lo // GPIO12 = input'
            beak.main(['--live', '--bench', '--step', '-25'])
            gpio.gpio_claim_output.assert_called_once_with(7, 12, 0)
            self.assertEqual(gpio.tx_servo.call_args_list,
                             [call(7, 12, us, 50, 0, 16) for us in (1400, 1375, 1400)])
            gpio.gpio_free.assert_called_once_with(7, 12)
            gpio.gpio_claim_input.assert_called_once_with(7, 12, gpio.SET_PULL_DOWN)
            gpio.gpiochip_close.assert_called_once_with(7)

    def test_bench_interrupt_restores_input_without_extra_pulses(self):
        gpio = Mock()
        gpio.gpiochip_open.return_value = 7
        with patch.dict('sys.modules', lgpio=gpio), patch.object(beak, 'check_bench'):
            with self.assertRaises(KeyboardInterrupt), beak.bench() as send:
                send(1400)
                raise KeyboardInterrupt
        gpio.tx_servo.assert_called_once_with(7, 12, 1400, 50, 0, 16)
        gpio.assert_has_calls([call.gpio_free(7, 12),
                               call.gpio_claim_input(7, 12, gpio.SET_PULL_DOWN),
                               call.gpiochip_close(7)])

    def test_bench_rejects_busy_line_and_audio(self):
        gpio = Mock()
        gpio.gpio_get_chip_info.return_value = [0, 58, 'gpiochip0', 'pinctrl-bcm2711']
        gpio.gpio_get_line_info.return_value = [0, 12, 65537, 'GPIO12', 'other']
        with patch.dict('sys.modules', lgpio=gpio), patch('subprocess.check_output') as mode:
            mode.return_value = '12: ip pd | lo // GPIO12 = input'
            with self.assertRaises(RuntimeError):
                beak.main(['--live', '--bench'])
            gpio.gpiochip_close.assert_called_once()
            gpio.gpio_get_line_info.return_value = [0, 12, 65536, 'GPIO12', '']
            mode.side_effect = ['12: ip pd | lo // GPIO12 = input',
                                '12: ip pd | hi // GPIO12 = input']
            with self.assertRaisesRegex(RuntimeError, 'not consistently idle'):
                beak.main(['--live', '--bench'])
            with self.assertRaises(SystemExit), patch('sys.stderr'):
                beak.main(['--live', '--bench', '--wav', __file__, '--endpoints', '1400', '1550'])
            gpio.gpio_claim_output.assert_not_called()
            gpio.tx_servo.assert_not_called()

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

    def test_probe_closed_nudge_return(self):
        pulses = []
        with patch.object(beak.time, 'sleep'):
            beak.probe(pulses.append, -25)
        self.assertEqual(pulses, [1400, 1375, 1400])

    def test_reject_before_access(self):
        with patch.object(beak, 'pwm') as hardware:
            for args in (['--step', '1'], ['--wav', 'a.wav'],
                         ['--wav', __file__, '--endpoints', '1200', '1400'],
                         ['--wav', __file__, '--endpoints', '1500', '1200'],
                         ['--wav', __file__, '--endpoints', '1400', '1200'],
                         ['--wav', __file__, '--endpoints', '1400', '1550'],
                         ['--wav', 'a.wav', '--endpoints', '1400', '2400']):
                with self.assertRaises(SystemExit), patch('sys.stderr'):
                    beak.main(['--live'] + args)
            hardware.assert_not_called()

    def test_locked_defaults(self):
        with patch.object(beak, 'speak') as speak:
            beak.main(['--wav', __file__])
            self.assertEqual(speak.call_args.args[2:], (1400, 1100))

    def test_wav_uses_repo_envelope(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / 'normal__test.wav'
            with wave.open(str(wav), 'wb') as w:
                w.setparams((1, 2, 8000, 0, 'NONE', ''))
                w.writeframes(b'\x00\x00' * 320 + b'\x00\x40' * 1600)
            for end in (1100, 1300):
                pulses = []
                with patch('subprocess.Popen', side_effect=AssertionError):
                    beak.speak(pulses.append, wav, 1400, end, live=False)
                self.assertEqual(pulses[-1], 1400)
                fractions = [(p - 1400) / (end - 1400) for p in pulses]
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
                    send(1400)
                    self.assertEqual((channel / 'period').read_text(), '20000000')
                    self.assertEqual((channel / 'duty_cycle').read_text(), '1400000')
                    self.assertEqual((channel / 'enable').read_text(), '1')
                    send(1100)
                    for invalid in (1099, 1401, 1500):
                        with self.assertRaises(ValueError):
                            send(invalid)
                    self.assertEqual((channel / 'duty_cycle').read_text(), '1100000')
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
