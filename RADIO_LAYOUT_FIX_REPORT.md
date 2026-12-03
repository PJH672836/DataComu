# Radio Client 레이아웃 수정

2026-12-03. 이번 수정은 화면 배치와 간편 안내에 한정한다. 서버가 꺼진 상태의 연결 끊김·서버 응답 대기는 정상이며, 통신 오류로 판단하거나 네트워크 코드를 변경하지 않았다.

## 원인과 변경

radio_sim/radio_views.py::build_radio에서 정보 패널에만 vertical stretch=1을 주고 창 최소 크기를 740×600으로 제한했다. 작은 논리 화면에서는 요청한 크기보다 창이 커져 하단 조작이 물리 화면 밖으로 나갈 수 있었다. PTT의 과도한 최소 높이와 중복 하단 이동 버튼도 공간을 차지했다.

- 정보 패널은 Maximum 세로 크기 정책과 실제 콘텐츠 sizeHint를 사용한다. 여분 공간은 조작 영역 아래 stretch가 맡는다.
- 주파수 29pt 가독성을 유지하고 상태·신호 세기를 일정한 간격으로 모았다.
- 기본 크기는 가용 화면 안의 최대 720×480, 최소 크기는 520×400이다. 서버의 창·스타일은 변경하지 않는다.
- 라디오에만 버튼/탭의 여백·최소 높이를 조절한다. PTT는 일반 버튼보다 크게 유지한다.
- 신호 분석/설정 이동 버튼은 ID·연결 헤더에 배치한다. 탭으로도 같은 기능에 접근한다.
- 현재 후보 채널과 상태는 기본 화면, 검색 이력은 분석 탭에서 확인한다.
- 분석 표시등은 2행으로 나누고 작은 그래프의 세로축 눈금 수를 줄인다. 설정 양식은 좁으면 행을 감싼다.
- FeedbackLabel은 빈 오류 문구가 화면 아래 한 줄을 차지하지 않도록 한다.
- PTT·채널·검색 조작은 스크롤 영역 밖에 있다. 부가 설정만 기존 스크롤 영역을 사용한다.

## 보존

radio_panel.py, network.py, dsp.py, receiver.py, ptt.py, 공통 panel_style.py와 기존 설명서.txt의 시작/종료 SHA-256을 비교한다. 해당 파일들은 이번 작업에서 수정하지 않았다. FM·UDP·오디오·검색 판정·잠금·측정값 계산은 기존 코드 그대로다.

기존 설명서.txt를 대체하지 않고 37개 비어 있지 않은 줄의 간편사용설명서.txt를 추가했다. 약 A4 1페이지를 목표로 실행/통신/간섭/교육 실험 5종/자주 발생하는 문제만 담았다. 출력 글꼴·여백에 따른 실제 페이지 수를 고정한 문서는 아니다.

## 검증

- 수정 전: Windows의 기존 EXE를 실제로 실행하고 CH2 화면을 캡처했다. 별도 offscreen 요청 620×440은 기존 최소 크기로 인해 실제 740×600이 되었다.
- 수정 후: 620×440과 최소 520×400 요청이 그대로 적용됐다. 정보 패널은 초기 약 112 논리 px이며 상태 문구의 줄바꿈에 따라 콘텐츠 높이만 사용한다.
- tests/test_radio_layout.py: 1366×768/1920×1080 기준 100/125/150%의 가용 client viewport를 계산한 6개와 최소 크기 1개를 별도 프로세스에서 검사한다. 서버 없이 대기·검색·일시정지·단계 이동·재개·중지·확대 상태의 버튼 사각형/겹침과 탭 전환 크기를 검사한다.
- scripts/Check-Radio-Layout.py: 실제 Qt 위젯의 기하와 PNG, 환경 정보를 test_artifacts/ 및 screenshots/layout_fix/에 기록한다.
- 전체 회귀 43개가 214.00초에 통과했다. A/B/C의 WAV·스캔·잠금·간섭·회복도 유지했다. 세로축 눈금 표시 조정 이후의 최종 재검사 결과는 아래에 추가한다.

## 실제 화면과 모의 검사의 구별

현재 Windows 화면 정보는 1920×1080, 가용 1920×1032, DPR=1.0, 96 DPI다. 시스템 해상도와 배율 설정을 변경하지 않았다. computer-use 스킬로 실제 창을 관찰하며 확대·축소·탭 이동을 확인한다.

1366×768 및 125%/150% 조합은 viewport/process scale 모의 검사다. 해당 물리 디스플레이 또는 Windows 시스템 배율을 직접 변경한 검증 완료로 취급하지 않는다. 실제 마이크·스피커와 다중 PC LAN은 이번 레이아웃 수정의 검증 범위가 아니다.

## 산출물

- radio_sim/radio_views.py: 실제 GUI 변경 파일.
- tests/test_radio_layout.py, scripts/Check-Radio-Layout.py: 크기·상태 회귀와 캡처.
- 간편사용설명서.txt: 신규 간편 안내. 기존 상세 안내 보존.
- scripts/Package-Release.py: 배포 ZIP에 간편 안내/이 보고서 포함.
- README.md, GUI_REDESIGN_REPORT.md, PLANS.md, TEST_RESULTS.md: 안내·변경·검증 기록.
- screenshots/layout_fix/before, after: 수정 전후 PNG.
- dist/RadioClient/RadioClient.exe 및 dist.zip: 빌드·검수 후 갱신.

최종 EXE·실제 Windows 창·배포 검증 결과는 완료 후 아래에 기록한다.


## 제목 표시줄 이동 수정 최종 검증 (2026-12-03)

원인: QTabWidget의 숨겨진 설정/분석 페이지가 heightForWidth에 합산되어, 폭720에서 창 높이1166px(폭520에서는1183px)을 요구했다. sizeHint만 제한해도 Windows 이동의 QLayout.closestAcceptableSize 경로에서는 다시 커졌다.
수정: RadioTabs의 sizeHint/minimumSizeHint/heightForWidth를 viewport 기준으로 정의했다. 실제 콘텐츠 스크롤은 설정 내부에 유지한다. 루트 HFW는317px이고 현재720x480 크기를 Qt가 그대로 허용한다. 효과 없던 Win32 이동 우회 코드는 제거했다.
검증: 전체43개 pytest 통과(213.45초), 실패/skip0. 최종 RadioClient.exe 재빌드 성공. 실제 Windows1920x1080/100%에서 이동 전후722x512 유지, 반복 이동 유지, 수동크기조절711x512, 최대화1920x1032→복원711x512, 설정/분석탭 및 설정화면 이동711x512 유지 확인. PTT/하단 안내가 정상 표시된다.
증거: screenshots/window_move_fix/{before_move.png,after_move.png,verified_home.png,native_results.json}. 다른 실제 모니터/DPI 간 이동은 미검증이다. 서버 미실행/연결끊김은 정상으로 취급했다. DSP/UDP/PTT 기존 메서드와 상세 설명서는 변경하지 않았다.
산출물: dist/RadioClient/RadioClient.exe. 이번 지시에 따라 클라이언트 재빌드와 검수만 수행했으며 기존 dist.zip/소스ZIP은 갱신하지 않았다.
