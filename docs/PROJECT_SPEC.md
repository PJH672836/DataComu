# PROJECT_SPEC.md — Virtual Walkie-Talkie Communication Simulator

## 1. Purpose
Create a "real simulation" of a walkie-talkie communication process.

The project must not be a GUI that simply maps CH1/CH2/CH3 to equal integers and forwards audio.
It should simulate the internal signal path sufficiently that a user can see and hear how:
- voice becomes a modulated signal,
- a receiver searches frequencies,
- a signal is detected and locked,
- distance/noise/interference affect the received signal,
- the recovered voice changes as channel conditions change.

Actual laptop-to-laptop transport is UDP.
The "radio" environment itself is a software simulation.

## 2. Core user story
A transmitter Radio A is outside the classroom and a receiver Radio B is inside.

A:
1. tunes to a virtual frequency/preset,
2. presses PTT,
3. speaks into the microphone.

The Radio Client:
1. captures PCM audio,
2. band-limits/normalizes it,
3. FM-modulates a virtual carrier,
4. packetizes the simulated RF samples,
5. sends them to the Channel Server via UDP.

The Channel Server:
1. receives active RF sample blocks,
2. knows the virtual positions/distance or configured distance for each radio pair,
3. applies path loss,
4. adds noise,
5. combines simultaneous transmitters,
6. creates the receiver-specific composite signal,
7. forwards that simulated RF block to each listening Radio Client,
8. visualizes the actual composite spectrum.

B:
1. scans virtual channels/frequencies,
2. measures energy in each receive band,
3. detects a usable signal,
4. stops scanning and locks,
5. opens squelch,
6. band-selects the desired signal,
7. FM-demodulates it,
8. plays recovered audio.

A third Radio C is simply another instance of the same Radio Client.

## 3. Program types

### Channel Server
Main screen should contain:
- Start/Stop server
- bind address/port
- registered radios list
- each radio's ID and current state
- active TX frequency
- virtual distance/environment controls
- live wideband spectrum
- noise floor indication
- active signal markers
- interference indicator
- event log

Useful optional panels:
- selected receiver composite waveform
- SNR/SINR history
- packet statistics

### Radio Client
Main screen should resemble a practical radio control panel, but function matters more than decoration.

Required controls:
- Radio ID
- Server IP/port
- Connect/Disconnect
- preset channel buttons or selector
- frequency display
- manual tuning control
- SCAN
- PTT
- squelch threshold/control
- microphone/output device selector if needed

Required state:
- TX / RX / SCANNING
- SIGNAL DETECTED
- LOCKED
- SQUELCH OPEN/CLOSED
- simulated receive level
- SNR/SINR
- network status

Required visualizations:
- local receive spectrum or focused band view
- optional transmit/recovered waveform

## 4. Virtual channels
Initial defaults:
- CH1 = 4.0 kHz
- CH2 = 10.0 kHz
- CH3 = 16.0 kHz

These are deliberately scaled simulation frequencies.
They are not real walkie-talkie allocations.

Initial signal assumptions:
- sample rate = 48 kHz
- voice bandwidth ≈ 1.5 kHz
- FM deviation ≈ 0.5 kHz

The goal is to keep the channels separated enough for a stable classroom demonstration while keeping the whole simulation under Nyquist.

The implementation may adjust exact values after verification, but it must preserve three distinct channels and document why values changed.

## 5. Voice/FM signal chain

### Transmitter
mic PCM
-> DC removal / normalization
-> low-pass filter
-> FM modulator
-> simulated RF sample block
-> UDP packet to server

A simple discrete FM implementation is acceptable:
- normalize message m[n]
- instantaneous frequency = fc + deviation * m[n]
- integrate phase
- output cos(phase[n])

Maintain phase continuity across blocks.

### Server / virtual medium
For each receiver:
- apply transmitter-to-receiver attenuation
- combine all relevant active transmitter signals
- add AWGN
- produce composite wideband sample block
- compute metrics from the actual signal where possible
- forward to receiver

### Receiver
received composite
-> tuner/band-pass filter around current frequency
-> signal-power estimate
-> scan/detect/lock/squelch state machine
-> FM demodulator
-> post low-pass/de-emphasis if useful
-> audio playback

## 6. Scan logic
SCAN must not query "which channel is active?" from the server as a shortcut.

Instead, the Radio Client should inspect received simulated signal data.

Recommended simplified scan:
1. tune to candidate CH1
2. measure band power over N windows
3. estimate/compare against noise floor and threshold
4. if not detected, move to CH2
5. repeat
6. if detected consistently, stop and LOCK

The UI animation must reflect this real state machine.

For a more continuous-looking tuning experience, the UI may animate between channel frequencies, but the actual decision must still come from signal-energy calculations.

