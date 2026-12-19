"""ApplyPilot 16. Scheduled review or explicitly enabled live mode, with a local first pass and optional Ollama checks."""
import argparse, asyncio, hashlib, json, re, time, copy
from html import escape as esc
from types import SimpleNamespace
from datetime import datetime
import pilot13 as ap

ALIASES={'Git/GitHub':['Git','GitHub'],'React':['React.js','ReactJS'],'Node.js':['NodeJS'],
         'Express.js':['ExpressJS'],'Scikit-learn':['sklearn'],'JavaScript':['JS'],'PostgreSQL':['Postgres']}
def rank(j,c,p):
    title=ap.feeds.clean(j['title'])
    body=ap.plain(j.get('description',''))
    found=[]
    for skill in dict.fromkeys(c['technical_skills']):
        if skill.strip() and any(re.search(r'(?<![\w+#])'+re.escape(k)+r'(?![\w+#])',j['title']+' '+body,re.I)
                                 for k in [skill]+ALIASES.get(skill,[])):
            found.append(skill)
    flags=[]
    if p['max_experience']<=1 and re.search(r' (?:distinguished|principal|staff|senior|sr|lead|mid level|manager|director|ii|iii|iv|(?:engineer|sde|developer|level|test) [2-9]) ',title):
        flags.append('Possible senior role')
    years=re.findall(r'\b(?:at least |minimum of )?(\d{1,2})\+?\s*(?:years?|yrs?)\b(?: of)?(?: [\w-]+){0,3} experience',body,re.I)
    if years and min(map(int,years))>p['max_experience']:
        flags.append('Check experience')
    batches=re.findall(r'\b(?:class of|graduating in|batch of|graduation year)\s*:?\s*(20\d\d)',body,re.I)
    if batches and str(p['graduation_year']) not in body:flags.append('Check graduation year')
    early=j.get('early11') or re.search(r' (?:sde i|associate sde|jr|junior) ',title)
    days=j.get('days11')
    points=min(45,9*len(found))+30*bool(early)+15*(str(p['graduation_year']) in body)
    points+=10 if days is not None and days<=7 else 5 if days is not None and days<=30 else 0
    return dict(job=j,points=points,skills=found,flags=flags,ai=None,note='',pdf=None)

def cache_key(j,seed):
    values=[j.get(k) for k in ('apply_link','title','location','company','source','description','ref11')]
    return hashlib.sha256((seed+json.dumps(values,sort_keys=True)).encode()).hexdigest()

def group_mail(rows):
    groups={}
    for kind,title,url,note in rows:
        if kind=='Manual':
            groups.setdefault(title.casefold(),{}).setdefault(url,(title,note))
        else:groups.setdefault(kind+' '+url+title,{})[url]=(title,note)
    return list(groups.values())

def link(url,title):
    return ('<a target="_blank" rel="noreferrer" href="'+esc(url)+'">'+esc(title)+'</a>') if ap.safe_link(url) else esc(title)

