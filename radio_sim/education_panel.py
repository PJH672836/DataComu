"""Five focused experiments, using measured receiver data or isolated UDP labs."""
from datetime import datetime, timezone
import json
import time

import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtWidgets as W

from .config import BLOCK_SECONDS, FM_DEVIATION, SAMPLE_RATE
from .digital import PAYLOAD
from .dsp import spectrum
from .experiments import ExperimentRecords, LabSession

TOPICS = [
    ('거리와 신호 감쇠', '거리만 변경하고 신호 전력과 SNR을 비교합니다. 거리 증가는 잡음을 만들지 않고 신호를 감쇠합니다.',
     'PL(d)=20 log10(max(d,1)), g=10^(−PL/20). 가상 기준거리 1, 지수 n=2. 거리 1→10에서 신호 전력은 1/100이 됩니다. 설정 링크의 손실 이론값과 수신 대역의 실측 전력은 별개입니다.'),
    ('AWGN과 SNR', '잡음 설정을 바꾸고 선택 수신기의 실제 스펙트럼과 SNR을 관찰합니다.',
     '잡음 설정 L dB → 전체 샘플 분산 σ²=10^(L/10). 수신 대역 잡음은 Hann FFT bin 전력 합입니다. SNR=10 log10(Psignal/Pnoise). 같은 분산에서도 순간 측정값은 달라집니다.'),
    ('동시 송신 간섭과 SINR', 'A 단독 송신 조건을 저장한 뒤 C도 같은 채널에서 송신하세요. 실제 합성 파형과 SINR을 비교합니다.',
     'y=Σgᵢxᵢ+w. desired는 수신 대역에서 가장 강한 성분이며 특정 ID A에 고정되지 않습니다. SINR=10 log10(Pdesired/(Pinterference+Pnoise)). SNR이 높아도 간섭으로 SINR과 복조 품질은 낮아질 수 있습니다.'),
    ('FM 변조·복조', '독립 localhost UDP 실험을 시작하고 입력→전처리→FM→수신→복조 단계를 선택해 관측합니다.',
     '실제 LiveRadio 경로의 계산 결과를 한 번만 관측합니다. fᵢ=fc+Δf·m, φ=Σ2πfᵢ/Fs, x=cos φ. 수신은 복소 하향변환과 위상차 복조를 사용합니다. 각 그래프는 최신 10ms 블록이며 필터·UDP 지연으로 서로 시간 정렬된 비교가 아닙니다.'),
    ('BPSK 디지털 BER', '독립 localhost UDP로 알려진 비트열을 보내고 복구 비트와 비교합니다. 잡음을 높여 시험을 다시 실행하세요.',
     '24샘플/심볼, 파일럿 8비트+payload 12비트. BER=오류 비트/동기화 성공 payload 비트. 미동기 프레임과 UDP 유실은 별도 집계합니다. 파일럿 위상 추정 수신기이므로 이상적 coherent BPSK 이론곡선과 동일하다고 가정하지 않습니다. FM 음성 왜곡은 BER이 아닙니다.'),
]
STAGES = [('입력 PCM', 'input'), ('전처리 PCM', 'filtered'), ('송신 FM RF', 'tx_rf'),
          ('채널 후 수신 RF', 'rx_rf'), ('복조 PCM', 'recovered')]


