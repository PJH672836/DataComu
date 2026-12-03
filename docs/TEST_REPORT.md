> 아래는 2026-11 기존 버전의 검증 이력이다. 2026-12 GUI 개편의 현재 결과는 루트 TEST_RESULTS.md를 참조한다.

# Final verification report

Windows x64, Python 3.14.7, 2026-11-04. A fresh virtual environment installed the Windows dependency lock. `pip check` passed, and `python -m pytest -q` passed all **28 tests** with localhost UDP permitted.

| Area | Observed |
| --- | --- |
| FM and tuning | Continuous-phase waveform matched its reference. The demodulator recovered a 717 Hz tone on all three presets. |
| Phase 2 scan | A synthetic TX produced the measured 10,000 Hz FFT peak. B stayed closed at 4,000 Hz, scanned to 10,000 Hz and locked. TX stop removed the peak and closed squelch. |
| UDP | Separate processes relayed RF via the server. Sequence tests covered gaps, reordering and wraparound. Current RF datagrams are 1,014 bytes. |
| Voice and PTT | A scanned localhost WAV recording preserved the expected formant bands. A mistuned radio recorded silence. WAV PTT released and restarted twice. A separate local synthesized spoken WAV check produced 0.996 aligned waveform correlation with the preprocessed source. |
| Environment | Tenfold distance reduced signal power by 20 dB while seeded noise stayed identical. Raising AWGN lowered SNR and altered demodulated PCM. |
| Three-radio scenario | B and C independently found A. At B, clean and recovered SINR exceeded 30 dB and overlap SINR fell below 3 dB. Recovered audio energy spread during overlap and concentrated back at the original tone after retuning. |
| Digital | Clean known-frame BPSK recorded zero BER locally and over UDP. Seeded high noise produced BER above 5% among synchronized frames. |
| Desktop and startup | Offscreen controls exercised server start, PTT, scan, presets and release. Missing server and unavailable output device were handled. Both Windows launcher help invocations worked. PortAudio confirmed the default device format settings. |

Still pending on physical equipment are live microphone PTT, speaker playback and a listening check for intelligibility, and a three-PC LAN rehearsal including Windows firewall and Wi-Fi behavior. Follow [DEMO.md](DEMO.md) for the rehearsal.

## Presentation upgrade verification

- Before changes, all 28 existing tests passed. After changes, `python -m pytest -q` passed all **29 tests**, including the existing DSP, FM, scan, UDP, WAV, interference and BER cases.
- The new test launched the Channel Server and Radio A/B/C as four independent offscreen Windows GUI processes using real UDP. The server plotted a measured CH2 peak. B and C locked and recovered the same WAV content. During A/C overlap, B's SINR fell below 4 dB and the recovered PCM lost tone concentration. Moving A and B to CH3 while C remained on CH2 cleared the displayed overlap and restored B's SINR above 30 dB and recovered tone concentration.
- The same four-process scenario passed using the host's Wi-Fi IPv4 address with a wildcard server bind. This verifies the LAN address configuration on one Windows PC. The separate-PC Wi-Fi, Windows Firewall and audio hardware rehearsal is pending.
- PyInstaller initially picked up an incompatible ICU DLL from another application's PATH entry. Both bundles opened successfully once that DLL was excluded. The build script now isolates PATH during packaging.

- Both final clean Windows x64 EXE bundles passed the offscreen startup and file-log smoke with external Python paths removed. Both use the GUI PE subsystem, and RadioClient includes PortAudio. Distribution on a separate Windows PC without Python remains to be checked.

## Compact presentation UI verification (2026-11-10)

- Final serial run: 29 localhost tests passed. The same-PC Wi-Fi IPv4 rehearsal passed separately.
- The GUI regression checks that pausing freezes receiver tuning and acquisition, stepping holds the next channel, resume can lock, stop retains the selected frequency, and Display Pause keeps FFT data fixed while UDP and squelch continue.
- Windows offscreen captures used real localhost traffic. The compact panel, DETAIL, separate ADVANCED dialog, server plot and environment layout were checked. Both rebuilt EXEs passed startup/log smoke.
- Running tests alongside the EXE build exceeded two real-time test budgets. The serial rerun passed. Physical audio and separate-PC LAN validation remain pending.

## Manual walkthrough and missing microphone regression (2026-11-10)

- Baseline: 28 passed and the existing GUI rehearsal missed its 12-second startup deadline. A direct server worker launch then succeeded without a Python traceback. The test now waits for a Qt event-loop readiness signal and uses a separate bounded startup deadline, retaining the original interactive-response deadline.
- A subsequent run passed its assertions and terminated with Windows ucrtbase.dll exception 0xc0000409. Native teardown was reproduced when the dashboard test hosted the server and radio panels in one Qt application. The dashboard test now uses the deployed one-panel-per-process topology, keeps the control assertions, and checks each clean exit. Rehearsal threads are joined before process cleanup.
- Final full suite: 30 passed, including the missing-default-microphone regression. Four independent offscreen GUI processes used the actual localhost UDP path. B initially stayed muted at 4 kHz, B/C scanned and locked at 10 kHz, and B generated nonzero recovered PCM. The separate speech-like WAV test wrote and checked recovered WAV samples.
- The live GUI run measured B SINR 55.5 → 0.0 → 55.8 dB for clean CH2, same-channel A/C transmission, and CH3 recovery. The recovered PCM fraction in A's tone band was 1.000 → 0.854 → 0.981. Display Pause held the FFT samples unchanged while recovery occurred, and resume showed CH3. Scan Pause/Resume/Step/Stop were verified through the actual buttons.
- Applying A→B distance 1→10 reduced measured signal power 0.5000→0.0050 and displayed 20.0 dB path loss. Raising configured AWGN from -50 to -35 dB reduced measured SNR from 53.8 to 40.3 dB with distance restored.
- Reproduced the reported PortAudio Error querying device -1 by removing the default input selection. The radio now validates the input before starting PTT and explains explicit device selection or PCM WAV. The device picker only offers Default device when Windows exposes a usable default for the selected direction. Updated 설명서.txt sections 2 and 6.
- Pending manual checks: visible desktop mouse/device dialog interaction, physical microphone and playback intelligibility on the teammate PC, and cross-PC LAN/firewall.

- Rebuilt RadioClient.exe with the missing-input fix. Both EXEs passed startup/log smoke. Replaced dist.zip after checking all 832 entries, CRCs, and the hashes of both bundled EXEs.
