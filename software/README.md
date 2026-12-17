# Software

## Pi 4 / BrainCraft: direct beak only

`beak_gpio12.py` is an opt-in bench tool, not the deployed camera/voice app.
It leaves `parrot-head.zip` and its PCA9685 demo intact. Run from the repo root.

With power off, connect only the MG90S signal to the strip marked **12**
(BCM12, Pi physical 32, between 6 and 13). Use a separate, servo-rated
regulated supply and connect its negative to both servo ground and Pi GND.
Never put the three-way plug across the strip or join the positive rails.
Disconnect the linkage before the first pulse. Keep a power cutoff within reach.

**Ground with the HAT installed:** look at the display side with the long
GPIO strip at the top and speaker sockets at the bottom. Find the six holes
immediately left of the screen, below the Audio switch and above Left Mic
([Adafruit photo](https://cdn-learn.adafruit.com/assets/assets/000/096/494/medium800/adafruit_products_Braincraft_HAT_pinouts.jpg?1603823660)).
In this 2×3 block (JP4/JP5), the two holes nearest Left Mic are **GND**.
The middle pair is 3.3 V and the top pair is 5 V. Do not use either for ground.
With all power disconnected, verify near-zero resistance from the
chosen bottom pad to Pi physical pin 6 (underside solder joint). Remove the
HAT before soldering a single header pin. Use a jumper from that pin to the
servo supply negative as the signal reference. Run servo brown directly
to supply negative, not through the HAT. Neither speaker lead is ground.

**First unloaded test without a reboot:** with Raspberry Pi OS `python3-lgpio`,
`pinctrl` and GPIO group access, preview `python3 software/beak_gpio12.py --bench`.
After disconnecting the linkage, add `--live` for the closed setting, then `--live --step -25`
for a small nudge and return. The first move could be large. The test
requires an idle low GPIO12 input, uses finite bursts and releases the line.
Software timing can jitter: don't loop this test or use it for normal operation.

**Hardware PWM and playback:** live mode without `--bench` requires Pi 4
hardware PWM0, `pinctrl` and write access to the Linux
PWM sysfs interface. Check for competing PWM users first. On Raspberry Pi OS,
use `dtoverlay=pwm,pin=12,func=4` in the active boot config, not the default
GPIO18 (BrainCraft I²S). Disable conflicting Pi analogue audio (`dtparam=audio=off`),
not the WM8960 overlay. After reboot verify GPIO12 is PWM0 and recheck HAT audio.
The tool never edits boot config. A killed process can leave hardware PWM running.

- `python3 software/beak_gpio12.py` previews pulses; no GPIO or sound.
- Add `--live --step 0` for a brief unloaded 1400 µs closed-position test. Then try
  `--live --step -25`. Power off before fitting the horn.
  Check direction and clearance in small increments. Stop at buzzing or binding.
- For a short PCM WAV, install NumPy in the active environment and use
  `python3 software/beak_gpio12.py --wav phrase.wav`.
  Installed linkage: **1400 µs closed, 1100 µs fully open** at 50 Hz.
  Recheck calibration after mechanical changes. Live playback requires `aplay`.
  The ZIP's speech logic controls the beak; turn and nod stay simulated.
  Optional `--endpoints 1400 1100` must match the locked calibration.

## Never midcurve

Use this demo, **not the generic `--wav` path**, to reproduce the attended test.
Run from the root of `test/beak-gpio12` with Python 3, NumPy and the included
`parrot-head.zip`. No TTS service, camera, microphone or neck servo is needed.

1. Preview anywhere, without audio or GPIO: `python3 -m software.never_midcurve`.
2. On the calibrated Pi 4 only, check the wiring and clearance above. Turn on
   BrainCraft Audio, check `aplay -l` for `wm8960soundcard` (alsa-utils),
   and keep Pi analogue audio and other PWM clients idle. Confirm GPIO12 is
   ALT0 PWM0 with `pinctrl get 12`. See below if PWM is not loaded.
3. Keep hands clear and the servo power cutoff within reach. From the repo root:

   ```sh
   OPENBLAS_NUM_THREADS=1 python3 -m software.never_midcurve --live --repeat 5
   ```

   Omit `--repeat 5` for a single pass. Each pass should say “never midcurve”,
   close between words, return to closed and release PWM. Stop with Ctrl-C;
   cut servo power immediately if the linkage binds or buzzes. Never force a
   busy channel or assume a hard-killed process released PWM.

**Temporary PWM on the bench Pi:** With servo power disconnected, first check
`sudo dtoverlay -l`, `pinctrl get 12` and `/sys/class/pwm/`. Only if GPIO12
is unused and idle low, no PWM controller is already present and analogue
playback is idle, load `sudo dtoverlay pwm pin=12 func=4`. Confirm the mux
and PWM group access before powering the servo. Do not stack this on a boot
overlay. After testing, disconnect servo power, check `sudo dtoverlay -l`
and confirm both PWM channels are disabled and unexported. Only if your test
overlay is still last, remove it with `sudo dtoverlay -r INDEX` (replace INDEX
with its listed number), then `sudo pinctrl set 12 ip pd` and verify idle low.

**Reference:** the bundled clip is synthetic speech (Flite SLT), already at
80% tempo, 48 kHz stereo PCM. Do not slow it down again. The demo maps the
ZIP's loudness envelope to **1400 µs closed → 1100 µs open** at 50 Hz, with
one tick of lead and at most 60 µs change per tick. It follows the WM8960
ALSA playback pointer, not a timer. Two five-pass bench runs produced the
same 125 commands per pass. Readback verifies PWM settings, not shaft position.
These endpoints apply only to this linkage; recalibrate after any horn change.

Tests without hardware: `python3 -m unittest discover -s tests` with NumPy.

## Planned application

Planned modules:
- `camera.py`: capture still image from Camera Module 3.
- `vision.py`: extract objects and scene.
- `retrieval.py`: select knowledge notes relevant to scene.
- `personality.py`: load configuration and format prompt.
- `generation.py`: invoke AI provider safely.
- `speech.py`: convert and play speech.
- `controller.py`: triggers, cooldown, retry and state management.
- `main.py`: initialize and run.
- systemd service and tests.

See [architecture](../docs/SOFTWARE_ARCHITECTURE.md). Implement incrementally, starting with independent camera and audio smoke tests.
