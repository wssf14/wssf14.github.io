"""Recalculate early archives offline, leaving recorded calls intact."""
import json
from pathlib import Path
import signals, rebound

def replay(day):
    root=Path('market')
    d=json.loads((root/(day+'.json')).read_text(encoding='utf-8'))
    assert day==d['date']==d['dates'][-1]
    context={k:d['rotation'][k] for k in ('sh','sz','wide','div','flow') if k in d['rotation']}
    info=d['rebound']['data']
    signals.analyse(d,context)
    rebound.analyse(d,info)
    d['replay']=True
    out=root/'replays'
    out.mkdir(exist_ok=True)
    (out/(day+'.json')).write_text(json.dumps(d,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    return d

if __name__=='__main__':
    for day in ('2026-12-15','2026-12-16'):
        replay(day)
