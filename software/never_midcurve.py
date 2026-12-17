"""Attended BrainCraft speech demo. Preview only unless --live is supplied."""
import argparse
import hashlib
import re
import signal
import subprocess
import sys
import time
from importlib import import_module
from pathlib import Path

from . import beak_gpio12 as beak

WAV = Path(__file__).with_name('never-midcurve-80.wav')
SHA256 = 'a27064c20ba61e84f16633790e0e7dc248a611a4557f1336ab47a34f087e1715'
CARD = 'wm8960soundcard'
FRAMES_PER_TICK = 48000 // 50


def plan():
    """Derive pulse widths from the actual 80%-tempo clip, including silent margins."""
    if WAV.stat().st_size != 480626 or hashlib.sha256(WAV.read_bytes()).hexdigest() != SHA256:
        raise ValueError('Restore the original 80% demo WAV')
    archive = WAV.parents[1] / 'parrot-head.zip' / 'parrot-head'
    sys.path.insert(0, str(archive))
    try:
        parrot = import_module('parrot')
    finally:
        sys.path.pop(0)
    envelope, _ = parrot.loudness_envelope(str(WAV), 50)
    floor = parrot.config.ENVELOPE_FLOOR
    closed, opened = beak.CLOSED_US, beak.OPEN_US
    pos = closed
    ticks = []
    for volume in envelope:
        level = max(0., (float(volume) - floor) / (1 - floor))
        target = round(closed - (closed - opened) * level ** 1.25)
        pos += max(-60, min(60, target - pos))
        ticks.append(pos)
    if (len(ticks) != 125 or min(ticks) != 1100 or max(ticks) != 1400
            or ticks[:8] != [1400] * 8 or ticks[-8:] != [1400] * 8):
        raise ValueError('Unexpected speech range or timing')
    # Lead the audio by one 20 ms tick to allow for mechanical response.
    return ticks[1:] + ticks[-1:]


def speaker_status(root=Path('/proc/asound')):
    status = None
    for card in root.glob('card[0-9]*/id'):
        name = card.read_text().strip()
        if name == 'Headphones':
            for stream in card.parent.glob('pcm*p/sub*/status'):
                if stream.read_text().strip() != 'closed':
                    raise RuntimeError('Pi analogue audio conflicts with PWM')
        if name == CARD:
            status = card.parent / 'pcm0p/sub0/status'
    if status is None or status.read_text().strip() != 'closed':
        raise RuntimeError('WM8960 speaker unavailable or busy')
    return status


def track(player, status, pulses, send):
    """Follow this aplay process's hardware pointer, not elapsed wall time."""
    next_tick = 0
    deadline = time.monotonic() + 0.4
    while player.poll() is None:
        if time.monotonic() > deadline:
            raise RuntimeError('Playback stalled')
        state = status.read_text()
        pointer = re.search(r'hw_ptr\s*:\s*(\d+)', state)
        if (pointer and re.search(rf'owner_pid\s*:\s*{player.pid}\b', state)
                and ('RUNNING' in state or 'DRAINING' in state)):
            tick = int(pointer[1]) // FRAMES_PER_TICK
            if next_tick < len(pulses) and tick > next_tick:
                raise RuntimeError('Missed a playback tick; stopping rather than catching up')
            if tick == next_tick and tick < len(pulses):
                send(pulses[tick])
                next_tick += 1
                deadline = time.monotonic() + 0.15
        time.sleep(0.002)
    if player.returncode or next_tick != len(pulses):
        raise RuntimeError(f'Incomplete playback: exit {player.returncode}, {next_tick} ticks')


def play(pulses):
    status = speaker_status()
    channel = beak.find_chip() / 'pwm0'
    command = ['aplay', '-q', '-D', f'hw:CARD={CARD},DEV=0', '-B', '80000',
               '-F', '10000', '--fatal-errors', str(WAV)]
    with beak.pwm() as send:
        def checked_send(us):
            send(us)
            actual = [int((channel / key).read_text()) for key in ('enable', 'period', 'duty_cycle')]
            if actual != [1, 20000000, us * 1000]:
                raise RuntimeError('PWM readback mismatch')

        player = subprocess.Popen(command)
        try:
            track(player, status, pulses, checked_send)
        finally:
            if player.poll() is None:
                player.terminate()
                try:
                    player.wait(timeout=0.3)
                except subprocess.TimeoutExpired:
                    player.kill()
                    player.wait(timeout=0.3)
    if channel.exists():
        raise RuntimeError('PWM0 not released')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--live', action='store_true', help='play audio and move the beak')
    parser.add_argument('--repeat', type=int, choices=range(1, 6), default=1)
    args = parser.parse_args(argv)
    pulses = plan()
    if not args.live:
        print('Preview only. Pulse widths in µs per pass:', *pulses)
        return
    for index in range(args.repeat):
        play(pulses)
        print(f'Pass {index + 1}/{args.repeat}: {len(pulses)} updates, PWM released', flush=True)


if __name__ == '__main__':
    for sig in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(sig, signal.default_int_handler)
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
