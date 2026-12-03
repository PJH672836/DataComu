"""Bundle fresh Windows onedir apps and the complete, filtered source release."""
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()


def main():
    suite=ET.parse(ROOT/'test_artifacts/redesign-tests.xml').getroot().find('testsuite')
    assert suite is not None and suite.get('failures')=='0' and suite.get('errors')=='0' and suite.get('skipped')=='0'
    assert int(suite.get('tests'))>=36
    binaries={name:ROOT/'dist'/name/f'{name}.exe' for name in ('ChannelServer','RadioClient')}
    latest_source=max(p.stat().st_mtime for p in (ROOT/'radio_sim').glob('*.py'))
    for p in binaries.values():
        assert p.is_file() and (p.parent/'_internal').is_dir()
        assert p.stat().st_mtime>=latest_source, 'Rebuild the apps after changing production code'
    manifest={'date':'2026-12-03','tests':{k:suite.get(k) for k in ('tests','failures','errors','skipped','time')},
              'apps':{k:{'sha256':sha(p),'bytes':p.stat().st_size} for k,p in binaries.items()}}
    (ROOT/'RELEASE_MANIFEST.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    archive=ROOT/'dist.zip'
    temporary=ROOT/'dist.release.tmp.zip'
    with ZipFile(temporary,'w',ZIP_DEFLATED,compresslevel=6) as z:
        for path in sorted((ROOT/'dist').rglob('*')):
            if path.is_file(): z.write(path,path.relative_to(ROOT/'dist').as_posix())
        for name in ('간편사용설명서.txt','설명서.txt','GUI_REDESIGN_REPORT.md','EDUCATIONAL_FEATURES.md','TEST_RESULTS.md','RADIO_LAYOUT_FIX_REPORT.md','RELEASE_MANIFEST.json'):
            z.write(ROOT/name,name)
        for script,app in (('run_server.bat','ChannelServer'),('run_radio.bat','RadioClient')):
            z.writestr(script,f'@echo off\r\nstart "" "%~dp0{app}\\{app}.exe" %*\r\n')
    with ZipFile(temporary) as z:
        assert z.testzip() is None
        for name,p in binaries.items():
            assert hashlib.sha256(z.read(f'{name}/{name}.exe')).hexdigest()==sha(p)
    temporary.replace(archive)

    allowed_roots={'radio_sim','tests','scripts','docs','screenshots','test_artifacts'}
    allowed_suffix={'.py','.ps1','.bat','.md','.txt','.toml','.png','.json','.xml','.csv','.log'}
    source_paths=[]
    for p in sorted(ROOT.rglob('*')):
        if not p.is_file(): continue
        rel=p.relative_to(ROOT)
        if any(part in {'.venv','build','dist','__pycache__','.pytest_cache','.git'} for part in rel.parts): continue
        if p.suffix.lower() not in allowed_suffix and p.name!='.gitignore': continue
        if len(rel.parts)>1 and rel.parts[0] not in allowed_roots: continue
        source_paths.append(p)
    source=ROOT/'RADIO_SIMULATOR_SOURCE.zip'
    temporary=ROOT/'source.release.tmp.zip'
    with ZipFile(temporary,'w',ZIP_DEFLATED,compresslevel=9) as z:
        for path in source_paths:
            rel=path.relative_to(ROOT).as_posix()
            if rel.startswith('test_artifacts/') and path.suffix.lower() in {'.xml','.json','.csv','.log','.txt'}:
                content=path.read_text(encoding='utf-8-sig')
                content=content.replace(str(ROOT),'<PROJECT_ROOT>').replace(ROOT.as_posix(),'<PROJECT_ROOT>')
                content=re.sub(r'C:[\\/]+Users[\\/]+[^\\/\s"<>]+','C:/Users/USER',content)
                content=re.sub(r'hostname="[^"]*"','hostname="REVIEW_HOST"',content)
                z.writestr(rel,content.encode('utf-8'))
            else:
                z.write(path,rel)
    with ZipFile(temporary) as z:
        assert z.testzip() is None
        assert 'radio_sim/education_panel.py' in z.namelist()
        assert not any(n.endswith(('.exe','.wav','.zip','.docx')) for n in z.namelist())
    temporary.replace(source)
    print(json.dumps({'windows':{'path':str(archive),'bytes':archive.stat().st_size,'sha256':sha(archive)},
                      'source':{'path':str(source),'files':len(source_paths),'bytes':source.stat().st_size,'sha256':sha(source)}},ensure_ascii=False,indent=2))


if __name__=='__main__': main()
