"""One Beijing publication date per run, even across midnight or delayed triggers."""
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import collect
import signals


def report(message):
    print(message, flush=True)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as stream:
            print(message+'\n', file=stream)


def wait_seconds(now):
    # A scheduled runner available after market close can carry the release
    # across an evening gap in cron delivery. Never carry it into another day.
    local=now.astimezone(collect.CN)
    if local.weekday()>=5 or not 15<=local.hour<20:
        return 0
    return (local.replace(hour=20,minute=0,second=0,microsecond=0)-local).total_seconds()


def standby():
    import time
    now=datetime.now(collect.CN)
    delay=wait_seconds(now)
    if delay:
        report(f'Beijing {now.isoformat()} · waiting until 20:00 before collecting ({delay:.0f}s)')
        time.sleep(delay)


def target(now):
    local=now.astimezone(collect.CN)
    # The release boundary is 20:00. Morning jobs cover the previous evening.
    date=local.date()-timedelta(days=int(local.hour<20))
    return date.isoformat(), date.weekday()<5 and (local.hour>=20 or local.hour<9)


def verify(day,root):
    index=json.loads((root/'archive.json').read_text(encoding='utf-8'))
    collect.check(day in index and index==sorted(set(index),reverse=True),'missing or unordered archive index '+day)
    item=json.loads((root/(day+'.json')).read_text(encoding='utf-8'))
    rows=item['rows']
    collect.check(item['date']==day==item['dates'][-1] and len(item['dates'])==5,'bad archive date')
    collect.check(len(rows)==len({r['c'] for r in rows}) and len(rows)>0,'empty or duplicate rows')
    collect.check(all(item['counts'][i]==sum(r['path'][i] for r in rows)==sum(g['ns'][i] for g in item['groups'])
                      for i in range(5)) and item['up']==item['counts'][-1],'inconsistent archive totals')
    collect.check(item['mood'][-1]['date']==item['rebound']['date']==day and
                  len(item['rotation']['timeline'])==5 and sum(item['playbook']['counts'])==len(item['ranked']),
                  'incomplete analysis '+day)
    return len(rows)


def run(now):
    day,allowed=target(now)
    root=collect.out
    report(f"Beijing {now.astimezone(collect.CN).isoformat()} · target {day} · event {os.getenv('GITHUB_EVENT_NAME','manual')} · UTC cron {os.getenv('SLOT') or 'none'}")
    if os.getenv('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf-8') as output:
            print('day='+day,file=output)
    if datetime.fromisoformat(day).weekday()>4:
        report('Weekend target. No publication due.')
        return
    archived=(root/(day+'.json')).exists()
    if not archived:
        latest=collect.retry(lambda:collect.calendar(day))[-1]
        if latest!=day:
            index=json.loads((root/'archive.json').read_text(encoding='utf-8'))
            collect.check(latest in index and (root/(latest+'.json')).exists(),'last index session missing '+latest)
            report(f'::notice::No index close for {day}. Last confirmed date {latest} is archived.')
            return
        collect.check(allowed,day+' was not archived before the morning quote rollover. Check the scheduled runs.')
        report('Collecting '+day)
        collect.main(now)
        collect.check(Path('session.json').is_file(),'collector did not produce '+day)
    if allowed:
        signals.main(day)
    count=verify(day,root)
    report(f"Verified {day} · {count} stocks · "+('existing archive' if archived else 'new journal'))


if __name__=='__main__':
    run(datetime.now(collect.CN))