def show(items,mail,notes,threshold,state):
    count=sum(x['ai'] is not None and x['ai']>=threshold for x in items)
    doc=['''<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>ApplyPilot 15 • Shortlist</title><style>
body{max-width:940px;margin:3rem auto;background:#f4f6fb;color:#172847;font:16px/1.55 system-ui;padding:0 4%}
article,details,input{display:block;background:white;margin:10px 0;border:1px solid #dce1ed;padding:16px;border-radius:12px}
input{width:100%;box-sizing:border-box;font:inherit}h1{margin:0}a{color:#4439af;font-weight:650}b{color:#006753}
small{display:block;color:#465979}summary{cursor:pointer}[hidden]{display:none}
</style><b>APPLYPILOT / 16</b><h1>Jobs and internships</h1>''',
    esc(datetime.now(ap.feeds.IST).strftime('%d %b %Y · %H:%M IST')+' · '+state),
    f'<p>{len(items)} untracked board listings · {count} at or above {threshold}% AI score · {len(mail)} email groups</p>',
    '<p>Local priority uses skill mentions (up to 45 points), early career (30), graduation year mentioned (15) and recency (10). Only AI scores use your threshold. Check eligibility separately.</p>',
    '<input type=search aria-label="Filter listings" placeholder="Search company, role, skill or platform">']
    for note in notes:doc.append('<p>'+esc(note)+'</p>')
    for label,group in [('Review first',[x for x in items if x['ai'] is not None and x['ai']>=threshold]),
                        ('Ranked listings',[x for x in items if not x['flags'] and (x['ai'] is None or x['ai']<threshold)]),
                        ('Check requirements',[x for x in items if x['flags'] and (x['ai'] is None or x['ai']<threshold)])]:
        if group:doc.append(f'<h2>{label} · {len(group)}</h2>')
        for x in group:
            j=x['job']
            ai='AI unchecked' if x['ai'] is None else f"AI {x['ai']}%"
            doc.append('<article>'+link(j['apply_link'],j['company']+' · '+j['title'])+
                f"<br><b>{ai} · {x['points']} local points</b><small>"+esc(' · '.join([j['location'],j['source'],j['type11'],j.get('posted') or 'Date unknown']))+
                '</small>'+esc(', '.join(x['skills']) or 'No explicit skill matches')+'<small>'+esc(' · '.join(x['flags']+[x['note']]))+'</small>')
            if x['pdf']:doc.append('<a href="../generated_resumes/'+esc(x['pdf'])+'">Review draft PDF</a>')
            doc.append('</article>')
    doc.append('<h2>Gmail · manual review</h2><p>Repeated titles may come from one email subject. Check each posting separately.</p>')
    for group in mail:
        doc.append('<details><summary>'+esc(next(iter(group.values()))[0])+f' · {len(group)} link(s)</summary>')
        for i,(url,(_,note)) in enumerate(group.items(),1):doc.append('<p>'+link(url,'Open '+str(i))+' '+esc(note)+'</p>')
        doc.append('</details>')
    doc.append("""<script>document.querySelector('input').oninput=e=>document.querySelectorAll('article,details').forEach(x=>x.hidden=!x.textContent.toLowerCase().includes(e.target.value.toLowerCase()))</script></html>""")
    ap.writefile('pilot16.html',''.join(doc))

def candidate(x,boards,history,updates):
    j=x['job']
    norm=ap.feeds.clean
    company=norm(j['company'])
    if (x['flags'] or j['company'].lower() not in boards or not ap.desk.supported(j)
        or ap.desk.portal(j['apply_link'])!=j['source'] or not j.get('early11')):return False
    if any(h['status']!='Not sent' and company==norm(h['company']) and norm(j['title'])==norm(h['title']) for h in history):return False
    return not any(r[0]=='Updates' and company in norm(r[1]+' '+r[3]) for r in updates)