class EducationPanel(W.QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.records = ExperimentRecords()
        self.comparisons = []
        self.session = None
        self.session_history = []
        self.session_results = []
        self.frame = 0
        layout = W.QHBoxLayout(self)
        left = W.QWidget()
        left.setMaximumWidth(285)
        controls = W.QVBoxLayout(left)
        controls.setContentsMargins(0, 0, 10, 0)
        self.topic = W.QComboBox()
        self.topic.addItems([f'{i+1}. {t[0]}' for i,t in enumerate(TOPICS)])
        controls.addWidget(self.topic)
        self.goal = W.QLabel()
        self.goal.setWordWrap(True)
        controls.addWidget(self.goal)
        self.live_controls = W.QGroupBox('연결된 무전기 · 실제 환경')
        live = W.QFormLayout(self.live_controls)
        live.addRow('송신 ID', owner.tx_options)
        live.addRow('수신 ID', owner.rx_options)
        self.distance_row = W.QWidget()
        dr = W.QVBoxLayout(self.distance_row)
        dr.setContentsMargins(0, 0, 0, 0)
        dr.addWidget(owner.distance)
        dr.addWidget(owner.apply_distance)
        dr.addWidget(owner.path_info)
        live.addRow('가상 거리', self.distance_row)
        self.noise_row = W.QWidget()
        nr = W.QVBoxLayout(self.noise_row)
        nr.setContentsMargins(0, 0, 0, 0)
        nr.addWidget(owner.noise)
        live.addRow('전체 잡음 설정', self.noise_row)
        self.presets = W.QComboBox()
        for title, mode in [('프리셋 선택', ''), ('정상 통신 · CLEAN', 'CLEAN'), ('원거리 · WEAK SIGNAL', 'WEAK SIGNAL'), ('강한 잡음 · NOISY', 'NOISY'), ('조건 초기화 · RESET', 'RESET')]:
            self.presets.addItem(title, mode)
        self.presets.activated.connect(self.apply_preset)
        live.addRow(self.presets)
        self.preset_note = W.QLabel('프리셋은 거리·잡음만 변경합니다. C 송신과 채널 이동은 각 무전기에서 직접 조작합니다.')
        self.preset_note.setWordWrap(True)
        live.addRow(self.preset_note)
        controls.addWidget(self.live_controls)
        self.lab_controls = W.QGroupBox('독립 UDP 실험 · 본 통신과 분리')
        form = W.QFormLayout(self.lab_controls)
        form.setRowWrapPolicy(W.QFormLayout.RowWrapPolicy.WrapAllRows)
        self.lab_noise = W.QDoubleSpinBox()
        self.lab_noise.setRange(-100, 6)
        self.lab_noise.setValue(-50)
        self.lab_noise.setSuffix(' dB')
        self.lab_noise.valueChanged.connect(self.set_lab_noise)
        form.addRow('전체 잡음 분산 설정', self.lab_noise)
        self.start_button = W.QPushButton('실험 시작 · 10초')
        self.start_button.clicked.connect(self.start_session)
        self.stop_button = W.QPushButton('실험 중지')
        self.stop_button.clicked.connect(self.stop_session)
        form.addRow(self.start_button)
        form.addRow(self.stop_button)
        self.stage = W.QComboBox()
        self.stage.addItems([s[0] for s in STAGES])
        form.addRow('FM 관측 단계', self.stage)
        self.stage_label = form.labelForField(self.stage)
        controls.addWidget(self.lab_controls)
        self.capture_button = W.QPushButton('현재 조건 평균 저장')
        self.capture_button.clicked.connect(self.capture_condition)
        controls.addWidget(self.capture_button)
        reset = W.QPushButton('기록 초기화')
        reset.clicked.connect(self.reset_records)
        controls.addWidget(reset)
        save = W.QPushButton('결과 저장 · JSON / CSV')
        save.clicked.connect(self.save_dialog)
        controls.addWidget(save)
        controls.addStretch()
        sidebar = W.QScrollArea()
        sidebar.setWidgetResizable(True)
        sidebar.setMaximumWidth(300)
        sidebar.setFrameShape(W.QFrame.Shape.NoFrame)
        sidebar.setWidget(left)
        layout.addWidget(sidebar)
        right = W.QVBoxLayout()
        self.values = W.QLabel('수신 데이터 없음 · 측정 불가')
        self.values.setWordWrap(True)
        right.addWidget(self.values)
        self.graph = pg.PlotWidget()
        self.graph.setBackground('#0c141b')
        self.graph.showGrid(x=True,y=True,alpha=.15)
        self.trace = self.graph.plot(pen=pg.mkPen('#53cdf2',width=2))
        self.second = self.graph.plot(pen=pg.mkPen('#ffab45',width=2))
        right.addWidget(self.graph, 2)
        self.detail_graph = pg.PlotWidget()
        self.detail_graph.setBackground('#0c141b')
        self.detail_trace = self.detail_graph.plot(pen=pg.mkPen('#72dfab',width=1.5))
        right.addWidget(self.detail_graph, 1)
        self.comparison = W.QLabel('조건을 저장하면 최근 동일 조건의 평균을 비교합니다.')
        self.comparison.setWordWrap(True)
        right.addWidget(self.comparison)
        self.theory_button = W.QPushButton('원리와 수식 펼치기')
        self.theory_button.setCheckable(True)
        self.theory = W.QLabel()
        self.theory.setWordWrap(True)
        self.theory.setMaximumHeight(130)
        self.theory.hide()
        self.theory_button.toggled.connect(self.theory.setVisible)
        right.addWidget(self.theory_button)
        right.addWidget(self.theory)
        layout.addLayout(right,1)
        self.topic.currentIndexChanged.connect(self.change_topic)
        self.timer = QtCore.QTimer(self)
        self.timer.setTimerType(QtCore.Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick_session)
        self.change_topic(0)

    def change_topic(self, index):
        self.stop_session()
        self.goal.setText(TOPICS[index][1])
        self.theory.setText(TOPICS[index][2])
        self.live_controls.setVisible(index < 3)
        self.lab_controls.setVisible(index >= 3)
        self.distance_row.setVisible(index == 0)
        self.noise_row.setVisible(index in (0,1,2))
        # Form labels follow their fields, avoiding empty labels in other experiments.
        form = self.live_controls.layout()
        form.setRowVisible(self.distance_row, index == 0)
        self.stage.setVisible(index == 3)
        self.stage_label.setVisible(index == 3)
        self.capture_button.setEnabled(index < 3)
        self.values.setText('실험을 시작하세요.' if index >= 3 else '선택 수신기에 신호가 도착하면 측정합니다.')
        self.comparison.setText('각 단계는 최신 블록입니다. 시간 정렬된 비교가 아닙니다.' if index == 3
                                else '현재 주제의 조건을 저장해 비교하세요.' if index < 3
                                else '잡음 조건별 시험을 시작하고 결과를 저장하세요.')
        self.trace.clear()
        self.second.clear()
        self.detail_trace.clear()
        self.detail_trace.setSymbol(None)
        self.graph.enableAutoRange()
        self.detail_graph.enableAutoRange()
        self.graph.setTitle(['수신 대역 SNR / SINR · 시간 이력', '수신기별 스펙트럼 · 실제 채널 후 샘플', '실제 수신 RF 합성 파형', '실제 FM 처리 단계 · 최신 블록', '실험 BER · 동기화 성공 payload 기준'][index])
        self.graph.setLabel('bottom', '시간', units='s' if index in (0,4) else 'Hz' if index == 1 else 'ms')
        self.graph.setLabel('left', '전력비' if index == 0 else '전력' if index == 1 else 'BER' if index == 4 else '진폭', units='dB' if index == 0 else 'dB/bin' if index == 1 else '')
        self.detail_graph.setTitle('신호 / 잡음 / 간섭 전력 (선형)' if index < 3 else '수신 복조 PCM' if index == 3 else '최신 프레임 · 원본(청록) / 수신(초록)')
        self.detail_graph.setLabel('bottom', '성분 번호 0=신호 1=잡음 2=간섭' if index < 3 else '시간' if index == 3 else 'payload 비트 위치', units='ms' if index == 3 else '')
        self.detail_graph.setLabel('left','선형 전력' if index < 3 else '진폭' if index == 3 else '비트')

    def apply_preset(self, index):
        mode = self.presets.itemData(index)
        if mode:
            self.owner.presentation_preset(mode)

    def set_lab_noise(self, db):
        if self.session is not None and self.session.finished is None:
            # Keep each BER result at a single noise condition; restart for comparisons.
            self.stop_session()
            self.values.setText('잡음 조건이 바뀌었습니다. 새 조건에서 실험을 시작하세요.')

    def start_session(self):
        self.stop_session()
        try:
            self.session = LabSession('FM' if self.topic.currentIndex()==3 else 'BPSK', self.lab_noise.value())
        except (OSError, ValueError) as exc:
            self.values.setText(f'실험 시작 오류: {exc}')
            return
        self.session_history = []
        self.trace.clear()
        self.second.clear()
        self.start_button.setEnabled(False)
        self.timer.start(round(BLOCK_SECONDS*1000))

    def stop_session(self):
        if not hasattr(self,'timer'):
            return
        self.timer.stop()
        if self.session is not None and self.session.finished is None:
            result = self.session.result()
            self.session.close()
            self.session_results = [*self.session_results[-49:], result]
        self.start_button.setEnabled(True)

    def tick_session(self):
        try:
            self.session.tick(time.monotonic())
        except (OSError, ValueError) as exc:
            self.stop_session()
            self.values.setText(f'실험 오류: {exc}')
            return
        self.frame += 1
        if self.frame % 20 == 0:
            self.render_session()
        if time.monotonic() - self.session.started >= 10:
            self.render_session()
            self.stop_session()

    def render_session(self):
        session = self.session
        elapsed = time.monotonic()-session.started
        if session.mode == 'FM':
            key = STAGES[self.stage.currentIndex()][1]
            samples = (session.sender.observation if key in ('input','filtered','tx_rf') else session.listener.observation).get(key)
            if samples is not None:
                self.trace.setData(np.arange(len(samples))*1000/SAMPLE_RATE,samples)
            recovered = session.listener.observation.get('recovered')
            if recovered is not None:
                self.detail_trace.setData(np.arange(len(recovered))*1000/SAMPLE_RATE,recovered)
            self.values.setText(f'독립 localhost UDP · 700 Hz 합성 톤 · {elapsed:.1f}초\nFs={SAMPLE_RATE} Hz · fc=10000 Hz · Δf={FM_DEVIATION} Hz · 480샘플/블록\n수신 잠금: {"성공" if session.listener.receiver.locked else "대기"} · 관측 단계: {self.stage.currentText()}')
        else:
            result = session.result()
            ber = result['ber']
            if ber is not None:
                self.session_history.append((elapsed,ber))
                history=np.asarray(self.session_history)
                self.trace.setData(history[:,0], history[:,1])
            bits = session.last_bits
            self.detail_trace.setData(np.arange(len(PAYLOAD)), bits.astype(int) if bits is not None else np.full(len(PAYLOAD), np.nan))
            self.detail_graph.setTitle('원본 '+''.join(str(int(b)) for b in PAYLOAD)+' · 수신 '+(''.join(str(int(b)) for b in bits) if bits is not None else '미동기'))
            value = f'{ber:.5f}' if ber is not None else '측정 불가'
            self.values.setText(f'독립 localhost UDP · {elapsed:.1f}초 · 잡음 설정 {self.lab_noise.value():g} dB\n비교 {result["compared_bits"]} bit · 오류 {result["error_bits"]} bit · BER {value}\n미동기 {result["unsynchronized_frames"]} 프레임 · UDP 누락 {result["udp_missing"]} / 순서 이상 {result["udp_reordered"]}')
            self.comparison.setText('BER 분모: 동기화 성공 프레임의 payload만 포함 · 음성 품질 지표 아님\n'+f'완료 시험 {len(self.session_results)}회. 잡음 조건별 결과는 저장 파일에서 비교할 수 있습니다.')

    def render_live(self):
        if self.topic.currentIndex() >= 3:
            return
        server = self.owner.server
        if server is None:
            self.values.setText('서버 중지 · 측정 불가')
            self.trace.clear(); self.second.clear(); self.detail_trace.clear()
            return
        rx, tx = self.owner.rx.text().strip(), self.owner.tx.text().strip()
        server.observe_receiver = rx
        row = self.records.add(TOPICS[self.topic.currentIndex()][0],server,tx,rx)
        if row is None:
            self.values.setText('측정 불가 · 수신 ID, 송신 상태, 튜닝 주파수와 상태 보고를 확인하세요.')
            self.trace.clear(); self.second.clear(); self.detail_trace.clear()
            return
        self.values.setText(f'수신 {rx} · {row["frequency_hz"]/1000:.3f} kHz · 분석 대역 4 kHz\n신호 {row["signal_power"]:.4g} · 잡음 {row["noise_power"]:.4g} · 간섭 {row["interference_power"]:.4g} (실측 선형 전력)\nSNR {row["snr_db"]:.1f} dB · SINR {row["sinr_db"]:.1f} dB · 전체 잡음 분산 설정 {server.medium.noise_power:.4g}\ndesired: 대역 내 최강 성분 · 선택 TX {tx}의 품질로 단정하지 않습니다.')
        if self.topic.currentIndex()==0:
            rows=[r for r in self.records.rows if r['experiment']==row['experiment'] and r['receiver']==rx and r['frequency_hz']==row['frequency_hz']][-300:]
            self.trace.setData([r['elapsed_s'] for r in rows],[r['snr_db'] for r in rows])
            self.second.setData([r['elapsed_s'] for r in rows],[r['sinr_db'] for r in rows])
        elif server.observed is not None and server.observed[0]==rx and server.observed[2].center==row['frequency_hz']:
            block=server.observed[1]
            if self.topic.currentIndex()==1:
                f,e=spectrum(block)
                self.trace.setData(f,10*np.log10(np.maximum(e,1e-12)))
            else:
                self.trace.setData(np.arange(len(block.samples))*1000/SAMPLE_RATE,block.samples)
        self.detail_trace.setData([0,1,2],[row['signal_power'],row['noise_power'],row['interference_power']],symbol='o')

    def capture_condition(self):
        rx, tx = self.owner.rx.text().strip(), self.owner.tx.text().strip()
        topic=TOPICS[self.topic.currentIndex()][0]
        rows=list(self.records.rows)
        if not rows or rows[-1]['experiment']!=topic or rows[-1]['receiver']!=rx or rows[-1]['transmitter']!=tx or time.monotonic()-self.records.started-rows[-1]['elapsed_s']>.6:
            self.comparison.setText('현재 조건의 유효한 측정 데이터가 없습니다.')
            return
        last=rows[-1]
        server=self.owner.server
        peer=server.peers.get(rx) if server is not None else None
        if (peer is None or peer.active or peer.metrics is None or peer.metrics.signal<=1e-10
                or peer.metrics.center!=last['frequency_hz']
                or server.distances.get((tx,rx),server.default_distance)!=last['distance']
                or not np.isclose(10*np.log10(max(server.medium.noise_power,1e-20)),last['noise_setting_db'])):
            self.comparison.setText('설정 변경 또는 신호 소실 이후 새 측정이 필요합니다.')
            return
        selected=[]
        keys=('experiment','transmitter','receiver','frequency_hz','distance','noise_setting_db','active_transmitters')
        for row in reversed(rows):
            if len(selected)>=25 or any(row[k]!=last[k] for k in keys) or last['elapsed_s']-row['elapsed_s']>5:
                break
            selected.append(row)
        snapshot={k:last[k] for k in keys}
        snapshot.update(timestamp=last['timestamp'],samples=len(selected),duration_s=last['elapsed_s']-selected[-1]['elapsed_s'])
        for key in ('signal_power','noise_power','interference_power','snr_db','sinr_db'):
            snapshot[key]=float(np.mean([r[key] for r in selected]))
        self.comparisons=[*self.comparisons[-9:],snapshot]
        self.comparison.setText('\n'.join(f'{s["receiver"]}: 거리 {s["distance"]:g}, 잡음 {s["noise_setting_db"]:.0f} dB · SNR {s["snr_db"]:.1f} / SINR {s["sinr_db"]:.1f} dB ({s["samples"]}개, {s["duration_s"]:.1f}초)' for s in self.comparisons[-2:]))

    def reset_records(self):
        self.stop_session()
        self.records=ExperimentRecords()
        self.comparisons=[]
        self.session_results=[]
        self.session_history=[]
        self.trace.clear(); self.second.clear(); self.detail_trace.clear()
        self.values.setText('기록을 초기화했습니다. 환경 설정은 유지됩니다.')
        self.comparison.setText('저장한 조건 없음')

    def export(self, path):
        from pathlib import Path
        if str(path).lower().endswith('.csv'):
            self.records.save(path)
        else:
            current=self.session.result() if self.session is not None and self.session.finished is None else None
            Path(path).write_text(json.dumps(dict(schema=1,created=datetime.now(timezone.utc).isoformat(),
                measurements=list(self.records.rows),comparisons=self.comparisons,
                sessions=self.session_results,current_session=current),ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')

    def save_dialog(self):
        path,_=W.QFileDialog.getSaveFileName(self,'실험 결과 저장','experiment.json','JSON (*.json);;CSV · 연결 무전기 측정만 (*.csv)')
        if path:
            try:
                self.export(path)
            except (OSError,ValueError) as exc:
                self.comparison.setText(f'저장 오류: {exc}')
            else:
                self.comparison.setText('결과를 저장했습니다. CSV에는 연결 무전기 측정만, JSON에는 독립 실험과 조건 비교도 포함됩니다.')

    def shutdown(self):
        self.stop_session()
