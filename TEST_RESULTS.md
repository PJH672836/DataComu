# GUI·교육 기능 검증

검증일: 2026-12-03. 원시 결과는 test_artifacts/에 보관한다.

## 자동 검증

실행 명령:

~~~powershell
.\.venv\Scripts\python -m pytest -q -s --junitxml=test_artifacts/redesign-tests.xml
.\.venv\Scripts\python scripts/Capture-Redesign.py
$env:QT_QPA_PLATFORM='offscreen'
$env:QT_SCALE_FACTOR='1.25'
.\.venv\Scripts\python scripts/Check-Layout.py
.\.venv\Scripts\python -m pip check
~~~

- 개편 전 기준: 29 passed / 1 failed (142.86초). 초기 WAV 통합 시험은 cold import 뒤 수신 제한시간이 송신 EOF보다 먼저 끝나 lock 후 squelch closure를 관찰하지 못했다.
- 중간 핵심 DSP/환경/간섭/수신/디지털: 15 passed (29.71초).
- 개편 전체: 36 passed (93.99초), skip 0. 마지막 재실행 결과는 아래 확정 결과에 기록한다.
- 새 회귀 6개: 실제 UDP FM/BER, 수신 전력 기록·저장, 관측 on/off PCM 동일성, GUI 실제 버튼·페이지·취소·자원 해제.
- pip check: No broken requirements found.
- Capture-Redesign: 서버/A/B/C 네 OS 프로세스, 실제 localhost UDP, 실제 Qt 위젯 14개 캡처, 종료코드 모두 0. 그림을 합성하지 않았다.
- Qt 배율 100/125/150%: 라디오 800×650, 서버 960×650 논리 크기의 모든 탭 전환에서 창 크기 유지. 오프스크린 렌더 검사이며 실제 Windows 화면 배율을 바꿔 사람이 검수한 것은 아니다.

## 실제 검증한 시나리오

1. 서버 실행, A/B의 독립 실행·UDP 연결.
2. A CH2 톤/WAV PTT. B CH1에서 수신 없음/정확한 무음.
3. 실제 검색 시작·일시정지·단계 이동·재개·중지, 에너지 검출·CH2 잠금·PCM 복원.
4. C도 다른 채널에서 검색하여 CH2를 수신.
5. A/C 동시 송신으로 실제 RF 합성, B SINR 및 복원 톤 대역 비율 하락.
6. C를 CH2에 둔 채 A/B CH3 이동 후 복원 품질 회복.
7. 화면 정지 중에도 UDP·수신 상태와 회복이 진행되고 그래프는 고정, 재개 시 최신 FFT 표시.
8. 방향성 거리 A→B 1→10: 신호 전력 약 0.5→0.005, 잡음 분산 설정 유지, SNR 감소.
9. AWGN -50→-35dB: 실제 측정 잡음 상승, 신호 전력 유지, SNR 감소.
10. 실험실 유효 측정 기록, 동일 조건 평균 비교, JSON/CSV 저장.
11. 독립 FM: 실제 LiveRadio 처리 단계와 UDP 수신/복조 관측.
12. 독립 BPSK: clean BER 0, 높은 실제 AWGN에서 오류 및 미동기 발생, payload 분모·UDP 이상 별도 집계.
13. 통신 연결 해제/재연결/종료, 준비 중 WAV 취소, 준비가 이미 시작된 뒤 완료되더라도 PTT를 놓은 후 송신하지 않음.
14. 거리 설정 변경 후 이전 표본을 새 조건으로 저장하지 않음, 서버 중지 시 실험실의 오래된 측정값 제거.

gui-scenario.json에 실제 순간 수치와 상태가 있다. 깨끗한 톤의 대역 비율·RMS는 합성 PCM 수치이며 사람이 음성을 이해했다는 근거가 아니다. 잡음 순간값은 실행과 캡처 시점마다 달라진다.

## 수정된 문제와 원인

- LocalDashboard의 clicked(False) → Receiver.scan 첫 인자 전달로 dwell=0. 무인자 lambda 연결로 수정하고 실제 클릭 후 CH2 잠금 회귀를 추가했다.
- DETAIL/ENVIRONMENT/LOG에 따른 창·그래프 압축. 고정 탭으로 분리했다.
- 검색 상태와 노출 버튼 불일치. 실제 scanning/paused/locked 상태를 기준으로 필요한 버튼만 표시한다.
- 소스와 무관한 WAV/톤 입력칸. 선택 모드에 따라 행을 숨긴다.
- GUI thread에서 WAV 전체 읽기/리샘플링. 작업 스레드로 옮기고 PTT 해제·연결 해제 시 늦은 송신 시작을 방지한다. 파일 전체 메모리 로드는 유지한다.
- 오프스크린 Qt의 글꼴 미열거. 설치된 Windows 글꼴을 Qt에 등록했다. 폰트는 재배포하지 않는다.
- 신호가 없거나 연결이 끊어진 뒤 이전 수치가 남는 문제. 측정 기준 검사와 그래프/값 초기화, 측정 불가 표시로 보완했다.
- WAV 통합 시험의 cold import/기록 수명 혼용. 서버 45초/수신 18초 예산과 송신 프로세스 완료 검사를 적용했다. lock·EOF 해제·오주파수 무음·실제 formant 전력 기준은 낮추지 않았다. skip 처리는 없다.

## 구현 제한과 미검증

자동 검증 완료와 다음 항목은 구별한다.

