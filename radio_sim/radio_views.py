"""Fixed-size Korean radio pages; transport stays in RadioPanel/LiveRadio."""
import pyqtgraph as pg
from PySide6 import QtCore, QtWidgets as W
from .config import DEFAULT_PORT, SAMPLE_RATE
from .panel_style import label, lamp, set_lamp, ensure_fonts


class FeedbackLabel(W.QLabel):
    """An empty error must not reserve a row below the primary controls."""
    def setText(self, text):
        super().setText(text)
        self.setVisible(bool(text))
        self.setToolTip(text)

    def clear(self):
        self.setText('')


class RadioTabs(W.QTabWidget):
    """A scrollable hidden settings page is not the window's preferred height."""
    def sizeHint(self):
        return QtCore.QSize(640, 360)

    def minimumSizeHint(self):
        return QtCore.QSize(480, 280)

    def heightForWidth(self, width):
        # QTabWidget otherwise propagates hidden form/plot content heights to
        # QLayout.closestAcceptableSize during a native Windows title-bar move.
        # These pages occupy a viewport; only settings content should scroll.
        return self.minimumSizeHint().height()


def build_radio(p, args):
    ensure_fonts()
    p.setWindowTitle('Radio Client · 가상 무전기')
    p.setObjectName('radioClient')
    # Scope compact metrics to this application; server controls are unchanged.
    p.setStyleSheet(p.styleSheet()+"""
        QWidget#radioClient QPushButton { padding: 4px 8px; min-height: 20px; }
        QWidget#radioClient QPushButton#ptt { padding: 6px 10px; min-height: 36px; }
        QWidget#radioClient QTabBar::tab { padding: 6px 16px; }
    """)
    p.setMinimumSize(520, 400)
    p.resize(p.sizeHint())
    outer = W.QVBoxLayout(p)
    outer.setContentsMargins(8, 8, 8, 8)
    outer.setSpacing(4)
    p.pages = RadioTabs()
    outer.addWidget(p.pages, 1)
    home, analysis, settings = W.QWidget(), W.QWidget(), W.QWidget()
    for widget, title in ((home, '무전기'), (analysis, '신호 분석'), (settings, '설정')):
        p.pages.addTab(widget, title)
    main = W.QVBoxLayout(home)
    main.setContentsMargins(6, 6, 6, 6)
    main.setSpacing(4)
    top = W.QHBoxLayout()
    p.identity = label('', 'eyebrow')
    p.identity.setSizePolicy(W.QSizePolicy.Policy.Ignored, W.QSizePolicy.Policy.Preferred)
    top.addWidget(p.identity, 1)
    p.connect_button = W.QPushButton('연결')
    p.connect_button.clicked.connect(p.toggle)
    top.addWidget(p.connect_button)
    main.addLayout(top)
    lcd = W.QFrame(objectName='surface')
    p.info_panel = lcd
    lcd.setSizePolicy(W.QSizePolicy.Policy.Expanding, W.QSizePolicy.Policy.Maximum)
    readout = W.QVBoxLayout(lcd)
    readout.setContentsMargins(10, 8, 10, 8)
    readout.setSpacing(4)
    p.display_frequency = label('', 'frequency')
    p.display_state = label('연결 끊김', 'readout')
    p.display_metrics = label('수신 신호 —', 'readout')
    for widget in (p.display_frequency, p.display_state, p.display_metrics):
        widget.setWordWrap(True)
        widget.setSizePolicy(W.QSizePolicy.Policy.Preferred, W.QSizePolicy.Policy.Maximum)
        readout.addWidget(widget)
    main.addWidget(lcd)
    channels = W.QHBoxLayout()
    p.channel_down, p.channel_up = W.QPushButton('이전 채널'), W.QPushButton('다음 채널')
    p.channel_down.clicked.connect(lambda: p.step_channel(-1))
    p.channel_up.clicked.connect(lambda: p.step_channel(1))
    channels.addWidget(p.channel_down)
    channels.addWidget(p.channel_up)
    main.addLayout(channels)
    p.scan = W.QPushButton('채널 검색')
    p.scan.clicked.connect(p.start_scan)
    main.addWidget(p.scan)
    p.scan_tools = W.QWidget()
    row = W.QHBoxLayout(p.scan_tools)
    row.setContentsMargins(0, 0, 0, 0)
    p.scan_hold, p.scan_stop, p.scan_step = (W.QPushButton(t) for t in ('일시정지', '검색 중지', '다음 검색 채널'))
    for button, slot in ((p.scan_hold, p.toggle_scan_pause), (p.scan_step, p.step_scan), (p.scan_stop, p.stop_scan)):
        button.clicked.connect(slot)
        row.addWidget(button)
    p.scan_tools.hide()
    main.addWidget(p.scan_tools)
    p.scan_trail = label('', 'eyebrow')
    p.scan_trail.setWordWrap(True)
    p.scan_trail.hide()
    p.ptt = W.QPushButton('누르는 동안 송신 · PTT', objectName='ptt')
    p.ptt.pressed.connect(p.press)
    p.ptt.released.connect(p.release)
    main.addWidget(p.ptt)
    p.status = W.QLabel('서버 IP와 오디오를 설정한 뒤 연결하세요.')
    p.status.setWordWrap(True)
    p.error = FeedbackLabel('')
    p.error.setObjectName('error')
    p.error.setWordWrap(True)
    p.error.hide()
    # Persistent feedback is visible on every page.
    outer.addWidget(p.status)
    outer.addWidget(p.error)
    nav = W.QHBoxLayout()
    p.detail = W.QPushButton('신호 분석')
    p.detail.setCheckable(True)
    p.detail.clicked.connect(lambda: p.pages.setCurrentIndex(1))
    advanced = W.QPushButton('설정 열기')
    advanced.clicked.connect(lambda: p.pages.setCurrentIndex(2))
    nav.addWidget(p.detail)
    nav.addWidget(advanced)
    # Duplicate tab shortcuts share the header instead of consuming a bottom row.
    top.insertLayout(1, nav)
    main.addStretch(1)

    p.analysis = analysis
    al = W.QVBoxLayout(analysis)
    al.setContentsMargins(6, 6, 6, 6)
    al.setSpacing(4)
    p.lamps = {key: lamp(title, warning=key in ('TX', 'INTERFERENCE')) for key, title in
               [('RX', '음성 수신 RX'), ('TX', '송신 TX'), ('LOCKED', '잠금 LOCK'),
                ('NETWORK', '서버 연결'), ('SIGNAL DETECTED', '신호 검출'), ('INTERFERENCE', '동일 대역 간섭')]}
    flags = W.QGridLayout()
    for index, widget in enumerate(p.lamps.values()):
        set_lamp(widget, False)
        flags.addWidget(widget, index // 3, index % 3)
    al.addLayout(flags)
    # Search history is secondary information; live channel/state stay on home.
    al.addWidget(p.scan_trail)
    p.analysis_values = label('수신 데이터 없음 · 측정 불가', 'readout')
    p.analysis_values.setWordWrap(True)
    al.addWidget(p.analysis_values)
    for title, axis, color, attr in [('수신기별 스펙트럼 · 실제 UDP 수신 샘플', ('가상 주파수', 'Hz'), '#53cdf2', 'trace'),
                                    ('수신 RF 파형 · 복조 음성과 구별', ('시간', 'ms'), '#72dfab', 'waveform')]:
        graph = pg.PlotWidget(title=title, labels={'bottom': axis, 'left': ('전력', 'dB/bin') if attr == 'trace' else ('진폭', '')})
        graph.setBackground('#0c141b')
        graph.showGrid(x=True, y=True, alpha=.15)
        graph.getAxis('left').setTickDensity(.5)
        graph.getAxis('left').setStyle(maxTickLevel=0)
        if attr == 'trace':
            graph.setXRange(0, SAMPLE_RATE / 2, padding=0)
            graph.setYRange(-100, 0)
        setattr(p, attr, graph.plot(pen=pg.mkPen(color, width=1.5)))
        al.addWidget(graph, 1)
    note = W.QLabel('SNR: 신호/잡음 전력비   ·   SINR: 신호/(간섭+잡음) 전력비\n잠금과 스켈치는 실제 수신 에너지로 판정합니다. 디지털 BER은 서버 교육 실험실에서 별도 시험합니다.')
    note.setWordWrap(True)
    al.addWidget(note)

    scroll = W.QScrollArea()
    scroll.setWidgetResizable(True)
    sw = W.QWidget()
    sl = W.QVBoxLayout(sw)
    settings_layout = W.QVBoxLayout(settings)
    settings_layout.setContentsMargins(6, 6, 6, 6)
    settings_layout.addWidget(scroll)
    scroll.setWidget(sw)
    def group(title):
        box = W.QGroupBox(title)
        form = W.QFormLayout(box)
        form.setRowWrapPolicy(W.QFormLayout.RowWrapPolicy.WrapLongRows)
        sl.addWidget(box)
        return form
    p.name = W.QLineEdit(args.id or 'B')
    p.host = W.QLineEdit(args.host)
    p.host.setPlaceholderText('localhost 또는 서버 IPv4')
    p.port = W.QSpinBox()
    p.port.setRange(1, 65535)
    p.port.setValue(args.port or DEFAULT_PORT)
    form = group('연결 · 연결 중 변경 불가')
    for name, widget in [('무전기 ID', p.name), ('Server IP', p.host), ('UDP 포트', p.port)]:
        form.addRow(name, widget)
    p.input_device, p.output_device = W.QLineEdit(), W.QLineEdit()
    form = group('오디오')
    for name, field, direction in [('마이크', p.input_device, 'input'), ('스피커', p.output_device, 'output')]:
        field.setPlaceholderText('기본 장치')
        row = W.QHBoxLayout()
        row.addWidget(field)
        picker = W.QPushButton('장치 선택')
        picker.clicked.connect(lambda checked=False, f=field, d=direction: p.choose_device(f, d))
        setattr(p, 'input_picker' if direction == 'input' else 'output_picker', picker)
        row.addWidget(picker)
        form.addRow(name, row)
    p.playback = W.QCheckBox('수신 음성 재생')
    p.playback.setChecked(True)
    form.addRow(p.playback)
    form = group('송신 소스 · 송신 중 변경 불가')
    p.source_kind = W.QComboBox()
    p.source_kind.addItems(['마이크', 'PCM WAV', '합성 테스트 톤'])
    form.addRow('입력 방식', p.source_kind)
    p.wav = W.QLineEdit(args.wav or '')
    p.browse_button = W.QPushButton('WAV 선택')
    p.browse_button.clicked.connect(p.browse)
    p.wav_fields = W.QWidget()
    wr = W.QHBoxLayout(p.wav_fields)
    wr.setContentsMargins(0, 0, 0, 0)
    wr.addWidget(p.wav)
    wr.addWidget(p.browse_button)
    form.addRow(p.wav_fields)
    p.tone = W.QSpinBox()
    p.tone.setRange(100, 1400)
    p.tone.setValue(round(args.tone or 700))
    p.tone.setSuffix(' Hz')
    form.addRow('톤 주파수', p.tone)
    def source_fields(index):
        p.wav_fields.setVisible(index == 1)
        form.setRowVisible(p.tone, index == 2)
    p.source_kind.currentIndexChanged.connect(source_fields)
    p.source_kind.setCurrentIndex(1 if args.wav else 2 if args.tone else 0)
    source_fields(p.source_kind.currentIndex())
    advanced_form = group('고급 통신')
    p.frequency = W.QSpinBox()
    p.frequency.setRange(2100, 21900)
    p.frequency.setSingleStep(100)
    p.frequency.setValue(round(args.frequency))
    p.frequency.setSuffix(' Hz')
    p.threshold = W.QDoubleSpinBox()
    p.threshold.setRange(3, 50)
    p.threshold.setValue(12)
    p.threshold.setSuffix(' dB')
    advanced_form.addRow('수동 중심주파수', p.frequency)
    advanced_form.addRow('스켈치 · 잡음 바닥 대비 임계값', p.threshold)
    sl.addStretch()
    p.pages.currentChanged.connect(lambda index: p.detail.setChecked(index == 1))
