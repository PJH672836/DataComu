# PLANS.md — Build Phases

Codex should keep this file updated as the implementation progresses.
Do not skip verification just to reach later features.

## Phase 0 — Repository foundation
Status: Verified

Deliverables:
- project structure
- virtual environment / requirements
- configuration module
- logging
- pytest setup
- README run instructions
- architecture notes

Acceptance:
- tests run successfully
- both executable entrypoints start without crashing in placeholder mode

## Phase 1 — DSP foundation
Status: Verified

Implement pure/testable DSP modules:
- signal block abstraction
- continuous-phase FM modulator
- FM demodulator
- low-pass and band-pass helpers
- power/RMS measurement
- FFT/spectrum helper
- AWGN generator
- path-loss helper

Acceptance:
- deterministic unit tests for FM tone modulation/demodulation
- recovered test tone frequency is correct within tolerance
- channel filters isolate test carriers
- noise/SNR helper tests pass

## Phase 2 — Local virtual RF world
Status: Verified

No network or microphone required yet.

Implement:
- 3 virtual channels
- synthetic transmitter
- composite virtual medium
- receiver tuner
- scan state machine
- signal detection
- lock
- squelch
- server spectrum UI

Acceptance:
- synthetic TX at CH2 creates a real FFT peak at CH2
- receiver on CH1 does not lock to CH2
- SCAN steps through candidates and locks CH2 from measured signal energy
- stopping TX removes the signal and closes squelch after timeout

This phase is the key proof that the project is not a button-driven mockup.

## Phase 3 — UDP transport
Status: Verified

Implement:
- server/client registration
- UDP RF sample packets
- sequence/timestamp
- localhost multi-process mode
- LAN configuration
- packet statistics

Acceptance:
- Radio A process transmits simulated RF blocks to Server
- Server forwards receiver-specific composite RF blocks to Radio B process
- no direct A->B shortcut
- packet loss/out-of-order stats work
- packet sizes stay below safe MTU target

## Phase 4 — WAV voice vertical slice
Status: Signal path verified; listening check pending

Implement:
- WAV PCM source
- voice preprocessing
- FM modulation
- UDP
- virtual channel
- receiver scan/tune
- FM demodulation
- WAV/audio output or playback

Acceptance:
- clean environment produces understandable recovered speech
- wrong frequency does not produce normal voice
- scan finds active channel and recovered speech begins after lock

## Phase 5 — Real-time PTT audio
Status: WAV PTT verified; physical audio pending

Implement:
- microphone capture
- PTT state
- speaker playback
- buffering/jitter handling sufficient for classroom LAN
- clean shutdown/restart

Acceptance:
- live A speech can be heard at B
- normal state is clearly intelligible
- PTT release stops TX and server spectrum signal disappears

If microphone hardware is unavailable to Codex, verify with deterministic WAV streaming and mark physical audio test pending.

## Phase 6 — Environment controls
Status: Verified

Implement:
- distance
- log-distance path loss
- noise control
- simulated receive level
- SNR
- server controls/visualization

Acceptance:
- increasing distance lowers received signal power
- distance does not directly increase noise
- increasing AWGN lowers measured SNR
- recovered audio degrades from the actual signal path

## Phase 7 — C radio and interference
Status: Verified on localhost; listening check pending

Implement:
- third Radio Client instance with no special code
- C scanning and lock
- same-band simultaneous transmission
- interference power
- SINR
- presentation-friendly state visualization

Acceptance:
- C finds A using the same scan algorithm as B
- A and C simultaneous TX alters the actual composite signal
- B SINR decreases
- recovered B audio audibly degrades
- when A/B retune away from C, quality recovers

## Phase 8 — Digital BER test mode
Status: Verified

Implement:
- known test bit frame
- simple digital modulation/demodulation such as BPSK
- BER calculation
- error-location visualization where useful

Acceptance:
- clean channel BER is near zero
- increased noise/interference causes measured BER to rise
- BER is not calculated by comparing arbitrary analog audio samples

If schedule is tight, this phase may be reduced before compromising Phases 1–7.

## Phase 9 — Presentation mode / polish
Status: Local rehearsal verified; three-PC rehearsal pending

