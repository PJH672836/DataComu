# GUI 개편 보고

기준일 2026-12-03. 최종 테스트·빌드 결과는 TEST_RESULTS.md를 참조한다.

## 화면 구성

기존 DETAIL의 창 너비 확장과 ENVIRONMENT/LOG의 그래프 압축을 없애고 고정 외부 창의 탭으로 분리했다.

- Radio Client: 무전기 / 신호 분석 / 설정.
- Channel Server: 통신 대시보드 / 교육 실험실 / 서버 설정 및 로그.

기본 무전기는 채널·가상 주파수·통합 상태·신호 세기·PTT에 집중한다. 검출·잠금·네트워크·간섭 상세는 분석 탭에 있다. 연결·장치·송신 소스·수동 튜닝·스켈치는 설정 탭에 묶었다. 선택 소스와 관계없는 WAV/톤 필드는 숨긴다. 검색 중에는 일시정지/중지, 일시정지 중에는 재개/다음 검색 채널/중지를 표시한다. PTT는 누르는 동안 송신한다.

서버 대시보드의 기준 스펙트럼과 실험실의 수신기별 스펙트럼은 측정 지점을 명시한다. 상세 진단 표와 로그는 서버 설정 탭에서 접근한다. CLEAN/RESET, WEAK SIGNAL, NOISY는 실험실 선택기로 유지한다. 간섭·회복을 위한 PTT/튜닝은 실제 라디오에서 조작한다.

## 변경 파일과 핵심 코드

- radio_sim/radio_views.py::build_radio: 한국어 무전기·분석·설정 페이지.
- radio_sim/radio_panel.py::tick, update_scan_display, render_analysis: 상태 기반 검색, 실측 표시, 10Hz 분석 갱신.
- radio_sim/radio_panel.py::press, finish_wav_load, cancel_wav_load: WAV 준비 작업 스레드. PTT 해제·연결 해제·종료 이후 완료된 로드가 송신을 시작하지 않는다. 기존 WavSource의 정규화·리샘플링은 보존했다.
- radio_sim/panel_style.py: 한국어 글꼴, 탭·버튼 여백, 공통 다크 테마와 상태색.
- radio_sim/server_views.py::build_server: 고정 대시보드/실험실/설정·로그.
- radio_sim/server_panel.py::tick: 10ms DSP/UDP와 표시 주기 분리. 기준 그래프는 대시보드가 보일 때만 갱신한다.
- radio_sim/education_panel.py::EducationPanel: 주제별 실측·설명·조건 비교·저장·독립 시험.
- radio_sim/experiments.py::ExperimentRecords, LabSession: 제한된 실측 이력과 실제 localhost FM/BPSK.
- radio_sim/ptt.py::LiveRadio.tick: opt-in 최신 단계 관측. 변조·복조를 다시 계산하지 않는다.
- radio_sim/network.py::ChannelServer.tick: 선택 수신기 하나의 실제 composite 참조 보관. UDP 프로토콜은 변경하지 않는다.
- radio_sim/dashboard.py::LocalDashboard.__init__: SCAN의 clicked(bool)을 무인자 lambda로 감싸 dwell=0 문제 수정.

## 보존한 통신 기능

서버/클라이언트 독립 실행, A/B/C 동일 프로그램, v2 UDP/1014-byte 샘플 패킷, 48kHz/480샘플, 4/10/16kHz 채널, FM 위상 연속성, 수신 튜너/검출/잠금/스켈치, 거리/AWGN/실제 파형 간섭, 마이크/WAV/톤, 스피커, CLI 기록과 BPSK를 유지한다.

연결 중 ID/서버/출력 설정 잠금 및 송신 중 주파수·소스 조작 제한을 유지했다. 그래프 정지는 UDP 정지가 아니다. 측정 기준이 맞지 않거나 신호가 없으면 측정 불가를 표시한다.

## 검증과 제한

tests/test_redesign.py는 관측 on/off 동일 PCM, 실제 UDP FM/BER, LocalDashboard 실제 클릭, 페이지 크기, 소스 양식, 검색 상태, WAV 취소와 자원 해제를 검사한다. tests/test_panels.py와 test_rehearsal.py의 영문 버튼 경로는 실제 한국어 버튼/탭에 맞췄고 신호·품질 판정은 유지했다.

screenshots/before는 이전 검수 자료다. screenshots/after는 이번 실제 실행 캡처다. 오프스크린/물리 화면/실제 오디오/다중 PC 검증은 TEST_RESULTS.md에서 구분한다.

WAV는 기존 전체 파일 정규화·리샘플링을 유지하므로 큰 파일의 메모리 사용은 남아 있다. 작업 스레드가 이미 로드를 시작한 경우 PTT 해제는 송신 시작을 취소하며 파일 계산 자체를 강제 중단하지 않는다. Qt/UDP 타이머는 파일 준비를 기다리지 않는다.


## 후속 레이아웃 수정 (2026-12-03)

무전기 정보 패널의 세로 stretch와 740×600 최소 크기를 제거했다. 정보 패널은 내용 높이에 맞추고 남는 공간은 PTT 아래로 이동한다. 기본 창은 720×480 이내에서 가용 화면에 맞추며 최소 크기는 520×400이다. 라디오에만 compact 버튼/탭 스타일을 적용했고 서버의 공통 테마·크기는 바꾸지 않았다. 중복 탭 이동 버튼은 ID/연결 헤더에, 검색 이력은 신호 분석에 배치했다. PTT/채널/검색은 스크롤 밖에 유지한다. 상세 내용과 실제/모의 검증 구분은 RADIO_LAYOUT_FIX_REPORT.md를 참조한다.
