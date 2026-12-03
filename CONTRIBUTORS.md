# 팀원과 담당 기능

아래는 팀에서 제공한 역할 분담을 현재 모듈에 대응시킨 내용입니다. 파일별 단독 작성이나 과거 개별 작성 이력을 입증하는 자료는 아닙니다. 여러 기능이 섞인 파일은 공동 영역입니다.

| 팀원 | 담당 | 현재 코드 위치 |
|---|---|---|
| 윤성현 | 전체 구조, 서버·클라이언트 통합, UDP, 테스트·일정 관리 | config.py, wire.py, network.py, server.py, client.py, local.py, ptt.py, tests/, PLANS.md |
| 김동현 | 송신 신호 처리, FM 변조, 거리 감쇠 | audio.py VoiceFilter/WavSource, dsp.py FMModulator/path_gain, live_audio.py LiveMicrophone |
| 박준현 | 잡음, 수신·복조, 간섭, SNR·SINR·BER, 실험·발표 | dsp.py awgn/FMDemodulator, receiver.py, medium.py, environment.py, digital.py, experiments.py |
| 김지원 | GUI, Waveform·Spectrum 시각화 | dsp.py spectrum, panel_style.py, dashboard.py, radio_panel.py, radio_views.py, server_panel.py, server_views.py, education_panel.py |

소스 파일 경로는 radio_sim/ 기준입니다. 공통 필터·오디오 출력·통합 경로 등은 기능 경계가 겹칩니다. 역할 표의 일정 관리·발표는 사용자 제공 분담이며 코드로 수행 여부를 검증한 것은 아닙니다.

Git Author는 위 기능 담당 팀원 이름으로 구분합니다. 팀원별 확인된 이메일이 없어 Author 이메일은 비워 두었습니다. 이름만으로 GitHub 개인 계정 기여도에 연결되지는 않습니다. Committer는 실행 계정 6line178-del <6line178@gmail.com>입니다. Author Date는 단계 정리 기준일이며 실제 개발일이 확인된 것은 아닙니다. Committer Date는 실제 커밋 생성 시각입니다.