Implement:
- clear server dashboard
- radio UI cleanup
- labels indicating "SIMULATED RF"
- normal / noisy / interference / recovery presets
- device selection/error handling
- demo event log
- full 3-PC rehearsal documentation

Acceptance:
- one-PC fallback demo works
- 3-PC LAN demo works
- clean voice -> scan -> C receive -> interference -> recovery flow is repeatable
- no fake state or pre-scripted result is required to make the demo work

## Phase 10 — Packaging and final verification
Status: Windows install and localhost verified; physical LAN and audio pending

Deliverables:
- requirements lock
- startup scripts
- Windows run guide
- troubleshooting guide
- architecture diagram
- limitations document
- final test report

Final checks:
- fresh environment install
- localhost demo
- LAN demo
- graceful handling when audio device/server is missing
- all automated tests pass

## Working rule
Codex may refine implementation details when necessary, but must not silently change the project's core model.
Any material architecture change must be recorded in this file under a "Decisions" section with rationale.

## Verification log

- Phase 0 — Both placeholder entry points launched in the Windows virtual environment. An automated smoke command verified block timing and channel bounds. The pytest suite repeats the configuration and command-line checks.

- Phases 0–1 — Full pytest run passed 8 tests on Windows. FM matches a continuous reference across block boundaries, recovers a 717 Hz tone on all three carriers, and passes filter isolation, seeded AWGN and path-gain checks.

- Phase 2 — 11 tests passed. The CLI smoke measured a 10,000 Hz FFT peak, verified CH1 stayed closed, scanned from CH1 to CH2, locked CH2, and closed squelch after TX stopped. Seeded noise did not lock in 400 blocks. A Qt offscreen event loop exercised the live plot and scan state.

## Decisions

- Use real passband FM, continuous oscillator phase and streaming complex baseband filtering. The defaults remain 48 kHz, 10 ms, and 4/10/16 kHz virtual channels.
- Use Hann-window FFT bin power for the server plot and receiver band detection. The median outlier-resistant floor estimate, three-block detection and eight-block release govern scan and squelch. Levels are relative to full-scale sample power.
- Use a 1-unit reference distance, exponent 2, and 0 dB reference loss, with closer links clamped at unity gain. AWGN is independent of distance.

## Transport verification

- Phase 3 — 14 tests passed with localhost UDP enabled. Separate server, A and B processes verified registration and CH2 lock through relayed RF samples. Tests also checked uint32 sequence wrap, gaps, reordering and the 998-byte sample datagram. A bare UDP probe confirmed the default sandbox drops loopback traffic, so the process test ran with network access approved.
- The server clocks one mix per 10 ms and uses bounded per-transmitter queues. UDP sequences measure transport gaps separately from RF conditions. A single client executable serves all radio IDs.

- Phase 4 — 16 tests passed. PCM WAV crossed the actual localhost UDP path, a scanning receiver locked CH2, the mistuned receiver recorded exact silence, and the scanned recording retained the expected formant-band energy. The test checks deterministic speech-like formants and quieting after EOF. Human listening to a recovered speech WAV and live acoustic checks remain pending.

- Phase 5 — 18 tests passed. The desktop client supports hold-to-talk with PortAudio microphone or WAV input and a bounded, prefilling speaker queue. The localhost WAV PTT test pressed, received and released twice, checking the spectrum peak and squelch on every cycle. An offscreen client connected with playback disabled, displayed the missing-server state and closed cleanly. A physical microphone, speaker and end-to-end live intelligibility check are pending.

- Phase 6 — 20 tests passed. Equal-seed links at distances 1 and 10 had identical noise and a 20 dB signal/SNR difference. Increasing AWGN reduced measured SNR and altered demodulated samples. An offscreen UDP dashboard started, plotted 241 actual FFT bins and shut down. Relative Rx level is measured by the receiver. The server measures each realized component within the tuned band and reports diagnostics without participating in scan decisions.

