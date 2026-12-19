"""ApplyPilot 13. Read mail first. Only the separate public feed path can submit."""
from daily_jobs import ROOT,OUT,feeds,safe_link,writefile,closing,datetime,escape
import argparse, asyncio, copy, hashlib, html, json, os, re, sqlite3, subprocess, sys, time
from types import SimpleNamespace
from urllib.parse import urlsplit
import gmail13
from backend.services import desk111 as desk

ARM=gmail13.HOME/('enabled-'+hashlib.sha256(str(ROOT).encode()).hexdigest()[:12]+'.json')
DETAIL=ROOT/'backend/services/resume_details.json'

def load():
    with closing(sqlite3.connect((ROOT/'applypilot.db').as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        def read(table):
            row=db.execute('SELECT * FROM "'+table+'" WHERE id=1').fetchone()
            if not row:raise ValueError('Save profile and preferences first')
            obj=dict(row)
            for k,v in obj.items():
                if isinstance(v,str) and v.lstrip().startswith('['):obj[k]=json.loads(v)
            return obj
        tables={x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        names=[t for t in tables if re.fullmatch(r'[a-zA-Z_0-9]+',t) and
               {'technical_skills','profile_summary','name','email','experience','phone'} <=
               {col[1] for col in db.execute('PRAGMA table_info("'+t+'")')}]
        if len(names)!=1:raise ValueError('Expected one candidate table in applypilot.db')
        c=read(names[0])
        return c,read('job_preferences')

def fingerprint(c,p):
    return hashlib.sha256(json.dumps([c,p],sort_keys=True).encode()+(DETAIL.read_bytes() if DETAIL.exists() else b'')).hexdigest()

def allowed(c,p):
    if not ARM.exists() or p.get('auto_apply')!=1 or not p.get('resume_tailoring'):return []
    a=json.loads(ARM.read_text())
    return a['boards'] if a['hash']==fingerprint(c,p) else []

def plain(txt):
    return ' '.join(re.sub('<[^>]+>',' ',html.unescape(txt or '')).split())

def issues(j,c,p,a):
    text=plain(j['title']+' '+j['description']+' '+(j.get('pay11') or '')).lower()
    reasons=[]
    if not desk.supported(j) or desk.portal(j['apply_link'])!=j['source'] or urlsplit(j['apply_link']).query:
        reasons.append('manual portal')
    if not j.get('early11') or not j.get('description'):reasons.append('entry level unclear')
    if a.get('eligibility')!='Experience filter passed' or not re.fullmatch(r'0\s*(?:years?|yrs?)',str(a.get('experience_required','')),re.I) or not re.search(r'no (?:prior |work )*experience (?:is )?(?:needed|required)|\b0\s*(?:years?|yrs?)\b|freshers? (?:are )?(?:eligible|welcome)',text):
        reasons.append('experience unclear or exceeds verified level')
    year=str(p['graduation_year'])
    years=re.findall(r'\b20\d\d\b',text)
    if str(c['graduation_year'])!=year or set(years)!={year} or not re.search(r'(?:batch|class|graduating|graduates?|graduation)(?: of| in| year)?[ :\-]*'+year+r'\b|\b'+year+r' (?:batch|graduates?)\b',text):
        reasons.append('graduation window unclear')
    if re.search(r'\b(?:must|required to|mandatory|not open|not accepted|not permitted|cannot|ineligible|deadline|not considered|only|except|ineligible|not eligible|exclude\w*|minimum|at least|[1-9]\d*\+?\s*(?:years?|yrs?|months?)|ph\.?d|masters?|visa|sponsorship|citizen\w*|authorization|cgpa|gpa|backlogs?|immediate\w*|relocate|bond|unpaid|register|registration|sign up|sign in|log in|create (?:an? )?account)\b',text):
        reasons.append('additional conditions or registration')
    typ=j['type11']
    if typ not in p['job_types']:reasons.append('job type unclear')
    if ' india ' not in feeds.clean(j['location']) or not feeds.matches(j,p):reasons.append('verify location')
    if not {'Remote','Hybrid','On-site'}<=set(p['work_modes']):reasons.append('verify work mode')
    intern=typ=='Internship'
    floor=p['minimum_stipend' if intern else 'minimum_salary']
    if floor:
        pay=re.findall(r'(?:₹|inr)\s*([\d,]+)\s*(?:/|per\s+)(month|year|annum)\b',text)
        if (len(pay)!=1 or (pay[0][1]=='month')!=intern or
            not pay[0][0].replace(',','').isdigit() or int(pay[0][0].replace(',',''))<floor or
            re.search(r'up to|upto|bonus|maximum|variable',text)):
            reasons.append('verify INR pay')
    if not a.get('matched_skills') or any(feeds.clean(x) not in feeds.clean(' '.join(c['technical_skills'])) or feeds.clean(x) not in feeds.clean(text) for x in a['matched_skills']):
        reasons.append('skill evidence unclear')
    return reasons

def draft(j,c,a):
    from backend.services.resume_export import enrich,render
    r=enrich(dict(copy.deepcopy(c),target_role=j['title'],target_company=j['company'],
                  professional_summary=c['profile_summary']))
    def year(v):
        m=re.fullmatch(r'(?:(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+)?(20\d\d)',str(v).strip(),re.I)
        if not m:raise ValueError('Unknown graduation date format')
        return m[1]
    if year(r['graduation_year'])!=year(c['graduation_year']):raise ValueError('Resume year mismatch')
    r['graduation_year']=str(r['graduation_year'])
    hits={s.lower() for s in a['matched_skills']}
    def rank(s):return -sum(k in s.lower() for k in hits)
    r['technical_skills'].sort(key=rank)
    for group in r.get('skill_categories',{}).values():group.sort(key=rank)
    r['projects'].sort(key=lambda x:rank(x+' '+r.get('stacks',{}).get(x,'')))
    data=render(r)
    desk.valid(data)
    desk.PDF.mkdir(exist_ok=True)
    name=re.sub('[^a-zA-Z0-9]+','_',j['company']+'_'+j['title'])[:62]
    file=desk.PDF/('AP13_'+name+'_'+hashlib.sha256(data).hexdigest()[:12]+'.pdf')
    if file.is_symlink():raise ValueError('Invalid PDF path')
    file.write_bytes(data)
    return file,hashlib.sha256(data).digest()

def preflight(page,j):
    desk.check(page,j['apply_link'])
    body=page.locator('body').inner_text(timeout=3500)
    if feeds.clean(j['title']) not in feeds.clean(body) or re.search(
        r'register|registration|sign[ -]?(?:in|up)|log[ -]?in|create (?:an? )?account|password|captcha|by (?:clicking|submitting|applying)|i agree|consent',body,re.I):return False
    return len(page.frames)==1 and page.evaluate("""()=>{
      if(document.forms.length!==1 || document.querySelector('iframe,[data-sitekey],[class*="captcha" i],[id*="captcha" i],[role=checkbox],[role=combobox],[contenteditable=true]'))return false;
      const f=document.forms[0];
      if(new URL(f.action,location.href).origin!==location.origin)return false;
      return [...f.elements].every(x=>['hidden','button','submit'].includes(x.type) ||
        (x.type==='file' && /^(resume|resume-upload-input)$/.test(x.id||x.name)) ||
        (['text','tel','email'].includes(x.type) && /^(first_name|last_name|name|email|phone)$/.test(x.id||x.name)));
    }""")

def submit(j,c,p,file,digest,token):
    url=j['apply_link']
    def active():
        c2,p2=load()
        return (ARM.exists() and ARM.read_bytes()==token and j['company'].lower() in allowed(c2,p2) and desk.supported(j)
                and fingerprint(c,p)==fingerprint(c2,p2) and hashlib.sha256(file.read_bytes()).digest()==digest)
    i=None
    try:
        with desk.sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=False)
            try:
                page=browser.new_page()
                page.set_default_timeout(6000)
                page.goto(url,timeout=45000)
                if not preflight(page,j) or not active():return 'Manual','Registration, changed form or settings'
                i=desk.reserve(j,min(20,int(p['daily_application_limit'])))
                desk.fill(page,url,c,file)
                page.wait_for_timeout(1600)
                b=desk.button(page,url)
                if not (preflight(page,j) and desk.simple(page,b,c,file) and active()):
                    desk.mark(i,'Unconfirmed','Form changed after filling. No submit click. Verify manually.')
                    return 'Unconfirmed','No submit click. Check uploaded information manually.'
                b.click(timeout=8000)
                for _ in range(35):
                    page.wait_for_timeout(500)
                    if desk.confirmed(page,url):
                        desk.mark(i,'Applied','Phase 13 confirmation detected')
                        return 'Applied','Confirmation detected'
                return 'Unconfirmed','Verify in Gmail before retrying'
            finally:browser.close()
    except Exception as e:
        return ('Unconfirmed' if i else 'Manual'),type(e).__name__+' · Check portal and history'

def report(rows,status,latest='pilot13.html'):
    OUT.mkdir(exist_ok=True)
    at=datetime.now(feeds.IST)
    sections=['Updates','Applied','Unconfirmed','Ready','Manual','Other alerts','Skipped','Issues','History']
    doc=['''<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>ApplyPilot · Daily desk</title><style>body{margin:36px auto;max-width:970px;padding:0 5%;background:#f4f6fb;color:#152341;font:16px/1.55 system-ui}header{letter-spacing:2px;font-weight:750;color:#5140bc}h1{margin:4px 0}article,input,nav a{display:block;background:white;padding:14px;border:1px solid #dae0ee;border-radius:10px;margin:7px 0}nav{display:flex;flex-wrap:wrap;gap:7px}a{color:#4636ae;font-weight:650;text-decoration:none}a:hover{text-decoration:underline}small{color:#465777}input{width:100%;box-sizing:border-box;font:inherit}section{margin:32px 0}h2{font-size:20px}article[hidden]{display:none}</style>
<header>APPLYPILOT / 13</header><h1>Daily application desk</h1>''',at.strftime('%d %b %Y · %H:%M IST')+' · '+escape(status),
    '<p>Mail labels are estimates. Check the original message for deadlines. Alert dates show receipt, not publication. Manual links require your review.</p><nav>']
    for s in sections:
        n=sum(x[0]==s for x in rows)
        if n:doc.append(f'<a href="#{s.replace(" ","")}">{s} · {n}</a>')
    doc.append('</nav><input type=search placeholder="Filter by role, internship, company, city or platform" aria-label="Filter">')
    for s in sections:
        items=[r for r in rows if r[0]==s]
        if not items:continue
        doc.append(f'<section id="{s.replace(" ","")}"><h2>{s}</h2>')
        for _,title,url,note in items:
            label=escape(title)
            if safe_link(url):label=f'<a target="_blank" rel="noreferrer noopener" href="{escape(url)}">{label} ↗</a>'
            doc.append('<article>'+label+'<br><small>'+escape(note)+'</small></article>')
        doc.append('</section>')
    doc.append("""<script>document.querySelector('input').oninput=e=>document.querySelectorAll('article').forEach(x=>x.hidden=!x.textContent.toLowerCase().includes(e.target.value.toLowerCase()))</script></html>""")
    writefile(latest,''.join(doc))
    writefile(at.strftime('%Y-%m-%d-')+latest,''.join(doc))
    print(OUT/latest)

from daily_jobs import render

def original(result,reports):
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
        $a=New-ScheduledTaskAction -Execute $env:AP_EXE -Argument 'pilot13.py --run' -WorkingDirectory $env:AP_ROOT
        $t=New-ScheduledTaskTrigger -Daily -At $at
        $p=New-ScheduledTaskPrincipal -UserId $who -LogonType Interactive -RunLevel Limited
        $s=New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 110)
        Register-ScheduledTask -TaskName $task -Action $a -Principal $p -Trigger $t -Settings $s -Force
        """
    import zlib
    env=dict(os.environ,AP_EXE=sys.executable,AP_ROOT=str(ROOT),AP_TIME=action,AP_TAG=str(zlib.crc32(str(ROOT).encode())))
    subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',common+script],env=env,check=True)


def priority(j,c):
    text=feeds.clean(plain(j.get('description') or '')+' '+j['title'])
    skills=sum(feeds.clean(k) in text for k in c['technical_skills'] if k.strip())
    return (bool(j.get('early11')),bool(j.get('batch11')),skills,j.get('epoch111') or 0)

async def analyze(jobs,c,p,rows,boards,limit=None,status=''):
    preview=limit is not None
    if preview and boards:raise ValueError('Preview cannot submit')
    count=0
    if preview:
        folder=OUT/'score_cache14'
        folder.mkdir(parents=True,exist_ok=True)
        seed=fingerprint(c,p)
        matcher=ROOT/'backend/services/job_matcher.py'
        if matcher.exists():seed+=hashlib.sha256(matcher.read_bytes()).hexdigest()
        jobs=sorted(jobs,key=lambda j:priority(j,c),reverse=True)

    from backend.services.job_matcher import match_job
    history=desk.history()
    tracked={h['jobkey'] for h in history if h['status']!='Not sent'}
    titles={(feeds.clean(h['company']),feeds.clean(h['title'])) for h in history if h['status']!='Not sent'}
    queue=[]
    deadline=time.monotonic()+3600
    for j in jobs if preview else sorted(jobs,key=lambda x:(not x.get('early11'),-(x.get('epoch111') or 0))):
        url=j['apply_link']
        if not safe_link(url):continue
        key=desk.key(url)
        label=j['company']+' · '+j['title']+' · '+j['location']
        pair=feeds.clean(j['company']),feeds.clean(j['title'])
        info=' · '.join([j['source'],j['type11'],j.get('posted') or 'Posting date unknown'])+' · '
        if key in tracked:
            rows.append(('Skipped',label,url,'Duplicate or already tracked'))
            continue
        tracked.add(key)
        if time.monotonic()>deadline:
            rows.append(('Manual',label,url,info+'Scoring time limit'))
            continue
        stage='description'
        attempted=False
        try:
            if preview:
                fields=[j.get(k) for k in ('apply_link','title','location','company','source','description','ref11')]
                path=folder/(hashlib.sha256((seed+json.dumps(fields,sort_keys=True)).encode()).hexdigest()+'.json')
                a=None
                if path.exists() and time.time()-path.stat().st_mtime<86400:
                    try:a=json.loads(path.read_text(encoding='utf8'))
                    except (ValueError,OSError):pass
                if a is None and count>=limit:
                    rows.append(('Manual',label,url,info+'Not scored · preview limit'))
                    continue
            else:a=None
            j=dict(j,description=feeds.description(j,j.get('description','')))
            if not j['description']:raise ValueError('No description')
            stage='AI scoring'
            if a is None:
                count+=1
                attempted=True
                print(f'[{count}/{limit if preview else len(jobs)}] Scoring',label,flush=True)
                a=(await asyncio.wait_for(match_job(SimpleNamespace(**c),copy.deepcopy(j),p['max_experience']),75 if preview else 180)).model_dump()
            else:info+='Cached preview · '
            score=a.get('match_score')
            if type(score) not in (int,float) or not 0<=score<=100:raise ValueError('Invalid score')
            if preview and attempted:
                stage='saving preview score'
                path.write_text(json.dumps({k:a.get(k) for k in ('match_score','matched_skills','eligibility','experience_required')}),encoding='utf8')
            info+=f"{score}% · {a.get('eligibility')} · "
            if a.get('eligibility')=='Not Eligible':
                rows.append(('Skipped',label,url,info+'Check qualifications'))
                continue
            if score<max(80,p['minimum_match_score']):
                rows.append(('Manual',label,url,info+'Below threshold'))
                continue
            stage='eligibility checks'
            reasons=issues(j,c,p,a)
            if any(row[0]=='Updates' and pair[0] in feeds.clean(row[1]+' '+row[3]) for row in rows):
                reasons.append('possible prior application in Gmail')
            if pair in titles:reasons.append('similar tracked role')
            if j['company'].lower() not in boards:reasons.append('automatic mode off for this employer')
            if not p.get('resume_tailoring'):reasons.append('PDF tailoring disabled')
            else:
                stage='PDF generation'
                file,digest=draft(j,c,a)
                info+=file.name+' · '
            if reasons:
                rows.append(('Manual',label,url,info+', '.join(reasons)))
            else:
                queue.append((score,j,file,digest,label,info))
                titles.add(pair)
        except Exception as e:
            detail=str(e) if str(e) in ('Resume year mismatch','Unknown graduation date format','Invalid score','No description','Choose a valid PDF file.','Invalid PDF path') else type(e).__name__
            if getattr(e,'status_code',0)==422 and stage=='PDF generation':detail='Check resume length and layout'
            rows.append(('Manual',label,url,info+stage+' · '+detail))
        finally:
            if preview and attempted:report(rows,status+f' · In progress · {count} attempted')

    return sorted(queue,key=lambda x:-x[0])

def run(mail_only=False,preview=False,limit=3):
    if mail_only:
        from daily_jobs import preferences
        p=preferences()
    else:c,p=load()
    rows=[]
    try:
        rows=gmail13.sync(p,mail_only)
    except Exception as e:
        if mail_only:raise
        rows.append(('Issues','Gmail unavailable','','Run python pilot13.py --gmail · '+type(e).__name__))
    if mail_only:
        report(rows,'Gmail preview only','gmail13.html')
        return
    token=ARM.read_bytes() if ARM.exists() else None
    boards=[] if preview or any(r[0]=='Issues' for r in rows) else allowed(c,p)
    if not token or not ARM.exists() or ARM.read_bytes()!=token:boards=[]
    status='Automatic for '+', '.join(boards) if boards else 'Review only'
    report(rows,status+' · Search in progress')
    try:
        result,reports=feeds.expand(dict(jobs=[],total_jobs_found=0),p)
        for x in reports:
            if x['error']:rows.append(('Issues',x['source']+' · '+x['board'],'',x['error']))
        if not any(not x['error'] for x in reports):raise RuntimeError('All feeds failed')
        status+=' · '+original(result,reports)
        if preview:status+=f' · Up to {limit} fresh AI checks plus cached scores'
        queue=asyncio.run(analyze(result['jobs'],c,p,rows,boards,limit if preview else None,status))
        stop=False
        for _,j,file,digest,label,info in queue:
            state,note=('Manual','Batch paused') if stop else submit(j,c,p,file,digest,token)
            stop=stop or state=='Unconfirmed'
            rows.append((state,label,j['apply_link'],info+note))
    except Exception as e:
        rows.append(('Issues','Daily workflow interrupted','',type(e).__name__+' · See terminal'))
        raise
    finally:
        for h in desk.history()[:100]:
            rows.append(('History',h['status']+' · '+h['company']+' · '+h['title'],h['link'],h['stamp']+' · '+h['note']))
        report(rows,status)

def main():
    ap=argparse.ArgumentParser()
    g=ap.add_mutually_exclusive_group(required=True)
    for action in ['gmail','preview','run','disarm','status','disable','forget']:
        g.add_argument('--'+action,action='store_true')
    g.add_argument('--enable',metavar='HH:MM')
    g.add_argument('--arm',nargs='+',metavar='COMPANY')
    ap.add_argument('--limit',type=int,help='Fresh AI checks in --preview only (default 3)')
    a=ap.parse_args()
    if a.limit is not None and (not a.preview or a.limit<0):ap.error('--limit requires --preview and a nonnegative count')
    if a.disarm or a.forget or a.disable:
        ARM.unlink(missing_ok=True)
        if a.forget:gmail13.TOKEN.unlink(missing_ok=True)
        if a.disable:schedule('remove')
        print('Scheduled submission disarmed')
    elif a.arm:
        c,p=load()
        if not gmail13.TOKEN.exists():raise SystemExit('Connect Gmail first')
        if not p.get('auto_apply') or not p.get('resume_tailoring'):raise SystemExit('Enable auto_apply and resume_tailoring in saved preferences first.')
        known=json.loads((ROOT/'backend/services/boards111.json').read_text(encoding='utf-8-sig'))
        boards=sorted(set(x.lower() for x in a.arm))
        if not set(boards)<={x.lower() for k in ('Greenhouse','Lever') for x in known[k]}:
            raise SystemExit('Use company slugs from Lever or Greenhouse in boards111.json')
        print('Future --run calls may upload your data and submit without review to:',boards)
        print('Only proceed after verifying automation permission, eligibility rules and your resume details.')
        if input('Type ENABLE to authorize: ')=='ENABLE':
            ARM.write_text(json.dumps(dict(hash=fingerprint(c,p),boards=boards)))
            print('Armed',boards)
    elif a.enable or a.status:
        print('Enabled companies',allowed(*load()))
        schedule(a.enable or 'status')
    else:run(a.gmail,a.preview,3 if a.limit is None else a.limit)

if __name__=='__main__':
    try:main()
    except Exception as exc:
        OUT.mkdir(exist_ok=True)
        with (OUT/'pilot13.log').open('a',encoding='utf-8') as log:
            print(desk.now(),type(exc).__name__,'Run interactively for details.',file=log)
        raise