async def main(limit=2,live=False):
    c,p=ap.load()
    threshold=max(80,p['minimum_match_score'])
    folder=ap.OUT/'score_cache14'
    folder.mkdir(exist_ok=True,parents=True)
    seed=ap.fingerprint(c,p)
    matcher=ap.ROOT/'backend/services/job_matcher.py'
    if matcher.exists():seed+=hashlib.sha256(matcher.read_bytes()).hexdigest()
    token=ap.ARM.read_bytes() if live and ap.ARM.exists() else None
    boards=ap.allowed(c,p) if token else []
    history=ap.desk.history()
    seen={h['jobkey'] for h in history if h['status']!='Not sent'}
    print('Fetching public boards...',flush=True)
    result,reports=ap.feeds.expand(dict(jobs=[],total_jobs_found=0),p)
    notes=[r['board']+' · '+r['error'] for r in reports if r['error']]
    if any(not r['error'] for r in reports):
        notes.append(ap.original(result,reports))
    else:
        notes.append('No working public feeds. Check network and source configuration.')
        boards=[]
    items=[]
    for j in result['jobs']:
        url=j['apply_link']
        if not ap.safe_link(url) or ap.desk.key(url) in seen:continue
        seen.add(ap.desk.key(url))
        items.append(rank(j,c,p))
    items.sort(key=lambda x:(bool(x['flags']),-x['points'],-(x['job'].get('epoch111') or 0)))
    updates=[]
    queue=[]
    try:updates=ap.gmail13.sync(p)
    except Exception as exc:
        notes.append('Gmail unavailable · '+type(exc).__name__)
        boards=[]
    if any(r[0]=='Issues' for r in updates):boards=[]
    mail=group_mail(updates)
    if live and not boards:notes.append('Automatic submission paused. Check Gmail, task configuration and authorized companies.')
    mode='Live for '+', '.join(boards) if boards else 'Review only'
    def save(state):show(items,mail,notes,threshold,mode+' · '+state)
    save('Local ranking complete')
    print(mode,ap.OUT/'pilot16.html',flush=True)
    pending=[]
    def apply(x,a,tag):
        j=x['job']
        score=a.get('match_score')
        if type(score) not in (float,int) or not 0<=score<=100:raise ValueError('Invalid score')
        x['ai']=score
        x['note']=tag+' · '+str(a.get('eligibility') or 'Review required')
        if score>=threshold and a.get('eligibility')!='Not Eligible':
            try:
                reasons=ap.issues(j,c,p,a)
                x['note']+=' · '+', '.join(reasons)
                if p.get('resume_tailoring'):
                    file,digest=ap.draft(j,c,a)
                    x['pdf']=file.name
                    if (tag=='Fresh' and not reasons and a.get('eligibility')=='Experience filter passed'
                        and candidate(x,boards,history,updates)):
                        queue.append((x,file,digest))
            except Exception as e:x['note']+=' · Check eligibility or PDF · '+type(e).__name__
    for x in items:
        x['direct']=candidate(x,boards,history,updates)
        key=cache_key(x['job'],seed)
        path=folder/(key+'.json')
        cooldown=folder/(key+'.timeout')
        if not x['direct'] and path.exists() and time.time()-path.stat().st_mtime<86400:
            try:
                apply(x,json.loads(path.read_text(encoding='utf8')),'Cached')
                continue
            except (OSError,ValueError,AttributeError):pass
        if x['flags']:
            x['note']='Held for manual checks'
            continue
        if cooldown.exists() and time.time()-cooldown.stat().st_mtime<3600:
            x['note']='Previous timeout · retry after one hour'
        else:pending.append((x,path,cooldown))
    save('Ranking and cache complete')
    pending.sort(key=lambda row:not row[0]['direct'])
    attempted=0
    for x,path,cooldown in pending[:limit]:
        j=copy.deepcopy(x['job'])
        attempted+=1
        print(f'AI check {attempted}/{min(limit,len(pending))}',j['title'],flush=True)
        try:
            from backend.services.job_matcher import match_job
            j['description']=ap.feeds.description(j,j.get('description',''))
            if not j['description']:
                x['note']='Description unavailable'
                continue
            x['job']['description']=j['description']
            a=(await asyncio.wait_for(match_job(SimpleNamespace(**c),j,p['max_experience']),75)).model_dump()
            apply(x,a,'Fresh')
            path.write_text(json.dumps({k:a.get(k) for k in ('match_score','matched_skills','eligibility','experience_required')}),encoding='utf8')
        except TimeoutError:
            cooldown.touch()
            x['note']='AI timeout · local ranking retained'
        except Exception as e:x['note']='AI or cache error · '+type(e).__name__
        finally:save('Checking shortlist')
    paused=False
    for x,file,digest in sorted(queue,key=lambda row:-row[0]['ai']):
        if paused or not ap.ARM.exists() or ap.ARM.read_bytes()!=token or not candidate(x,boards,ap.desk.history(),updates):
            x['note']+=' · Paused or already tracked'
            continue
        state,note=await asyncio.to_thread(ap.submit,x['job'],c,p,file,digest,token)
        x['note']+=' · '+state+' · '+note
        paused=state=='Unconfirmed'
        save('Processing permitted forms')
    notes.extend('History · '+h['status']+' · '+h['company']+' · '+h['title']+' · '+h['stamp'] for h in ap.desk.history()[:10])
    save(f'Finished · {attempted} fresh checks attempted')
    ap.writefile(datetime.now(ap.feeds.IST).strftime('%Y-%m-%d-pilot16.html'),(ap.OUT/'pilot16.html').read_text(encoding='utf8'))
    print(ap.OUT/'pilot16.html')


