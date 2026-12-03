"""Repeatable real four-process Qt/UDP capture and education verification.

Run from the source root, after tests and without a concurrent EXE build.
Uses no physical audio; all pictures are actual Qt offscreen widget renders.
"""
from contextlib import ExitStack
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_rehearsal import PanelProcess, wait_for


def main():
    output=ROOT/'screenshots'/'after'
    output.mkdir(parents=True,exist_ok=True)
    evidence=ROOT/'test_artifacts'
    evidence.mkdir(exist_ok=True)
    with ExitStack() as stack:
        def launch(role,*args):
            p=PanelProcess(role,*args);stack.callback(p.close)
            ready=p.receive(timeout=45)
            return p,ready
        def shot(p,name):
            time.sleep(.25)
            p.request('capture',str(output/name))
        server,port=launch('server')
        a,_=launch('A','--port',port,'--frequency',10000,'--tone',700)
        b,_=launch('B','--port',port,'--frequency',4000)
        wait_for(a,lambda s:s['lamps']['NETWORK'])
        wait_for(b,lambda s:s['lamps']['NETWORK'])
        a.request('press');b.request('click','채널 검색')
        clean=wait_for(b,lambda s:s['lamps']['LOCKED'] and s['tone']>.95)
        shot(b,'01_radio_basic.png')
        b.request('page',1)
        wait_for(b,lambda s:s['waveform_count']==480)
        shot(b,'02_radio_analysis.png')
        b.request('page',2);shot(b,'03_radio_settings.png');b.request('page',0)
        shot(server,'04_server_dashboard.png')
        server.request('page',1)
        wait_for(server,lambda s:s['record_count']>=4)
        server.request('lab_capture_condition')
        server.request('distance','A','B',10)
        far=wait_for(server,lambda s:s['last_record'] and s['last_record']['distance']==10 and s['last_record']['signal_power']<.01)
        time.sleep(.8);server.request('lab_capture_condition')
        shot(server,'05_lab_distance.png')
        server.request('distance','A','B',1)
        server.request('lab_topic',1);server.request('noise',-35)
        noisy=wait_for(server,lambda s:s['last_record'] and s['last_record']['experiment']=='AWGN과 SNR' and s['last_record']['noise_setting_db']==-35)
        shot(server,'06_lab_noise.png')
        server.request('noise',-50)
        c,_=launch('C','--port',port,'--frequency',16000,'--tone',1130)
        wait_for(c,lambda s:s['lamps']['NETWORK'])
        c.request('click','채널 검색')
        wait_for(c,lambda s:s['lamps']['LOCKED'] and s['tone']>.95)
        c.request('press')
        mixed=wait_for(b,lambda s:s['lamps']['INTERFERENCE'] and s['sinr']<3 and s['tone']<.9)
        server.request('page',0)
        shot(server,'07_server_interference.png')
        b.request('page',1);shot(b,'08_radio_interference.png')
        server.request('page',1);server.request('lab_topic',2)
        wait_for(server,lambda s:s['last_record'] and s['last_record']['experiment']=='동시 송신 간섭과 SINR' and s['lab_trace_count']==480)
        shot(server,'09_lab_interference.png')
        a.request('release');a.request('click','다음 채널')
        b.request('page',0);b.request('click','다음 채널');a.request('press')
        recovered=wait_for(b,lambda s:s['center']==16000 and s['sinr']>30 and s['tone']>.95)
        c.request('release')
        server.request('page',0);shot(server,'10_server_recovery.png')
        server.request('page',1);server.request('lab_topic',3)
        server.request('click','실험 시작 · 10초')
        time.sleep(1)
        server.request('fm_stage',2);shot(server,'11_lab_fm.png')
        server.request('lab_topic',4);server.request('lab_noise',-50)
        server.request('click','실험 시작 · 10초')
        digital_clean=wait_for(server,lambda s:s['lab_session'] and s['lab_session']['compared_bits']>=1200)
        assert digital_clean['lab_session']['ber']==0
        shot(server,'12_lab_ber_clean.png')
        server.request('lab_noise',3)
        server.request('click','실험 시작 · 10초')
        digital_noisy=wait_for(server,lambda s:s['lab_session'] and s['lab_session']['compared_bits']>=500 and s['lab_session']['ber']>.01)
        shot(server,'13_lab_ber_noisy.png')
        server.request('click','실험 중지')
        server.request('export',str(evidence/'education-export.json'))
        server.request('export',str(evidence/'education-export.csv'))
        server.request('page',2);shot(server,'14_server_settings_log.png')
        result=dict(render='Qt offscreen; original production widgets',transport='four independent processes; localhost UDP',
                    clean=clean,far=far['last_record'],noisy=noisy['last_record'],interference=mixed,recovery=recovered,
                    digital_clean=digital_clean['lab_session'],digital_noisy=digital_noisy['lab_session'])
        (evidence/'gui-scenario.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        for p in (c,b,a,server): p.finish()
    print('14 captures; live receiver records, FM/BPSK UDP, interference/recovery verified; all process exits 0')


if __name__=='__main__':
    main()
