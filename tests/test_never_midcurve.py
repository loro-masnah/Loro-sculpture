import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from software import never_midcurve as demo


class SpeechTests(unittest.TestCase):
    def test_matches_attended_trace(self):
        pulses = demo.plan()
        self.assertEqual((len(pulses), min(pulses), max(pulses), pulses[-1]), (125, 1100, 1400, 1400))
        self.assertLessEqual(max(abs(a - b) for a, b in zip(pulses, pulses[1:])), 60)
        # Digest of the 125 verified duty commands from one physical pass.
        self.assertEqual(hashlib.sha256(json.dumps(pulses).encode()).hexdigest(),
                         '314023d2c307b15865530b183a008f4425d6848cc38567c2ed28412ae1e5ace5')

    def test_preview_and_repeat_limits(self):
        with patch.object(demo, 'play') as play, patch('builtins.print'), patch('sys.stderr'):
            demo.main([])
            for args in (['--live', '--repeat', '6'], ['--li']):
                with self.assertRaises(SystemExit):
                    demo.main(args)
            play.assert_not_called()
            demo.main(['--live', '--repeat', '5'])
            self.assertEqual(play.call_count, 5)
            play.side_effect = RuntimeError('abort')
            with self.assertRaises(RuntimeError):
                demo.main(['--live', '--repeat', '5'])
            self.assertEqual(play.call_count, 6)

    def test_clock_owner_duplicate_and_missed_ticks(self):
        player = Mock(pid=123, returncode=0)
        status = Mock()
        output = []

        def feed(frames):
            player.poll.side_effect = [None] * len(frames) + [0]
            status.read_text.side_effect = [f'RUNNING\nowner_pid: {pid}\nhw_ptr : {frame}'
                                            for pid, frame in frames]
            demo.track(player, status, [1400, 1340], output.append)

        feed([(1234, 0), (123, 32), (123, 64), (123, 992)])
        self.assertEqual(output, [1400, 1340])
        with self.assertRaisesRegex(RuntimeError, 'Missed'):
            feed([(123, 1920)])
        with self.assertRaisesRegex(RuntimeError, 'Incomplete'):
            feed([(1234, 0)])
        with patch.object(demo.time, 'monotonic', side_effect=[0, 1]):
            with self.assertRaisesRegex(RuntimeError, 'stalled'):
                feed([(123, 0)])

    def test_card_number_and_pwm_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for index, name in enumerate(['Headphones', demo.CARD]):
                card = root / f'card{index}'
                status = card / 'pcm0p/sub0/status'
                status.parent.mkdir(parents=True)
                (card / 'id').write_text(name)
                status.write_text('closed')
            self.assertEqual(demo.speaker_status(root), root / 'card1/pcm0p/sub0/status')
            for card in root.glob('card*'):
                stream = card / 'pcm0p/sub0/status'
                stream.write_text('RUNNING')
                with self.assertRaises(RuntimeError):
                    demo.speaker_status(root)
                stream.write_text('closed')

    def test_readback_error_releases_both(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(demo, 'speaker_status'), \
                patch.object(demo.beak, 'find_chip', return_value=Path(tmp)), \
                patch.object(demo.subprocess, 'Popen') as start, patch.object(demo, 'track') as track:
            channel = Path(tmp) / 'pwm0'
            channel.mkdir()
            (channel / 'enable').write_text('0')
            start.return_value.poll.return_value = None

            def bad_readback(player, status, pulses, send):
                (channel / 'period').write_text('1')
                send(1400)

            track.side_effect = bad_readback
            with self.assertRaisesRegex(RuntimeError, 'readback'):
                demo.play([1400])
            start.return_value.terminate.assert_called_once()
            self.assertEqual((channel / 'enable').read_text(), '0')
            self.assertEqual((Path(tmp) / 'unexport').read_text(), '0')