import os,subprocess,sys
ROOT=ap.ROOT
def schedule(action,live=False,limit=2):
    if os.name!='nt':raise RuntimeError('Scheduling requires Windows.')
    common="""$ErrorActionPreference='Stop'
    $task='ApplyPilot Discovery '+$env:AP_TAG
    """
    if action=='remove':
        script='Unregister-ScheduledTask -TaskName $task -Confirm:$false'
    elif action=='status':
        script='(Get-ScheduledTask -TaskName $task).Actions | Format-List Arguments; Get-ScheduledTask -TaskName $task | Get-ScheduledTaskInfo | Format-List LastRunTime,NextRunTime,LastTaskResult'
    else:
        if not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',action):raise ValueError('Enter HH:MM in 24-hour format.')
        script="""
        $at=[datetime]::Today.Add([timespan]::ParseExact(($env:AP_TIME+':00'),'c',$null))
        $who=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
        $a=New-ScheduledTaskAction -Execute $env:AP_EXE -Argument $env:AP_COMMAND -WorkingDirectory $env:AP_ROOT
        $t=New-ScheduledTaskTrigger -Daily -At $at
        $p=New-ScheduledTaskPrincipal -UserId $who -LogonType Interactive -RunLevel Limited
        $s=New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 110)
        Register-ScheduledTask -TaskName $task -Action $a -Principal $p -Trigger $t -Settings $s -Force
        """
    import zlib
    env=dict(os.environ,AP_COMMAND='pilot16.py '+('--live' if live else '--preview')+' --limit '+str(int(limit)),AP_EXE=sys.executable,AP_ROOT=str(ROOT),AP_TIME=action,AP_TAG=str(zlib.crc32(str(ROOT).encode())))
    subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',common+script],env=env,check=True)


def cli():
    parser=argparse.ArgumentParser()
    g=parser.add_mutually_exclusive_group(required=True)
    for flag in ['preview','live','status','disable','disarm']:
        g.add_argument('--'+flag,action='store_true')
    g.add_argument('--enable',metavar='HH:MM')
    g.add_argument('--enable-live',metavar='HH:MM')
    parser.add_argument('--limit',type=int,default=2)
    args=parser.parse_args()
    if not 0<=args.limit<=20:parser.error('Choose 0 through 20 fresh checks')
    if args.disable or args.disarm:
        ap.ARM.unlink(missing_ok=True)
        if args.disable:schedule('remove')
        print('Disarmed')
    elif args.status:
        schedule('status')
        print('Authorized companies',ap.allowed(*ap.load()))
    elif args.enable:schedule(args.enable,False,args.limit)
    elif args.enable_live:
        boards=ap.allowed(*ap.load())
        if not boards:parser.error('No authorized companies. Review Phase 13 preferences and --arm first.')
        print('Real submissions without further review for',boards)
        if input('Type SCHEDULE LIVE to replace the review schedule: ')=='SCHEDULE LIVE':
            schedule(args.enable_live,True,args.limit)
    else:asyncio.run(main(args.limit,args.live))

if __name__=='__main__':
    try:cli()
    except Exception as exc:
        ap.OUT.mkdir(exist_ok=True)
        with (ap.OUT/'pilot16.log').open('a',encoding='utf8') as f:
            print(ap.desk.now(),type(exc).__name__,file=f)
        raise