- Phase 7 — 21 tests passed. Three identical radio engines over UDP demonstrated B and C scanning independently, B losing over 20 percentage points of recovered 700 Hz energy concentration during A/C overlap, and B recovering above 95% after A/B moved to CH1. Clean/recovered SINR exceeded 30 dB and collision SINR fell below 3 dB. The dashboard and radio display overlap from measured component powers. The strongest in-band component is treated as desired, with the remainder counted as interference. Listening on physical speakers and repeating with three PCs are pending.

- Phase 8 — 26 tests passed. The independent BPSK modem sent known 12-bit payloads with eight training symbols per block. It decoded at zero BER in clean seeded tests and in separate localhost sender/receiver processes. Seeded high AWGN produced BER above 5% in synchronized frames and separate synchronization losses. Unavailable frames and UDP gaps are reported separately from the BER denominator.

- Phase 9 — 27 tests passed. Offscreen desktop controls started a real localhost server, keyed A, held B closed while mistuned, scanned and displayed lock, changed actual AWGN through presets, and closed squelch on release. The one-PC and three-PC procedures are in docs/DEMO.md. The local three-radio test covers overlap and recovery. The physical three-PC rehearsal remains pending.

## Final verification

- Phase 10 — A fresh Windows x64 Python 3.14.7 virtual environment installed the pinned dependencies, passed pip check and the Phase 2 CLI smoke, and ran all 28 tests successfully. Both PowerShell startup scripts passed their help checks. The current v2 sample packet is 1,014 bytes.
- A Windows synthesized spoken WAV passed the local FM/scan/record path with 0.996 aligned correlation against the preprocessed voice. PortAudio enumerated devices and validated 48 kHz mono float32 for the defaults. An unavailable output device and a missing server were handled in the desktop regression.
- Physical microphone capture under PTT, speaker playback and intelligibility by listening, firewall/Wi-Fi behavior, and the three-PC LAN rehearsal remain pending. See docs/TEST_REPORT.md and docs/DEMO.md.

## Presentation upgrade

- Baseline verified before editing. All 28 tests passed on Windows with localhost UDP. Both module help commands list the existing GUI and CLI modes. The server supports loopback and configurable IPv4 bind. The client supports configurable host/port, GUI microphone and PCM WAV through LiveRadio, and optional playback. Physical audio and multi-PC LAN remain unverified.
- Plan: improve LAN feedback and both panels, verify the CH2 collision to CH3 recovery workflow with actual UDP, then prepare launchers and assess Windows executable packaging.

- Presentation implementation: added the industrial radio LCD and controls, live server spectrum overlays and peer table, device pickers, and actionable LAN errors. Added optional STATUS datagrams with their own sequence to report the real receiver state and tuner position. The existing REGISTER tuning, RF sample layout, metrics, FM and BER paths still operate independently of STATUS.
- Source rehearsal: the existing 28 tests and new four-process desktop rehearsal passed. WAV PTT at CH2 was recovered by both scanning radios. A/C overlap degraded B's PCM and SINR, and moving A/B to CH3 cleared the interference while C stayed on CH2. The test also passed on the same PC using its Wi-Fi IPv4 address and wildcard server bind.

- Packaging decision: use one Windows x64 onedir bundle per app, with a windowed executable, bundled runtime and per-process rotating logs. PyInstaller initially pulled in an unrelated ICU DLL from PATH. Excluding it restored both GUI launches. Build-Exe.ps1 now uses a clean build and restricts PATH to Windows system directories to prevent a repeat.

- Final clean-build verification passed for ChannelServer.exe and RadioClient.exe. Both opened offscreen and wrote per-process logs from a temporary working directory with external Python paths removed. Both PE headers use the Windows GUI subsystem. The RadioClient bundle includes PortAudio. Final source suite: 29 passed.
- Remaining field checks: actual microphone PTT, listening on a physical speaker or headphones, cross-PC UDP and private firewall behavior, and installation on a separate Windows PC with no system Python.

## Presentation UI simplification (2026-11-10)

