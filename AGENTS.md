# AGENTS.md — Radio Communication Simulator

## Repository mission
Build a Windows-friendly educational walkie-talkie/radio communication simulator for a university Data Communications project.

This must be a real signal/process simulation, not a button-driven UI that merely pretends communication happened.

## Non-negotiable principles
1. Every visible state must come from internal simulation state or measured network state.
   - Do not fake spectrum peaks, SNR changes, BER changes, scan results, lock states, or interference effects solely for presentation.
2. Do not implement real RF transmission, real RF jamming, or interception of external communications.
   - All radio frequency behavior is a closed software simulation.
3. Actual communication between computers uses UDP over a normal LAN/Wi-Fi network.
4. The simulated radio path must model:
   - virtual carrier/center frequency
   - channel bandwidth
   - FM modulation/demodulation for voice
   - receiver tuning
   - scan
   - signal detection
   - lock
   - squelch
   - attenuation/path loss
   - AWGN noise
   - same-frequency interference
5. The server panel spectrum must be derived from the current simulated waveform using FFT/Welch or an equivalent real calculation.
6. A receiver must not receive merely because channel IDs are equal.
   - Reception must be decided from tuned frequency, receive bandwidth, received power/energy, noise/interference, and receiver state.
7. Keep voice-quality metrics and digital BER conceptually correct.
   - Do not label arbitrary audio sample differences as BER.
   - If BER is implemented, use a separate known digital test payload/mode and compare transmitted and recovered bits.
8. Prefer correctness and a working vertical slice over feature count.
9. Never claim the simulator uses real RF measurements or real radio-frequency transmission.
10. Maintain a single Radio Client application used for A, B, C, etc. Do not create separate A/B/C codebases.

## Technology defaults
- Python 3.12+
- PySide6 for GUI
- PyQtGraph for live spectrum/waveform visualization
- NumPy for DSP and array processing
- SciPy for filters/signal utilities where useful
- sounddevice for microphone/speaker I/O
- Python socket module for UDP networking
- pytest for automated tests

Avoid introducing heavy frameworks unless there is a concrete need.

## Architecture
There are only two executable applications:

### 1. Channel Server
Responsibilities:
- register/track Radio Clients
- receive simulated RF sample blocks from transmitters
- combine active transmitters into a virtual shared medium
- apply receiver-specific path loss, noise, and interference
- generate receiver-specific composite signal blocks
- forward simulated RF blocks to receiving clients via UDP
- show live spectrum and system state
- show active transmitters, frequencies, signal levels, and interference state

### 2. Radio Client
Same executable for every radio ID.
Responsibilities:
- choose/tune virtual frequency
- manual tuning and channel presets
- SCAN
- signal detection / lock / squelch
- PTT
- microphone PCM capture
- voice preprocessing
- FM modulation before transmission
- UDP send of simulated RF sample blocks
- receive composite simulated RF blocks
- band selection/filtering
- FM demodulation
- speaker playback
- display receive level, SNR/SINR, lock/squelch state
- optional digital BER test mode

## DSP defaults
These are simulation parameters, not real radio allocations.
- simulation sample rate: 48 kHz
- initial virtual channels: 4 kHz, 10 kHz, 16 kHz center frequency
- voice low-pass target: about 1.5 kHz
- initial FM frequency deviation: about 0.5 kHz
- initial block size: 10 ms
- transmit sample transport: int16 or another representation that keeps UDP datagrams comfortably below MTU
- default initial environment: short distance, low noise, no interference, so clean voice is possible

Parameters may be refined if tests show a better stable configuration, but document any change.

## Channel/environment model
Start simple and explainable:
- log-distance path-loss model
- additive white Gaussian noise
- received signal power and noise power used to compute SNR
- when multiple transmitters overlap in the receiver bandwidth, include interference power and compute SINR
- same-frequency simultaneous transmissions should degrade the actual composite waveform rather than only changing a UI number

Do not assert real-world calibrated dBm/RSSI unless the simulator is actually calibrated. Prefer labels such as "Simulated Rx Level" where appropriate.

## Receiver model
SCAN must be functional:
- step through configured virtual channels/frequencies
- measure band energy/power from the current simulated received signal
- compare against a threshold/noise floor
- require a small stability window to avoid instant false locks
- when detected, stop scanning and tune/lock
- squelch opens only when receive conditions satisfy configured threshold(s)

LOCK is a simulated receiver state, not a decorative animation.

## Networking rules
- UDP is the real transport between laptops.
- Include sequence numbers and timestamps in real-time sample packets.
- Keep UDP datagrams small enough to avoid IP fragmentation under normal Ethernet/Wi-Fi MTU.
- Support localhost development and multi-PC LAN operation without code changes.
- Server IP/port must be configurable.
- Build graceful handling for packet loss/out-of-order packets.
- Do not confuse UDP transport behavior with simulated RF behavior in the UI or documentation.

## Development and verification
Before editing, read:
- docs/PROJECT_SPEC.md
- PLANS.md

For each phase:
1. implement only the approved phase scope plus necessary fixes
2. add or update tests
3. run automated tests
4. run a deterministic local smoke test when possible
5. update PLANS.md with status and decisions
6. preserve all already-working earlier phases

If real microphone/speaker hardware is unavailable in the agent environment:
- use a deterministic WAV or synthetic tone source for verification
- keep hardware I/O code behind a clean interface
- continue development and record the hardware test as pending

Do not block progress merely because multiple physical laptops are unavailable. The whole system must support Server + multiple Radio Client processes on one PC for development.

## Quality rules
- Prefer small modules with explicit responsibilities.
- Keep DSP pure/testable where possible.
- Keep GUI, networking, DSP, and audio I/O separated.
- No magic numbers scattered through code; centralize simulation parameters.
- Add comments for communication/DSP concepts, not obvious Python syntax.
- Log major state transitions: TX start/stop, scan, detect, lock, squelch, packet loss, interference.
- Avoid silent exception swallowing.
- Ensure app shutdown closes sockets/audio streams/timers cleanly.

## Presentation acceptance goal
The final demonstration should be able to show:
1. A and B initially separated physically but on the same LAN.
2. A transmits clean PTT voice on one virtual frequency.
3. Server spectrum visibly shows the real simulated signal energy.
4. B scans and finds the active virtual channel from calculated signal energy.
5. B locks, opens squelch, demodulates, and plays the voice cleanly.
6. C launches as another instance of the same Radio Client, scans, finds, and receives the same signal.
7. C transmits on the same frequency while A is transmitting.
8. The actual composite waveform changes, SINR falls, and B's recovered audio degrades.
9. A/B move to another virtual frequency and communication recovers.
10. Server panel makes the normal → interference → recovery sequence visually obvious.

## Safety boundary
This repository must remain a closed software simulation.
Do not add features for transmitting RF energy, controlling RF transmitters, interfering with real wireless systems, or intercepting third-party communications.