## 7. Path loss / attenuation
Use an explainable log-distance model.

Example form:
PL(d) = PL(d0) + 10*n*log10(d/d0)

The simulator does not need real-world calibration.
Use consistent relative values and document:
- reference distance
- path loss exponent
- reference loss/level

Distance increase should reduce received signal power.
Do not implement "distance directly adds noise."

## 8. Noise and SNR
Use AWGN.

Measure or control signal/noise power consistently.

SNR:
SNR_dB = 10*log10(P_signal / P_noise)

The initial clean demo should use low noise so the voice is clearly understandable.

## 9. Interference and SINR
When A and C transmit at overlapping times/frequencies, combine their actual simulated waveforms at B.

For B:
desired = A
interference = C
noise = AWGN

SINR = P_desired / (P_interference + P_noise)

The degraded audio should result from the receiver processing the degraded composite signal.
Do not merely set "BER = high" or play a pre-made distorted audio clip.

## 10. UDP transport
UDP is not the simulated RF medium; it is the physical LAN transport used to move simulation sample blocks between computers.

Recommended packet content:
- protocol/version
- message type
- radio ID
- sequence number
- timestamp
- sample rate
- sample count
- optional metadata
- int16 simulated RF samples

Try to keep sample packets under roughly 1200 bytes where practical.
At 48 kHz, 10 ms = 480 samples.
480 int16 samples = 960 bytes before headers, which is a convenient starting point.

Use sequence numbers to observe packet loss/out-of-order delivery.

## 11. Packet loss vs radio impairment
Keep them distinct.

Network packet loss:
- caused by the actual UDP/LAN transport
- measured from sequence gaps

Simulated radio impairment:
- caused by path loss, noise, interference, filtering, tuning
- should affect simulated signal/recovered audio

The UI/report should not mix these two causes.

## 12. BER
Voice/FM is an analog-style simulated waveform over digital computation.
Do not report arbitrary audio-sample differences as "BER".

If BER is required by the project:
- add a separate "Digital Test" mode
- transmit a known bit pattern/frame through the same environment
- use a simple digital modulation/demodulation suitable for the course, such as BPSK
- compare original vs recovered bits
- BER = erroneous bits / total transmitted bits

Voice mode metrics:
- SNR/SINR
- packet loss
- receive level
- waveform/spectrum
- optionally audio correlation or another clearly named voice metric

Digital Test mode metrics:
- BER
- detected bit errors

## 13. C radio behavior
C is not a special hacker application.
It is another normal Radio Client instance.

Demonstration:
1. C begins on another channel.
2. C runs SCAN.
3. It detects A's active frequency from actual simulated signal energy.
4. C locks and can receive the unencrypted simulated voice.
5. C then transmits on the same frequency.
6. B's composite signal is degraded by actual same-band interference.
7. A/B move to another virtual frequency.
8. communication recovers.

Call this "same-channel interference" or "simulated intentional interference" in the project.
Do not claim real RF jamming.

## 14. Security model
For the basic demo, communications are intentionally unencrypted so another simulated receiver tuned to the same channel can recover the signal.

If asked about security:
- real systems would add authentication/encryption
- encryption is not required for the core signal-processing demonstration
- an optional later extension could encrypt the voice/data payload before modulation

Do not add real interception features for external traffic.

## 15. Development fallback modes
The app must support:
- localhost multi-process demo on one PC
- multi-PC LAN demo
- synthetic tone input
- prerecorded WAV input
- live microphone PTT

Use synthetic/WAV input to make tests deterministic.
Live microphone is for final integration/presentation.

## 16. Final presentation topology

### Laptop 1 — Channel Server
Inside classroom:
- Channel Server full screen
- wideband spectrum
- A/B/C state
- interference/SNR/SINR state
- optionally launch Radio C as a second window

### Laptop 2 — Radio B
Inside classroom:
- receiver/scanner
- speaker output
- scan/tune/lock demonstration

### Laptop 3 — Radio A
Can be just outside classroom:
- transmitter
- PTT + microphone

Purpose of physical separation:
- visibly prove LAN communication between separate systems
- reduce acoustic feedback
- keep A microphone away from B speaker

All devices remain on the same controlled LAN/Wi-Fi.

## 17. Success criteria
The project is successful when:
- A PTT produces a real simulated FM signal derived from live/WAV PCM.
- Server FFT shows that actual signal in the correct virtual band.
- B can fail to receive when mistuned.
- B can scan the simulated RF data and find the active channel.
- B can lock/demodulate and play understandable clean audio.
- increasing distance/noise changes the actual received waveform and metrics.
- C can independently scan and receive.
- simultaneous A/C transmission degrades B through waveform-level interference.
- moving A/B to another channel restores quality.
- all of this works on one PC for development and on multiple PCs for final demonstration.
