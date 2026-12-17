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
After disconnecting the linkage, add `--live` to center, then `--live --step 25`
for a small nudge and return. The first move to center could be large. The test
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
- Add `--live --step 0` for a brief unloaded 1500 µs neutral test. Then try
  `--live --step 25` or `--live --step -25`. Power off before fitting the horn.
  Check direction and clearance in small increments. Stop at buzzing or binding.
- For a short PCM WAV, install NumPy in the active environment and use
  `python3 software/beak_gpio12.py --wav phrase.wav --endpoints 1500 1550`.
  These are example **closed and open pulse widths**, not calibrated values.
  Replace both with measured safe limits before adding `--live` (requires `aplay`).
  The ZIP's speech logic controls the beak; turn and nod stay simulated.
  This bench tool intentionally limits endpoints to 1300–1700 µs.

Tests: `python3 -m unittest discover -s tests -p 'test_beak_gpio12.py'` with NumPy.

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
