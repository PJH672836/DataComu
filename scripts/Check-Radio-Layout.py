"""Measure real widget bounds at a requested client viewport, without a server.

    QT_QPA_PLATFORM=offscreen: supplemental viewport/DPI simulation.
    QT_QPA_PLATFORM=windows: native renderer at the process/system display setup.
Neither option changes the user's display resolution or Windows scale setting.
"""
from argparse import ArgumentParser, Namespace
import json
from pathlib import Path
import socket
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from PySide6 import QtCore, QtTest, QtWidgets as W
from radio_sim.radio_panel import RadioPanel


def run():
    parser=ArgumentParser()
    parser.add_argument('--width',type=int,default=640)
    parser.add_argument('--height',type=int,default=440)
    parser.add_argument('--tag',default='after')
    parser.add_argument('--check',action='store_true')
    opts=parser.parse_args()
    app=W.QApplication([])
    probe=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    probe.bind(('127.0.0.1',0)); port=probe.getsockname()[1]; probe.close()
    p=RadioPanel(Namespace(id='B',host='127.0.0.1',port=port,frequency=10000,wav=None,tone=None))
    output=ROOT/'screenshots'/'layout_fix'/opts.tag
    output.mkdir(parents=True,exist_ok=True)
    scale=app.primaryScreen().devicePixelRatio()
    prefix=f'{app.platformName()}_{opts.width}x{opts.height}_{round(scale*100)}'
    results=[]
    def snapshot(name, extra=()):
        app.processEvents()
        if opts.check:
            assert W.QLayout.closestAcceptableSize(p, p.size()) == p.size(), 'Native move would grow the client'
        controls=[p.channel_down,p.channel_up,p.ptt]
        controls += [p.scan] if not p.scan.isHidden() else [p.scan_hold,p.scan_stop]
        if p.radio and p.radio.receiver.scan_paused: controls.append(p.scan_step)
        controls+=list(extra)
        rects=[]
        for widget in controls:
            pos=widget.mapTo(p,QtCore.QPoint(0,0))
            rect=QtCore.QRect(pos,widget.size())
            rects.append(dict(text=widget.text(),rect=[pos.x(),pos.y(),widget.width(),widget.height()],
                              inside=p.rect().contains(rect),visible=widget.isVisible()))
        overlap=[]
        for i,a in enumerate(rects):
            for b in rects[i+1:]:
                if QtCore.QRect(*a['rect']).intersects(QtCore.QRect(*b['rect'])):
                    overlap.append([a['text'],b['text']])
        panel=p.display_frequency.parentWidget()
        results.append(dict(state=name,requested=[opts.width,opts.height],actual=[p.width(),p.height()],
                            info_height=panel.height(),info_hint=panel.sizeHint().height(),
                            controls=rects,overlaps=overlap,status=p.display_state.text()))
        assert p.grab().save(str(output/f'{prefix}_{name}.png'))
    try:
        p.resize(opts.width,opts.height);p.show();app.processEvents()
        snapshot('disconnected')
        p.playback.setChecked(False);p.connect_button.click()
        QtTest.QTest.qWait(2200)
        snapshot('server_wait')
        size=p.size()
        for index,name in ((1,'analysis'),(2,'settings'),(0,'home')):
            p.pages.setCurrentIndex(index);app.processEvents()
            assert p.size()==size,'Tab switch resized the top-level window'
            if index: assert p.grab().save(str(output/f'{prefix}_{name}.png'))
        p.scan.click();snapshot('scan')
        p.scan_hold.click();snapshot('paused')
        p.scan_step.click();snapshot('stepped')
        p.scan_hold.click();snapshot('resumed')
        p.scan_stop.click();snapshot('stopped')
        p.resize(max(900,opts.width),max(700,opts.height));app.processEvents()
        snapshot('enlarged')
        if opts.check:
            assert p.layout().sizeHint().height() <= p.sizeHint().height(), 'Hidden tabs inflated the window layout hint'
            for result in results:
                assert all(c['inside'] and c['visible'] for c in result['controls']),result
                assert not result['overlaps'],result
                if result['state']!='enlarged':
                    assert result['actual']==[opts.width,opts.height],result
                assert result['info_height'] <= result['info_hint']+6,result
    finally:
        p.close();app.processEvents()
        screen=app.primaryScreen()
        report=dict(platform=app.platformName(),scale=scale,
                    screen=[screen.geometry().width(),screen.geometry().height()],
                    available=[screen.availableGeometry().width(),screen.availableGeometry().height()],
                    cases=results)
        (ROOT/'test_artifacts'/f'layout_fix_{opts.tag}_{prefix}.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'platform':app.platformName(),'scale':scale,'cases':len(results),'actual':results[0]['actual'],'info_height':results[0]['info_height']},ensure_ascii=False))


if __name__=='__main__':run()
