# 교육 기능과 측정 기준

## 공통 흐름

교육 실험실에서 주제를 선택하면 목표 → 변수 조절 → 실제 측정 → 설명을 표시한다. 긴 수식은 펼쳐서 본다. 실험 1~3은 연결된 실제 라디오, 실험 4~5는 별도 localhost UDP 세션이다. 일반 A/B/C를 원격 제어하지 않는다.

서버 기준 스펙트럼은 거리 감쇠 미적용 합성이다. 수신기별 측정은 해당 링크의 composite에 기반한다. 전력은 상대 선형값이며 dBm 보정값이 아니다.

## 1. 거리와 감쇠

목표: 거리 증가 → 신호 감쇠 → SNR 감소.
조작: 송신/수신 ID, 가상 거리, 선택 링크 적용. 방향성 링크만 변경한다.
계산: dsp.path_gain, PL=20log10(max(d,1)), g=10^(−PL/20). d0=1, n=2, PL0=0. 1→10이면 전력 1/100.
관측: environment.measure의 수신 대역 신호/잡음/간섭, SNR/SINR 시간 이력.
이론 PL과 실측 전력을 구별한다. 정확한 거리 실험은 단일 송신원으로 수행한다.

## 2. AWGN과 SNR

목표: 전체 잡음 설정 변화가 수신 스펙트럼과 SNR에 미치는 영향.
Medium.render에서 w~N(0,10^(L/10)). 거리와 잡음 분산은 독립이다.
수신 composite의 dsp.spectrum, fc±2kHz의 band_power를 사용한다.
SNR=10log10(Psignal/Pnoise). 전체 샘플 분산 설정과 수신 대역의 순간 잡음 전력은 다르다.
사람 음성 원본/복원 시간 정렬 비교는 미구현이다.

## 3. 동일 채널 간섭

A 단독 조건을 저장하고 C도 같은 채널에서 PTT로 송신한다. 실제 RF 파형과 성분 전력을 비교한다.
Medium.render는 y=Σgᵢxᵢ+w를 계산한다.
desired=max(대역 내 성분 전력), interference=나머지 합.
SINR=10log10(Pdesired/(Pinterference+Pnoise)).
특정 A의 품질이라고 고정 해석하지 않는다. 강한 에너지로 lock이 유지되어도 복조 품질은 악화될 수 있다. 간섭 제거 또는 A/B 채널 변경을 직접 실행한다.

## 4. FM 단계 관측

LabSession('FM')은 실제 ChannelServer/RadioLink/LiveRadio를 사용한다. 700Hz 합성 톤, Fs=48000, N=480, fc=10000, Δf=500Hz.
입력 → VoiceFilter(75Hz highpass, 1500Hz lowpass) → FM → 채널 후 UDP RF → 복조 PCM을 선택해 본다.
fᵢ=fc+Δf·clip(m), φ=φprev+Σ2πfᵢ/Fs, x=cosφ.
복조는 복소 하향변환/필터 후 arg(z[n]conj(z[n−1]))·Fs/(2πΔf).
LiveRadio.observing이 실제 반환값의 최신 블록만 복사한다. 변조/복조 재호출은 없다. 그래프는 5Hz다.
필터·UDP 지연 때문에 단계별 최신 블록은 시간 정렬된 비교가 아니다. 원격 마이크/WAV 전 단계 스트리밍은 미구현이며 일반 통신 기능은 그대로다.

## 5. 디지털 BER

LabSession('BPSK')은 기존 Bpsk/BitStats를 실제 localhost UDP와 Medium에 연결한다.
24샘플/심볼, pilot 8bit + payload 12bit, 진폭 0.6, 2000 symbol/s. 파일럿 위상 추정 후 심볼 평균으로 복호한다.
화면: 원본/최신 수신 비트열, 비교·오류 bit, BER 이력, 미동기 프레임, UDP 누락/순서 이상.
BER=오류 payload bit / 동기화 성공 payload bit. 미동기·유실은 분모에서 제외하며 따로 센다. 비교 bit가 0이면 측정 불가다.
10초 또는 중지까지 실행한다. 잡음 변경 시 현재 시험을 종료하므로 새 조건으로 재시작한다. 완료 시험 최대 50개를 JSON에 저장한다.
이상적 coherent BPSK 이론곡선/Eb/N0 교정은 미구현이다. 현재 수신기의 조건과 다르므로 일치를 주장하지 않는다. FM 음성 왜곡을 BER로 부르지 않는다.

## 조건 비교와 저장

ExperimentRecords는 실험실이 보일 때 5Hz로 유효 측정만 최대 3000행 보관한다. 수신 ID/주파수/상태 보고가 맞지 않거나 송신 중·신호 없음이면 측정 불가다.

기록: UTC 시각, 경과시간, 주제, 송수신 ID, 주파수, 링크 거리, 전체 잡음 설정, 대역 전력, SNR/SINR, 최강 성분 정책, 활성 송신 ID.
현재 조건 평균은 동일 주제·ID·채널·거리·잡음·활성 TX의 최근 최대 25표본/5초를 사용한다. 표본 수와 수집기간을 남기며 dB의 산술 평균이다. 화면은 최근 두 조건, 저장은 최대 10조건이다.

JSON: 실측·조건 비교·독립 시험.
CSV: 연결 무전기 실측 이력만.
장시간 녹음·자동 sweep·이론 BER overlay·자동 보고서 생성은 미구현이다.