- 로컬 GUI 수동 확인 필요: 실제 Windows 모니터에서 제목줄·작업표시줄·여러 해상도·배율, 마우스/키보드와 장치 선택 대화상자.
- 실제 마이크/스피커 확인 필요: 장치별 48kHz 호환성, PTT 음성 청취·명료도, 지연·하울링.
- 실제 다중 PC LAN 확인 필요: 방화벽·게스트 Wi-Fi·여러 오디오 clock·장시간 jitter/drift.
- EXE 배포본의 전체 사람 시연 및 Python이 없는 별도 Windows PC 설치 확인은 현장 검수 대상이다.
- coherent BPSK 이론곡선, Eb/N0 교정, 마이크/WAV 전 단계의 원격 관측, 자동 sweep은 미구현이다.
- 3000행으로 기록 크기를 제한했지만 JSON/CSV 저장은 GUI thread의 사용자 요청 작업이다. 초장시간 기록용 비동기 exporter는 없다.

## Windows 빌드·확정 결과

전체 최종 재실행: 36 passed, 167.62초, failures=0, errors=0, skipped=0, process exit=0. 명령은 -vv -s -o faulthandler_timeout=45로 진행 위치와 스택을 기록했다. timeout/Traceback/Fatal 출력은 없었다. 한 차례 진행 표시가 멈춘 재실행은 중단 후 이 진단 설정으로 다시 수행했으며 중단된 실행을 통과로 집계하지 않았다.

Windows x64 onedir/windowed 두 EXE를 scripts/Build-Exe.ps1로 clean build했다. scripts/Test-Exe.ps1은 외부 Python/PYTHONPATH를 제거한 임시 작업 폴더에서 두 GUI의 시작과 PID별 application log 생성을 확인했다. 두 EXE의 PE subsystem=2 (Windows GUI)도 검사했다. 빌드/시작 검사 process exit=0.

PyInstaller는 사용하지 않는 선택 기능 pyqtgraph.opengl/OpenGL, pycparser의 사전 생성 표, scipy.special._cdflib에 대한 hook 경고를 냈다. 프로젝트가 해당 모듈을 직접 import하지 않으며 현재 2D GUI·DSP의 소스 시험과 EXE 시작 검사는 통과했다. 경고를 숨기거나 무관한 패키지를 설치하지 않았다. EXE 전체 PTT/장치/LAN 사람 시연을 완료한 의미는 아니다.

산출물은 dist/ChannelServer/ChannelServer.exe, dist/RadioClient/RadioClient.exe, 무설치 dist.zip, RADIO_SIMULATOR_SOURCE.zip이다. Package-Release.py는 최신 소스보다 오래된 바이너리를 거부하고 두 ZIP의 testzip/실행파일 SHA-256을 검사한다. ZIP에는 서버와 클라이언트 각각의 _internal 런타임을 포함한다. 소스 ZIP은 .venv/build/dist/cache, EXE, WAV, 기존 ZIP, DOCX를 제외하고 테스트 로그의 사용자 경로·hostname을 일반 표기로 치환한다.

서버 로그의 LABTX/LABRX는 독립 localhost 교육 세션의 endpoint다. 일반 대시보드의 A/B/C 등록 목록과 별개다.

### 최종 캡처 시점의 실제 측정 예

- B SINR: clean 53.33 dB → A/C overlap 0.001 dB → CH3 recovery 54.57 dB.
- 복원 톤 대역 비율: 0.9997 → 0.8733 → 0.9590. 전환 구간의 누적 PCM 때문에 순간 파형과 값이 다를 수 있다.
- 거리 10의 실제 signal power: 0.005000.
- 별도 UDP BPSK clean BER=0.0; noisy BER=0.09496 (49/516 bit), 미동기 23 프레임. 특정 난수 실험의 결과이며 항상 같은 수치로 고정하지 않는다.


## 제목 표시줄 이동 수정 최종 검증 (2026-12-03)

원인: QTabWidget의 숨겨진 설정/분석 페이지가 heightForWidth에 합산되어, 폭720에서 창 높이1166px(폭520에서는1183px)을 요구했다. sizeHint만 제한해도 Windows 이동의 QLayout.closestAcceptableSize 경로에서는 다시 커졌다.
수정: RadioTabs의 sizeHint/minimumSizeHint/heightForWidth를 viewport 기준으로 정의했다. 실제 콘텐츠 스크롤은 설정 내부에 유지한다. 루트 HFW는317px이고 현재720x480 크기를 Qt가 그대로 허용한다. 효과 없던 Win32 이동 우회 코드는 제거했다.
검증: 전체43개 pytest 통과(213.45초), 실패/skip0. 최종 RadioClient.exe 재빌드 성공. 실제 Windows1920x1080/100%에서 이동 전후722x512 유지, 반복 이동 유지, 수동크기조절711x512, 최대화1920x1032→복원711x512, 설정/분석탭 및 설정화면 이동711x512 유지 확인. PTT/하단 안내가 정상 표시된다.
증거: screenshots/window_move_fix/{before_move.png,after_move.png,verified_home.png,native_results.json}. 다른 실제 모니터/DPI 간 이동은 미검증이다. 서버 미실행/연결끊김은 정상으로 취급했다. DSP/UDP/PTT 기존 메서드와 상세 설명서는 변경하지 않았다.
산출물: dist/RadioClient/RadioClient.exe. 이번 지시에 따라 클라이언트 재빌드와 검수만 수행했으며 기존 dist.zip/소스ZIP은 갱신하지 않았다.
