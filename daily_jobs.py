"""ApplyPilot daily discovery. No application or browser automation imports."""
from contextlib import closing
from datetime import datetime
from pathlib import Path
from html import escape
import argparse,json,sqlite3,subprocess,os,sys,re,traceback
from urllib.parse import urlsplit
from backend.services import feeds111 as feeds

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'daily_reports'
def preferences():
    uri=(ROOT/'applypilot.db').as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri,uri=True)) as db:
        db.row_factory=sqlite3.Row
        row=db.execute('SELECT preferred_roles, preferred_locations, work_modes, job_types, excluded_companies, max_experience FROM job_preferences WHERE id=1').fetchone()
    if not row:raise ValueError('Save your preferences in ApplyPilot first.')
    return {k:(json.loads(row[k] or '[]') if k!='max_experience' else int(row[k])) for k in row.keys()}

def safe_link(link):
    try:
        parsed=urlsplit(link)
        return parsed.scheme=='https' and bool(parsed.hostname) and not parsed.username and not parsed.password and not re.search(r'[\s\\]',link)
    except ValueError:return False

def render(rows,reports,stamp,baseline):
    def esc(v):return escape(str(v),quote=True)
    doc=['''<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>ApplyPilot | Daily openings</title>
    <style>body{background:#f4f6fb;color:#14253d;font:16px/1.55 system-ui;margin:30px auto;max-width:950px;padding:0 18px}
    h1{letter-spacing:-1px;margin:6px 0}small,p{color:#52617b}header{color:#4935b9;font-weight:700}
    button,article,details{border:1px solid #dae1ef;border-radius:12px;background:white;padding:16px;margin:10px 0}
    button{cursor:pointer;padding:10px;margin:4px;font-weight:bold}button.on{background:#4439bd;color:white}a{font-weight:bold;color:#4134af}span{color:#007059;font-weight:600}summary{cursor:pointer}</style>
    <header>APPLYPILOT / DAILY SEARCH</header><h1>Jobs &amp; internships</h1>''',esc(stamp)]
    doc.append('<p>'+('First report establishes a baseline. ' if baseline else '')+'New means first seen by the daily search. Published dates come from the boards. Check eligibility and availability on each site.</p>')
    flags=['all','new','intern','day','week']
    for f,label in zip(flags,['All matches','New','Internships','Last 24 hours','Last 7 days']):
        doc.append(f'<button class="{"on" if f=="all" else ""}" data-f="{f}">{label} · {sum(f in r["flags"] for r in rows)}</button>')
    doc.append('<p id="count"></p>')
    for r in rows:
        doc.append('<article class="'+' '.join(r['flags'])+'"><a rel="noopener noreferrer" target="_blank" href="'+esc(r['apply_link'])+'">'+esc(r['title'])+' ↗</a><br>'+esc(' · '.join([r['company'],r['location'],r['source']]))+'<br><small>'+esc(('Published '+r['posted']) if r.get('posted') else 'Posting date unavailable')+'</small> <span>'+esc(' · '.join(x for x in ['New' if 'new' in r['flags'] else '',r['type11'] if r['type11']!='Unspecified' else '','2027 mentioned' if r.get('batch11') else ''] if x))+'</span></article>')
    doc.append('<details><summary>Source report · '+str(sum(bool(r['error']) for r in reports))+' errors</summary>')
    for r in reports:doc.append('<p>'+esc(f"{r['source']} / {r['board']} — "+(r['error'] or str(r['matches'])+' matches'))+'</p>')
    doc.append('''</details><script>
    const bs=[...document.querySelectorAll('button')];function update(){let n=0;
    for(let a of document.querySelectorAll('article')){a.hidden=bs.some(b=>b.classList.contains('on')&&!a.classList.contains(b.dataset.f));if(!a.hidden)n++}
    document.getElementById('count').textContent=n+' listings shown'}
    bs.forEach(b=>b.onclick=()=>{if(b===bs[0])bs.forEach(t=>t.classList.remove('on'));else{
    if(b===bs[3])bs[4].classList.remove('on');if(b===bs[4])bs[3].classList.remove('on');b.classList.toggle('on')}
    bs[0].classList.toggle('on',!bs.slice(1).some(t=>t.classList.contains('on')));update()});update()
    </script></html>''')
    return ''.join(doc)

