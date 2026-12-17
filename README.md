# AI Parrot — Interactive Sculpture

**Status:** working Pi prototype; mechanical and interaction work in progress | **Updated:** December 2026

A parrot-sized artwork about how humans absorb beliefs and repeat them as if they were their own. The **planned** installation uses a hidden camera to observe everyday objects, retrieve ideas from a curated knowledge archive, and speak a short interpretation. The current Pi prototype handles camera recognition and narrowly gated speech; knowledge retrieval and open-ended interpretation have not been built.

**Beak test branch:** [Replay “never midcurve” on the Pi 4 + BrainCraft](software/README.md#never-midcurve). The demo drives the beak only; it does not install or replace the voice app.

## Project scope
- Prototype **one physical parrot** first, designed to scale to five distinct sculptures and personalities.
- Build **The Philosopher**, influenced by Alan Watts, Zen, Taoist themes, attention and impermanence.
- Document **The Radical**, influenced by leftist critique, as an alternate personality for later testing.
- Treat interpretation and object recognition separately: same visible facts can lead to different ideological conclusions.
- Responses should be original; never invent attributed quotes.

## Hardware already owned
- Raspberry Pi 4 Model B (**RAM size not yet confirmed**, 4GB recommended with cloud AI)
- Adafruit BrainCraft HAT #4374
- Raspberry Pi Camera Module 3
- USB microphone and two speakers wired to the BrainCraft HAT
- MG90S beak servo tested on GPIO12; neck servos not tested here

See [hardware/BOM.md](hardware/BOM.md) for the purchase checklist.

## Mechanical prototype files

[Test neck assy v1](hardware/test-neck-assy-v1/) contains the native Fusion assembly and 13 named component 3MFs for the MG90S/PETG neck prototype. Read its limitations before printing: the yaw output gear has a known non-manifold junction requiring repair. This is a test checkpoint, not a qualified hardware release.

## Work plan
1. [30-day plan](docs/30_DAY_PLAN.md)
2. [Fresh Pi setup](docs/PI_SETUP.md)
3. [System architecture](docs/SOFTWARE_ARCHITECTURE.md)
4. [Personality design](docs/PERSONALITY_DESIGN.md)
5. [Acceptance checklist](tests/ACCEPTANCE.md)
6. [Open decisions](docs/OPEN_DECISIONS.md)

## Technical status

**This public repository includes the standalone beak test, not the live camera/voice app.** In a separate working copy on the Raspberry Pi, we have demonstrated:

- Camera Module 3 preview on the BrainCraft display, with a mirrored HDMI view, CPU-based object recognition, and a secondary, explicitly **tentative** object caption. Local, consent-based face examples are kept private; unknown or multiple faces are not named.
- Narrowly approved, recognition-triggered phrases. Speech is rendered by a Mac-side voice service and played through the Pi's BrainCraft speaker terminals when the WM8960 sound card is available. The artist has heard test playback from the Pi.
- USB-microphone speech repetition and manually armed, time-limited “Loro” wake trials. A confirmed Spanish trial repeated only the words after “Loro”; an English trial produced an audible Pi reply, but its exact transcription was not confirmed against the original sentence. The microphone is **not** an unattended or always-on listener.

**Still open:** the WM8960 audio overlay was loaded dynamically and can disappear after a reboot; neck servo wiring/movement, persistent audio setup, robust wake-word accuracy, open-ended scene interpretation, curated knowledge retrieval, and unattended recovery are not verified or complete. The live Pi code, local voice recordings, face examples, model files, and credentials have **not** been copied into this public repository. Review and separate publishable code before adding any software here.

## Privacy and licensing
Do not upload API keys, Wi-Fi credentials, visitor images, unlicensed books/transcripts, or private artistic research to this public repository. Keep restricted source materials in private storage and maintain backups.

## References
- [BrainCraft HAT](https://learn.adafruit.com/adafruit-braincraft-hat-easy-machine-learning-for-raspberry-pi/overview)
- [Raspberry Pi camera software](https://www.raspberrypi.com/documentation/accessories/camera-software.html)
