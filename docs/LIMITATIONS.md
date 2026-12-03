# Limitations

- Frequency, distance and power are simulation values. Receive levels are relative and the path-loss curve is uncalibrated.
- The channel models log-distance attenuation, AWGN and additive overlapping waveforms. It does not model multipath, shadowing, hardware nonlinearities or carrier drift.
- UDP peers use a short registration timeout, bounded buffers and drop late sample packets. There is no retransmission, clock synchronization or adaptive jitter control. Strong coincident signals can saturate the sample encoding.
- The controlled LAN protocol is unencrypted and unauthenticated. Use it on a trusted private LAN.
- The digital mode uses fixed test frames on the three presets and computes BER only for synchronized payloads. Voice mode uses level, SNR/SINR and UDP counters.
- Automated localhost tests cover the waveform and the desktop controls. Physical audio devices, spoken intelligibility by listening, LAN firewall behavior and the three-PC classroom rehearsal remain open.
