"""Viewport regression, not a claim of testing six physical display setups."""
import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize('resolution,scale',[
    ((1366,768),1),((1366,768),1.25),((1366,768),1.5),
    ((1920,1080),1),((1920,1080),1.25),((1920,1080),1.5),
    ((0,0),1),
])
def test_radio_controls_fit_without_server(resolution,scale):
    if resolution==(0,0):
        width,height=520,400
    else:
        # Reserve physical pixels for title bar/taskbar; this is a simulation.
        width=min(1000,int((resolution[0]-48)/scale))
        height=min(800,int((resolution[1]-104)/scale))
    script=Path(__file__).resolve().parents[1]/'scripts'/'Check-Radio-Layout.py'
    result=subprocess.run([sys.executable,'-X','faulthandler',str(script),
                           '--width',str(width),'--height',str(height),'--tag','after','--check'],
        env=dict(os.environ,QT_QPA_PLATFORM='offscreen',QT_SCALE_FACTOR=str(scale)),
        capture_output=True,text=True,timeout=60)
    assert result.returncode==0,result.stdout+result.stderr
    assert 'Traceback' not in result.stderr,result.stderr
