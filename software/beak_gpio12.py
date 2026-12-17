"""Standalone Pi 4 beak probe and WAV player. No hardware unless --live."""
import argparse
import re
import signal
import subprocess
import sys
import time
from contextlib import contextmanager, nullcontext
from importlib import import_module
from pathlib import Path


# Installed MG90S linkage: shorter pulses open the beak.
CLOSED_US = 1400
OPEN_US = 1100


def find_chip():
    chips = [p for p in Path('/sys/class/pwm').glob('pwmchip*')
             if (p / 'device').resolve().name == 'fe20c000.pwm']
    if len(chips) != 1:
        raise RuntimeError('Pi 4 PWM controller not found; see software/README.md')
    mode = subprocess.check_output(['pinctrl', 'get', '12'], text=True)
    if not re.search(r'^\s*12:\s+a0\b.*PWM0', mode):
        raise RuntimeError(f'Expected GPIO12 ALT0 PWM0, got {mode.strip()}')
    return chips[0]


@contextmanager
def pwm():
    """Claim PWM0 exclusively. Never take over a previously exported channel."""
    chip = find_chip()
    channel = chip / 'pwm0'
    enable = channel / 'enable'
    duty = channel / 'duty_cycle'
    (chip / 'export').write_text('0')
    started = False
    try:
        # Allow time for udev to set the PWM group permissions.
        for attempt in range(51):
            try:
                if enable.read_text().strip() != '0':
                    raise RuntimeError('PWM0 is active; refusing to change it')
                # A newly exported channel can have a zero (invalid) period.
                (channel / 'period').write_text('20000000')  # 50 Hz, ns
                break
            except (PermissionError, FileNotFoundError):
                if attempt == 50:
                    raise
                time.sleep(0.02)
        duty.write_text('0')
        (channel / 'polarity').write_text('normal')

        def send(us):
            nonlocal started
            if not OPEN_US <= us <= CLOSED_US:
                raise ValueError('Pulse outside calibrated beak travel')
            duty.write_text(str(round(us * 1000)))
            if not started:
                started = True
                enable.write_text('1')

        yield send
    finally:
        try:
            if started:
                enable.write_text('0')
        finally:
            (chip / 'unexport').write_text('0')


def check_bench(gpio, handle):
    """Read-only check before claiming a line on a Pi 4 without PWM overlays."""
    chip = gpio.gpio_get_chip_info(handle)
    line = gpio.gpio_get_line_info(handle, 12)
    if chip[3] != 'pinctrl-bcm2711' or line[3] != 'GPIO12' or line[4]:
        raise RuntimeError('Expected an unclaimed GPIO12 on Pi 4')
    # A single low sample can miss another signal or an unstable connection.
    for _ in range(40):
        mode = subprocess.check_output(['pinctrl', 'get', '12'], text=True)
        if not re.search(r'^\s*12:\s+ip\b.*\blo\b.*GPIO12 = input', mode):
            raise RuntimeError(f'GPIO12 not consistently idle low: {mode.strip()}')
        time.sleep(0.025)


@contextmanager
def bench():
    """Short, unloaded check only; software timing is unsuitable for playback."""
    try:
        lgpio = import_module('lgpio')
    except ImportError as error:
        raise RuntimeError('Pi bench test requires python3-lgpio') from error
    handle = lgpio.gpiochip_open(0)
    try:
        check_bench(lgpio, handle)
        lgpio.gpio_claim_output(handle, 12, 0)

        def send(us):
            if not max(OPEN_US, CLOSED_US - 50) <= us <= CLOSED_US:
                raise ValueError('Pulse outside unloaded probe limits')
            lgpio.tx_servo(handle, 12, us, 50, 0, 16)

        try:
            yield send
        finally:
            # Some lgpio versions reject zero-width servo commands. Free the
            # finite pulse train and explicitly restore the idle input mode.
            lgpio.gpio_free(handle, 12)
            lgpio.gpio_claim_input(handle, 12, lgpio.SET_PULL_DOWN)
    finally:
        lgpio.gpiochip_close(handle)


def probe(send, step):
    for us in (CLOSED_US, CLOSED_US + step, CLOSED_US):
        send(us)
        time.sleep(0.35)


def speak(send, wav, closed, opened, live):
    # Load the repository's existing envelope and mood logic without extracting it.
    archive = Path(__file__).resolve().parents[1] / 'parrot-head.zip'
    if not archive.is_file():
        raise FileNotFoundError(archive)
    sys.path.insert(0, str(archive / 'parrot-head'))
    try:
        Head = import_module('motion').Head
        Parrot = import_module('parrot').Parrot
    finally:
        sys.path.pop(0)

    # Only replace the beak's output. Never construct ServoKit or drive the neck.
    head = Head(sim=True)
    try:
        cfg = head.beak.cfg
        span = cfg['direction'] * cfg['limits'][1]

        class BeakOutput:
            def set_angle(self, raw):
                if raw is not None:
                    fraction = (raw - cfg['center']) / span
                    if not 0 <= fraction <= 1:
                        raise ValueError('Invalid beak position')
                    send(round(closed + (opened - closed) * fraction))

            angle = property(fset=set_angle)

        head.beak.servo = BeakOutput()
        Parrot(head, sim=not live).say(str(wav.resolve()))
    finally:
        head.shutdown()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='enable physical PWM and WAV playback')
    parser.add_argument('--bench', action='store_true', help='use lgpio for an unloaded probe only')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--step', type=int, default=0, help='unlinked probe offset in µs (-50 to 0)')
    action.add_argument('--wav', type=Path, help='animate one short PCM WAV')
    parser.add_argument('--endpoints', nargs=2, type=int, metavar=('CLOSED_US', 'OPEN_US'))
    args = parser.parse_args(argv)
    if not -50 <= args.step <= 0:
        parser.error('Probe offset must be within -50 to 0 µs')
    if args.wav:
        if args.bench:
            parser.error('--bench is for short unloaded probes only')
        if args.endpoints is not None and args.endpoints != [CLOSED_US, OPEN_US]:
            parser.error(f'Locked calibration: --endpoints {CLOSED_US} {OPEN_US}')
        if not args.wav.is_file():
            parser.error('Missing WAV file')
    elif args.endpoints:
        parser.error('--endpoints requires --wav')

    def preview(us):
        print(f'Preview BCM12: {us} µs')

    output = bench if args.bench else pwm
    with output() if args.live else nullcontext(preview) as send:
        if args.wav:
            speak(send, args.wav, CLOSED_US, OPEN_US, live=args.live)
        else:
            probe(send, args.step)


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