- Radio defaults to a compact LCD and channel/SCAN/PTT controls. ADVANCED opens a separate settings window for tuning, network and audio. DETAIL holds actual received samples, spectral and link measurements. The separate BPSK BER workflow remains available.
- GUI scan observes up to 60 received blocks per empty channel. The original eight-block default is retained for non-GUI callers, with the same detection and release thresholds. Pause holds the real scan counters and frequency, step advances one channel and holds, resume continues, and stop returns to manual reception. Paused status is carried in the existing optional UDP status packet.
- The server plot can be held or refreshed at 20, 5, or 2 Hz independently of simulation and UDP. Radio cards stay live. ENVIRONMENT and LOG are collapsed by default. Presets use actual default link distance and AWGN, with no generated interference scenario.
- Offscreen Windows captures used real localhost TX and RX data. Adjusted DETAIL sizing, shortened status and chart labels, and verified the PTT and status widgets no longer overlap. Existing field checks for microphone, playback and cross-PC LAN are still open.

- Final verification without a parallel build: all 29 localhost tests passed, and the same-PC Wi-Fi IPv4 four-process rehearsal passed separately. An earlier overlapping build/test run exceeded the WAV and GUI startup timing budgets. Both refreshed EXEs passed the offscreen startup/log smoke and include the final GUI code.

## Manual walkthrough and microphone fix (2026-11-10)

- Final source suite passed 30 tests, with real localhost GUI processes exercising WAV, scan controls, FFT display pause, same-channel interference, CH3 recovery and measured environment changes.
- Fixed test startup readiness and replaced a same-process multi-panel test that reproduced native Qt shutdown errors with the deployed independent-process topology. No test was skipped.
- The missing default PortAudio input now produces actionable microphone/WAV guidance without starting TX. The operator manual documents explicit device selection and the WAV fallback. See docs/TEST_REPORT.md for measurements and pending physical checks.


## Korean GUI / education redesign (2026-12-03)

- Scope authorized: preserve DSP, v2 wire layout and independent server/client; rebuild navigation and add real-data education tools. No RF hardware or external traffic features.
- Phase 1: re-read repository instructions and inspected all DSP/GUI paths. Before screenshots retained in screenshots/before. New baseline: 29 passed, 1 failed in 142.86s. The WAV integration receiver's 8-second lifetime ended before TX EOF after cold imports; lock succeeded but release was not observable. Preserve every signal assertion and separate startup/recording budgets. Previous review's 30-pass run is historical, not this run.
- Phase 2/3 implemented, verification in progress: shared Korean theme, fixed outer tab navigation, radio/analysis/settings pages, state-specific scan controls, source-specific fields. Graph rendering now 10Hz independent of 10ms processing. Background WAV loading cancels pending transmission on release/disconnect.
- Phase 4 implemented, verification in progress: dashboard/lab/settings+log pages, reference spectrum explicitly distinct from receiver-specific data. Dashboard plot is no longer compressed by environment/log controls.
- Phase 5/6 implemented, verification in progress: actual selected receiver measurements/history and setting comparison; isolated localhost FM and BPSK sessions reuse production LiveRadio, ChannelServer, RadioLink and Bpsk. No new UDP protocol fields. FM observation snapshots are bounded and opt-in, never recompute modulation. JSON includes measurements, comparisons, sessions; CSV contains live receiver measurements.
- Fixed LocalDashboard clicked(bool) forwarding with an explicit zero-argument lambda. Added actual button-click regression.
- Targeted unchanged core suite: 15 passed in 29.71s. New regression suite covers observation-on/off bit-identical PCM, genuine lab UDP, clean/noisy BPSK, page sizes, scan controls, source forms, cancellation and cleanup. Results pending.
- Hardware-only checks remain pending: actual mic/speaker intelligibility, several-PC LAN/firewall, physical Windows DPI/manual audio dialogs. Offscreen Qt captures will be identified as such.


### Redesign phase verification

