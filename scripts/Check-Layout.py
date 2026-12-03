"""Offscreen DPI rendering only; does not substitute for a physical monitor check."""
from argparse import Namespace
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from PySide6.QtWidgets import QApplication
from radio_sim.radio_panel import RadioPanel
from radio_sim.server_panel import ServerPanel

app=QApplication([])
scale=app.primaryScreen().devicePixelRatio()
panels=[RadioPanel(Namespace(id='B',host='127.0.0.1',port=47820,frequency=4000,wav=None,tone=None)),
        ServerPanel(Namespace(bind='127.0.0.1',port=0))]
result=[]
directory=ROOT/'screenshots'/'after'
directory.mkdir(parents=True,exist_ok=True)
for name,panel in zip(('radio','server'),panels):
    panel.show()
    app.processEvents()
    initial=panel.size()
    for i in range(3):
        panel.pages.setCurrentIndex(i);app.processEvents()
        assert panel.size()==initial
    # Small laptop logical viewport at 100%; scrolling settings is intentional.
    panel.resize(960 if name=='server' else 800,650)
    app.processEvents()
    small=panel.size()
    for i in range(3):
        panel.pages.setCurrentIndex(i);app.processEvents()
        assert panel.size()==small
    panel.pages.setCurrentIndex(0);app.processEvents()
    path=directory/f'layout_{name}_{round(scale*100)}.png'
    assert panel.grab().save(str(path))
    result.append(dict(panel=name,device_pixel_ratio=scale,logical_width=small.width(),logical_height=small.height(),tab_size_stable=True))
    panel.close()
path=ROOT/'test_artifacts'/f'layout_{round(scale*100)}.json'
path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result))