def writefile(name,doc):
    path=OUT/name
    temp=path.with_suffix('.tmp')
    temp.write_text(doc,encoding='utf-8')
    temp.replace(path)

def search():
    OUT.mkdir(exist_ok=True)
    p=preferences()
    result,reports=feeds.expand(dict(jobs=[],total_jobs_found=0),p)
    if not reports or all(x['error'] for x in reports):
        raise RuntimeError('All feeds failed. Previous report retained. '+str([x['error'] for x in reports][:3]))
    at=datetime.now(feeds.IST)
    stamp=at.strftime('%Y-%m-%d %H:%M IST')
    with closing(sqlite3.connect(OUT/'seen.db',timeout=15)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS seen (url TEXT PRIMARY KEY,stamp TEXT)')
        db.execute('BEGIN IMMEDIATE')
        known={r[0] for r in db.execute('SELECT url FROM seen')}
        rows={}
        for job in result['jobs']:
            u=job['apply_link'].split('#')[0]
            if not safe_link(u) or u in rows:continue
            tags=['all']
            if known and u not in known:tags.append('new')
            if job['type11']=='Internship':tags.append('intern')
            age=job.get('days11')
            if age is not None and 0<=age<=7:tags.append('week')
            if age is not None and 0<=age<=1:tags.append('day')
            rows[u]=dict(job,flags=tags)
            db.execute('INSERT OR IGNORE INTO seen VALUES (?,?)',(u,stamp))
        doc=render(list(rows.values()),reports,stamp,not known)
        writefile(at.strftime('%Y-%m-%d_%H%M%S.html'),doc)
        writefile('latest.html',doc)
    return f"{len(rows)} matches, {sum('new' in j['flags'] for j in rows.values())} new, {sum(bool(x['error']) for x in reports)} source errors"

def schedule(action):
    if os.name!='nt':raise RuntimeError('Scheduling requires Windows.')
    common="""$ErrorActionPreference='Stop'
    $task='ApplyPilot Discovery '+$env:AP_TAG
    """
    if action=='remove':
        script='Unregister-ScheduledTask -TaskName $task -Confirm:$false'
    elif action=='status':
        script='Get-ScheduledTask -TaskName $task | Get-ScheduledTaskInfo | Format-List LastRunTime,NextRunTime,LastTaskResult'
    else:
        if not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',action):raise ValueError('Enter HH:MM in 24-hour format.')
        script="""
        $at=[datetime]::Today.Add([timespan]::ParseExact(($env:AP_TIME+':00'),'c',$null))
        $who=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
        $a=New-ScheduledTaskAction -Execute $env:AP_EXE -Argument 'daily_jobs.py --run' -WorkingDirectory $env:AP_ROOT
        $t=New-ScheduledTaskTrigger -Daily -At $at
        $p=New-ScheduledTaskPrincipal -UserId $who -LogonType Interactive -RunLevel Limited
        $s=New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 20)
        Register-ScheduledTask -TaskName $task -Action $a -Principal $p -Trigger $t -Settings $s -Force
        """
    import zlib
    env=dict(os.environ,AP_EXE=sys.executable,AP_ROOT=str(ROOT),AP_TIME=action,AP_TAG=str(zlib.crc32(str(ROOT).encode())))
    subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',common+script],env=env,check=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    g=ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--run',action='store_true')
    g.add_argument('--enable',metavar='HH:MM')
    g.add_argument('--status',action='store_true')
    g.add_argument('--disable',action='store_true')
    args=ap.parse_args()
    if args.run:
        OUT.mkdir(exist_ok=True)
        try: msg=search()
        except Exception:
            with (OUT/'search.log').open('a',encoding='utf8') as f:traceback.print_exc(file=f)
            raise
        print(msg,OUT/'latest.html')
        with (OUT/'search.log').open('a',encoding='utf8') as f:print(datetime.now(feeds.IST),msg,file=f)
    else:schedule(args.enable or ('remove' if args.disable else 'status'))