- Phases 2–6 complete on source: radio/server fixed-size tabs, state-driven scan, asynchronous WAV preparation, Korean font fallback, actual receiver education data, isolated FM/BPSK UDP, condition averages and JSON/CSV export.
- Targeted redesign suite: 6 passed in 29.31s. Full suite: 36 passed in 93.99s, no skip. All original DSP/UDP/FМ/scan/interference tests retained. Startup-dependent WAV recording budgets were separated from cold import time; lock, EOF squelch closure, wrong-channel silence and formant-energy assertions are unchanged.
- Four-process GUI capture: A/B/C lock, actual RF, selected-receiver distance/noise records, mean comparison, interference/recovery, isolated FM and clean/noisy BER, JSON/CSV export. All four process exits 0. Screenshots are Qt offscreen, not claims of physical screen validation.
- Found during visual QA: offscreen Qt did not enumerate fonts and rendered glyphs as boxes. Explicitly load installed Windows Malgun Gothic/Segoe UI/Consolas; no font files are redistributed. Re-captured legible Korean pages. PTT styling now preserves a large button and experiment controls scroll only when the viewport is small.
- Phase 7 source integration verified. Refreshed EXE build/startup and final packaging are next. Physical mic/speaker, multi-PC LAN/firewall and physical DPI remain pending.

- Final source regression with verbose progress and 45s stack diagnostics: 36 passed in 167.62s, no skips, no timeout/traceback, exit 0. Longer cold Qt startup (6–10s) is observed. The interrupted diagnostic run is not counted as a success. Final EXE build is now running sequentially after captures, never concurrently with the live suite.


### Release verification (2026-12-03)

- Redesign Phases 1–7 completed for source/local automation and Windows packaging scope. Final suite 36 passed, no skips, exit 0; four independent Qt/UDP processes exit 0; capture script verified all five labs and wrote 14 actual scenario PNGs. DPI 100/125/150 offscreen page-size checks generated six additional PNGs.
- Fresh ChannelServer.exe and RadioClient.exe built successfully. Both passed external-Python-removed offscreen startup/log smoke. PE subsystem=Windows GUI. Source protocol remains v2 with 1014-byte sample packets. Optional PyInstaller hook warnings are recorded in TEST_RESULTS.md; unused 3D features were not added.
- Release outputs: refreshed dist.zip (both onedir runtimes, launchers, manual and reports); RADIO_SIMULATOR_SOURCE.zip (filtered source, docs, screenshots, sanitized test evidence); RELEASE_MANIFEST.json (test summary and EXE hashes). Packaging script enforces current-source timestamps and ZIP/EXE integrity.
- Pending physical checks are unchanged: live microphone PTT and intelligibility by listening, physical speaker devices, multiple actual PCs/LAN/private firewall, real monitor/DPI/audio picker, long-duration clock drift/jitter. Frozen EXE full human-operated A/B/C rehearsal on a separate no-Python PC remains field validation.
- Not implemented in this redesign: ideal BPSK theoretical overlay/Eb/N0 calibration, remote PCM-stage streaming, automatic sweep and long-term asynchronous exporter. These are explicitly distinguished from completed real-data labs.


## Radio layout repair and concise manual (2026-12-03)

- Scope: Radio Client layout only. No changes to network.py, dsp.py, receiver.py, ptt.py or radio_panel.py. Shared server theme unchanged. Original 설명서.txt is preserved byte-for-byte; separate 간편사용설명서.txt added.
- Cause: info panel received the only vertical stretch and the top-level minimum 740x600 prevented fitting a smaller logical desktop. PTT styling also imposed a large height, and duplicate bottom navigation consumed another row.
- Fix: content-sized information panel (Maximum vertical policy), compact radio-only button/tab styling, spare space after the controls, content-aware smaller initial geometry, minimum 520x400. Secondary tab shortcuts share the header. Search history moves to analysis; candidate channel/current state remain on home. Analysis lamps use two rows and settings forms wrap when narrow. Empty errors reserve no extra row.
- Before evidence: native Windows old EXE screenshot and offscreen 620x440 @150% request expanded to 740x600. After supplemental test: requested 620x440 and 520x400 honored; PTT/channel/search controls visible with no overlap in all scan states and tab sizes stable. No server is started; waiting for a response is an expected normal state.
- Native before capture used the Windows computer-use skill. Planned validation: 1366x768 / 1920x1080 viewport budgets at 100/125/150% process scaling, full regression, native Windows EXE resize/tab checks, rebuild and package refresh. Simulated/offscreen scale cases will not be described as physical OS display validation.

