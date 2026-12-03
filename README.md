# 데이터통신 11팀 · 가상 무전기 시뮬레이터

48 kHz 샘플로 FM 변조·복조, 주파수 검색, 거리 감쇠, AWGN, 간섭을 계산하는 교육용 프로그램입니다. 실제 PC 간 전송은 UDP이며 실제 RF 하드웨어는 사용하지 않습니다. 동일 Radio Client를 A/B/C로 실행합니다.

## 기술
Python 3.12+, NumPy, SciPy, PySide6, PyQtGraph, sounddevice, socket, pytest.

## 소스 실행 (Windows PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m radio_sim.server --gui
```
서버와 각 클라이언트는 별도 터미널에서 실행합니다.
```powershell
.\.venv\Scripts\python -m radio_sim.client --gui --id A
.\.venv\Scripts\python -m radio_sim.client --gui --id B
```
서버에서 '서버 시작', 라디오 설정에서 ID·서버 IP·포트를 지정하고 '연결'을 누릅니다. 같은 PC: 127.0.0.1:47820. LAN: 서버 바인드 0.0.0.0, 각 라디오에는 서버 PC IPv4를 입력하고 개인 네트워크 UDP 47820을 허용합니다.

## 기본 시연
A를 CH2, B를 CH1로 설정합니다. A 설정에서 PCM WAV 또는 합성 테스트 톤을 선택하고 PTT를 누른 채 B에서 '채널 검색'을 누릅니다. CH2 잠금 후 신호 분석에서 파형·스펙트럼·SNR/SINR을 관찰합니다. C를 추가하여 같은 채널 동시 송신, A/B 채널 이동 후 회복을 확인합니다. 교육 실험실은 거리·AWGN·간섭·FM·BPSK BER을 제공합니다. FM 음성 품질과 디지털 BER은 구분합니다.

## 검증 및 빌드
```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m pip install pyinstaller==6.22.3
.\scripts\Build-Exe.ps1
```
EXE는 빌드 후 dist에 생성됩니다. 빌드 결과물과 가상환경은 Git에 포함하지 않습니다. 실행파일 옆 _internal 폴더를 함께 유지하세요.

[간편사용설명서](간편사용설명서.txt) · [상세 설명서](설명서.txt) · [검증 기록](TEST_RESULTS.md) · [역할 분담](CONTRIBUTORS.md).

실제 마이크·스피커 청취, 여러 PC LAN, 물리 DPI 조합은 별도 현장 검증이 필요합니다.
