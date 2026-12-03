"""Regression tests for actual observations, lab UDP and Korean GUI controls."""
from argparse import Namespace
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

import numpy as np
import pytest

from radio_sim.config import CHANNELS
from radio_sim.experiments import LabSession, ExperimentRecords
from radio_sim.medium import Medium, ToneSource
from radio_sim.network import ChannelServer, RadioLink
from radio_sim.ptt import LiveRadio
from radio_sim.receiver import Receiver


def run_fm(observing):
    server=ChannelServer('127.0.0.1',0,Medium(seed=123))
    tx=LiveRadio(RadioLink('A',*server.address),Receiver(CHANNELS[1]))
    rx=LiveRadio(RadioLink('B',*server.address),Receiver(CHANNELS[1]))
    tx.observing=rx.observing=observing
    output=[]
    class Sink:
        def write(self,samples): output.append(samples.copy())
        def close(self): pass
    rx.sink=Sink()
    try:
        tx.press(ToneSource(700))
        for i in range(100):
            tx.tick(i*.01);server.tick(i*.01);rx.tick(i*.01)
        assert rx.receiver.locked
        if observing:
            assert set(tx.observation) >= {'input','filtered','tx_rf'}
            assert set(rx.observation) == {'rx_rf','recovered'}
        else:
            assert not tx.observation and not rx.observation
        return np.asarray(output)
    finally:
        tx.close();rx.close();server.close()


def test_observation_does_not_change_dsp_or_udp_samples():
    np.testing.assert_array_equal(run_fm(False),run_fm(True))


def test_lab_fm_uses_live_udp_and_restores_tone():
    session=LabSession('FM')
    try:
        for i in range(100): session.tick(i*.01)
        assert session.listener.receiver.locked
        samples=session.listener.observation['recovered']
        f=np.fft.rfftfreq(len(samples),1/48000)
        assert f[np.argmax(abs(np.fft.rfft(samples))) ] == 700
        assert session.rx.rx.latest is not None
    finally:
        session.close()
    assert session.server.socket.fileno() == -1
    assert session.rx.socket.fileno() == -1
    assert session.tx.socket.fileno() == -1


def test_lab_bpsk_clean_vs_noise_and_denominator():
    results=[]
    for db in (-50,3):
        session=LabSession('BPSK',db)
        session.server.medium.rng=np.random.default_rng(7)
        try:
            for i in range(500): session.tick(i*.01)
            r=session.result()
            assert r['compared_bits']%12==0 and r['compared_bits']>0
            assert r['ber']==r['error_bits']/r['compared_bits']
            results.append(r)
        finally:
            session.close()
    assert results[0]['ber']==0
    assert results[1]['ber']>.05 and results[1]['unsynchronized_frames']>0


def test_live_measurement_records_follow_actual_distance_and_noise(tmp_path):
    server=ChannelServer('127.0.0.1',0,Medium(seed=11))
    tx=LiveRadio(RadioLink('A',*server.address),Receiver(10000))
    rx=LiveRadio(RadioLink('B',*server.address),Receiver(10000))
    records=ExperimentRecords()
    def step():
        now=time.monotonic()
        tx.tick(now);server.tick(now);rx.tick(now)
    try:
        assert records.add('distance',server,'A','B') is None
        tx.press(ToneSource(700))
        for _ in range(25): step()
        near=records.add('distance',server,'A','B')
        assert near is not None and near['frequency_hz']==10000
        server.distances['A','B']=10
        for _ in range(5): step()
        far=records.add('distance',server,'A','B')
        assert far['distance']==10
        assert far['signal_power']/near['signal_power']==pytest.approx(.01,rel=.005)
        assert far['snr_db']<near['snr_db']-15
        server.medium.noise_power=1e-3
        for _ in range(5): step()
        noisy=records.add('noise',server,'A','B')
        assert noisy['noise_setting_db']==pytest.approx(-30)
        assert noisy['noise_power']>far['noise_power']*10
        for suffix in ('json','csv'):
            path=tmp_path/f'result.{suffix}';records.save(path)
            assert path.stat().st_size>100
        data=json.loads((tmp_path/'result.json').read_text(encoding='utf-8'))
        assert len(data['rows'])==3 and data['rows'][1]['desired_policy']=='strongest_in_band'
        tx.release()
        for _ in range(12): step()
        assert records.add('noise',server,'A','B') is None
    finally:
        tx.close();rx.close();server.close()


def args(id='B'):
    return Namespace(id=id,host='127.0.0.1',port=47820,frequency=4000,wav=None,tone=None)