- Full layout-repair regression: 43 passed in 214.00s, failures=0/errors=0/skips=0, exit 0. Seven additional no-server viewport cases checked controls in disconnected, waiting, scanning, paused, stepped, resumed, stopped and enlarged states; no overlaps or clipped PTT. Original localhost WAV/scan/lock/interference/recovery passed (B SINR 53.8→0.0→53.8dB). Build is now sequential, after the full suite.


## Title-bar movement regression (2026-12-03)

- Real Windows reproduction: title drag grew the old EXE capture from 722x512 to 722x831 (partially offscreen). Overriding sizeHint alone still grew 722x512 to 722x700; do not count that first attempt as a fix.
- Added GUI-only radio_window.py: track native SC_MOVE/SC_SIZE and WM_MOVING/WM_SIZING; retain the pre-move frame size during WM_WINDOWPOSCHANGING and restore client size at move exit. Explicit resizing, maximization and DPI adjustment remain allowed. Deferred restore uses a widget-owned timer. No DSP/UDP changes.
- Added move policy regressions; full tests and actual rebuilt EXE drag verification pending. Previous interrupted turn's final layout run passed 43 tests in 174.48s; this is historical, not verification of the new native guard.

- Native move guard full regression: 47 passed in 233.83s, skip/failure/error=0, exit 0. A separate 4-case policy check passed in 0.35s. Client-only rebuild started after tests; real title-bar drag is still pending and must not be inferred from offscreen passes.

- Further native checks: QWidget size restoration and an HWND synchronization guard did not eliminate the oversized native capture. Removed those experimental guards instead of shipping extra Win32 complexity. The underlying tab widget still recommended a 1,183px layout. RadioTabs now supplies a bounded preferred/minimum hint; root layout hint measured 414px. Added a layout-hint regression to the existing viewport harness. Native verification of this minimal Qt-only correction is pending.

- Confirmed root cause: despite bounded sizeHint, Qt heightForWidth was 1183px at width520 and 1166px at width720/1000; tabs contributed 1129px. RadioTabs.heightForWidth now reports its viewport minimum (280px), excluding hidden scroll content. Root HFW is 317px at width720, and QLayout.closestAcceptableSize preserves 720x480. The viewport harness now checks this native geometry validation path in every state.
- Minimal Qt-only fix full suite: 43 passed in 213.45s, no failures/skips, exit0. All original RadioPanel method bodies, DSP, UDP, receiver, PTT, common theme and detailed manual match pre-layout versions (AST/hash audit). Final client rebuild/native drag verification pending.


## 제목 표시줄 이동 수정 최종 검증 (2026-12-03)

원인: QTabWidget의 숨겨진 설정/분석 페이지가 heightForWidth에 합산되어, 폭720에서 창 높이1166px(폭520에서는1183px)을 요구했다. sizeHint만 제한해도 Windows 이동의 QLayout.closestAcceptableSize 경로에서는 다시 커졌다.
수정: RadioTabs의 sizeHint/minimumSizeHint/heightForWidth를 viewport 기준으로 정의했다. 실제 콘텐츠 스크롤은 설정 내부에 유지한다. 루트 HFW는317px이고 현재720x480 크기를 Qt가 그대로 허용한다. 효과 없던 Win32 이동 우회 코드는 제거했다.
검증: 전체43개 pytest 통과(213.45초), 실패/skip0. 최종 RadioClient.exe 재빌드 성공. 실제 Windows1920x1080/100%에서 이동 전후722x512 유지, 반복 이동 유지, 수동크기조절711x512, 최대화1920x1032→복원711x512, 설정/분석탭 및 설정화면 이동711x512 유지 확인. PTT/하단 안내가 정상 표시된다.
증거: screenshots/window_move_fix/{before_move.png,after_move.png,verified_home.png,native_results.json}. 다른 실제 모니터/DPI 간 이동은 미검증이다. 서버 미실행/연결끊김은 정상으로 취급했다. DSP/UDP/PTT 기존 메서드와 상세 설명서는 변경하지 않았다.
산출물: dist/RadioClient/RadioClient.exe. 이번 지시에 따라 클라이언트 재빌드와 검수만 수행했으며 기존 dist.zip/소스ZIP은 갱신하지 않았다.