def gui_checks(app):
    from PySide6 import QtCore, QtWidgets as W
    from radio_sim.dashboard import LocalDashboard
    from radio_sim.radio_panel import RadioPanel
    from radio_sim.server_panel import ServerPanel
    # Real clicked(bool) signal regression: passing False to scan used to yield dwell=0.
    local=LocalDashboard()
    local.timer.stop()
    local.findChild(W.QPushButton).click()
    assert local.world.receiver.scan_dwell==8
    for _ in range(30): local.step()
    assert local.world.receiver.locked and local.world.receiver.center==10000
    local.close()
    r=RadioPanel(args())
    s=ServerPanel(Namespace(bind='127.0.0.1',port=0))
    try:
        r.show();s.show();app.processEvents()
        rsize=r.size();ssize=s.size()
        for i in (1,2,0,1,0):
            r.pages.setCurrentIndex(i);s.pages.setCurrentIndex(i);app.processEvents()
            assert r.size()==rsize and s.size()==ssize
        r.pages.setCurrentIndex(2)
        for i in range(3):
            r.source_kind.setCurrentIndex(i)
            assert r.wav_fields.isHidden() == (i!=1)
            assert r.tone.isHidden() == (i!=2)
        r.playback.setChecked(False)
        r.connect_button.click()
        r.scan.click()
        assert r.radio.receiver.scanning and r.scan.isHidden()
        assert r.scan_step.isHidden()
        r.scan_hold.click()
        assert r.radio.receiver.scan_paused and not r.scan_step.isHidden()
        center=r.radio.receiver.center
        r.scan_step.click()
        assert r.radio.receiver.center!=center and r.radio.receiver.scan_paused
        r.scan_hold.click()
        assert not r.radio.receiver.scan_paused
        r.scan_stop.click()
        assert not r.radio.receiver.scanning and not r.scan.isHidden()
        r.set_tuning_enabled(False)
        assert not r.source_kind.isEnabled() and not r.frequency.isEnabled()
        r.release()
        r.connect_button.click()
        assert r.radio is None and not r.timer.isActive()
        r.connect_button.click()
        assert r.radio is not None
        # All experiment selectors fit the same enclosing window.
        s.pages.setCurrentIndex(1)
        for i in range(5):
            s.lab.topic.setCurrentIndex(i);app.processEvents()
            assert s.size()==ssize
        s.lab.start_button.click()
        assert s.lab.timer.isActive()
        for i in range(50): s.lab.session.tick(i*.01)
        s.lab.render_session()
        assert 'BER' in s.lab.values.text()
        s.lab.stop_button.click()
        assert not s.lab.timer.isActive() and s.lab.session_results[-1]['compared_bits']>0
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'result.json';s.lab.export(path)
            data=json.loads(path.read_text(encoding='utf-8'))
            assert data['sessions'][-1]['denominator']=='synchronized_payload_bits_only'
        s.lab.topic.setCurrentIndex(0)
        s.button.click()
        tx=LiveRadio(RadioLink('A',*s.server.address),Receiver(10000))
        rx=LiveRadio(RadioLink('B',*s.server.address),Receiver(10000))
        try:
            tx.press(ToneSource(700))
            for _ in range(30):
                now=time.monotonic();tx.tick(now);s.server.tick(now);rx.tick(now)
            s.lab.render_live()
            s.lab.capture_condition()
            assert len(s.lab.comparisons)==1
            s.distance.setValue(10);s.apply_distance.click()
            s.lab.capture_condition()
            assert len(s.lab.comparisons)==1, 'Do not label old samples as a new distance condition'
            for _ in range(5):
                now=time.monotonic();tx.tick(now);s.server.tick(now);rx.tick(now)
            s.lab.render_live();s.lab.capture_condition()
            assert len(s.lab.comparisons)==2 and s.lab.comparisons[-1]['distance']==10
        finally:
            tx.close();rx.close()
        s.stop()
        assert '측정 불가' in s.lab.values.text()
    finally:
        r.close();s.close()
    assert r.radio is None and not r.timer.isActive() and not s.lab.timer.isActive()


def wav_cancel_checks(app):
    from concurrent.futures import Future
    from unittest.mock import patch
    from radio_sim.radio_panel import RadioPanel
    p=RadioPanel(args('A'))
    try:
        p.playback.setChecked(False);p.connect_button.click()
        p.source_kind.setCurrentIndex(1)
        pending=Future()
        with patch.object(p.wav_loader,'submit',return_value=pending):
            p.ptt.pressed.emit()
            assert p.wav_future is pending and p.radio.source is None
            p.tick()
            assert 'WAV 준비' in p.status.text()
            p.ptt.released.emit()
            assert p.wav_future is None and pending.cancelled()
        running=Future()
        assert running.set_running_or_notify_cancel()
        with patch.object(p.wav_loader,'submit',return_value=running):
            p.ptt.pressed.emit()
            p.ptt.released.emit()
            assert p.wav_future is None and not running.cancelled()
            running.set_result(ToneSource(700))
            p.tick()
            assert p.radio.source is None, 'Late WAV completion must not restart TX'
        p.source_kind.setCurrentIndex(2)
        p.ptt.pressed.emit()
        assert p.radio.source is not None and not p.source_kind.isEnabled()
        p.ptt.released.emit()
        assert p.radio.source is None and p.source_kind.isEnabled()
    finally:
        p.close()


@pytest.mark.parametrize('check',['gui','wav'])
def test_gui_regressions_in_independent_process(check):
    result=subprocess.run([sys.executable,'-X','faulthandler',str(Path(__file__).resolve()),check],
        env=dict(os.environ,QT_QPA_PLATFORM='offscreen',PYTHONPATH=str(Path.cwd())),capture_output=True,text=True,timeout=60)
    assert result.returncode==0,result.stdout+result.stderr
    assert 'Traceback' not in result.stderr,result.stderr


if __name__=='__main__':
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    app=QApplication([])
    def run():
        try:
            {'gui':gui_checks,'wav':wav_cancel_checks}[sys.argv[1]](app)
        except Exception:
            traceback.print_exc();app.exit(1)
        else:
            app.exit(0)
    QTimer.singleShot(0,run)
    raise SystemExit(app.exec())
