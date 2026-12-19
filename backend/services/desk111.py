"""Run from the project root with python -m backend.services.desk111."""
import json, re, secrets, sqlite3, threading, time, webbrowser
from datetime import datetime, timezone, timedelta
from pathlib import Path
from contextlib import closing, contextmanager
from urllib.parse import urlsplit, urlencode
from urllib.request import urlopen, Request as URLRequest
from urllib.error import HTTPError
from io import BytesIO
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import HTMLResponse
from playwright.sync_api import sync_playwright
from pypdf import PdfReader
from backend.services.portal_agent import portal, fill, check, ROOT

DB=ROOT/'applications.db'
PDF=ROOT/'generated_resumes'
HOST='127.0.0.1:8031'
TOKEN=secrets.token_hex(24)
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
jobs={}
descriptions={}
reports=[]
from backend.services import feeds111 as ext
total=0
latest={}
from fastapi.responses import Response
import asyncio
from types import SimpleNamespace
mode='review'
message='Start with Find jobs. Nothing runs automatically on startup.'
pending=None
lock=threading.Lock()
cancel=threading.Event()
busy=False
decision=None
statuses=['Applied','Shortlisted','Interview','Rejected','Withdrawn','Unconfirmed','Not sent']

def call(path, body=None, pdf=False):
    req=URLRequest('http://127.0.0.1:8001/'+path,
        data=None if body is None else json.dumps(body).encode(),
        headers={'Content-Type':'application/json'})
    try:
        with urlopen(req,timeout=420) as r:
            return r.read() if pdf else json.load(r)
    except HTTPError as exc:
        raise ValueError(f'Backend HTTP {exc.code} on {path.split("?")[0]}. Check port 8001 and the listing.') from exc

def now():
    return datetime.now(timezone(timedelta(hours=5,minutes=30))).isoformat(timespec='seconds')

@contextmanager
def connect():
    # sqlite3's own context handles the transaction. closing releases the file.
    with closing(sqlite3.connect(DB, timeout=10)) as c, c:
        c.row_factory = sqlite3.Row
        c.execute('CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY,jobkey TEXT,company TEXT,title TEXT,link TEXT,stamp TEXT,status TEXT,note TEXT)')
        yield c

def key(url):
    u=urlsplit(url)
    return u.netloc+u.path.rstrip('/')+('' if portal(url) or not u.query else '?'+u.query)

def history():
    with connect() as c:
        return [dict(row) for row in c.execute('SELECT * FROM history ORDER BY id DESC')]

def reserve(job,limit):
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        if c.execute("SELECT 1 FROM history WHERE jobkey=? AND status!='Not sent'",(key(job['apply_link']),)).fetchone():
            raise ValueError('Already tracked. Check history before trying again.')
        n=c.execute("SELECT count(*) FROM history WHERE substr(stamp,1,10)=? AND status!='Not sent'",(now()[:10],)).fetchone()[0]
        if n>=limit: raise ValueError('Daily limit reached (India time).')
        return c.execute('INSERT INTO history VALUES(NULL,?,?,?,?,?,?,?)',
            (key(job['apply_link']),job['company'],job['title'],job['apply_link'],now(),'Unconfirmed','In progress or interrupted. Verify before retrying.')).lastrowid

def mark(i,status,note):
    with connect() as c:
        c.execute('UPDATE history SET status=?,note=? WHERE id=?',(status,note,i))

def files():
    PDF.mkdir(exist_ok=True)
    return sorted(f.name for f in PDF.glob('*.pdf') if f.is_file() and not f.is_symlink())

def valid(data):
    if not data.startswith(b'%PDF-') or not len(PdfReader(BytesIO(data)).pages):
        raise ValueError('Choose a valid PDF file.')

def supported(j):
    u=j["apply_link"]
    return bool(j.get('source') not in ('Himalayas','Ashby','SmartRecruiters') and portal(u) and urlsplit(u).path.split('/')[1].casefold()==j['company'].casefold())

def flag_new(fresh):
    if not fresh:return
    with connect() as c:
        c.execute("CREATE TABLE IF NOT EXISTS discovery111 (jobkey TEXT PRIMARY KEY,first_seen TEXT NOT NULL)")
        seen={r[0] for r in c.execute('SELECT jobkey FROM discovery111')}
        for k,j in fresh.items():
            j['new111']=bool(seen) and k not in seen
            if k not in seen:c.execute('INSERT OR IGNORE INTO discovery111 VALUES(?,?)',(k,now()))

def discover():
    global jobs,message,total,descriptions,latest
    global reports
    result={'total_jobs_found':0,'jobs':[]}
    result,reports=ext.expand(result,call('my-preferences'))
    fresh={}
    for j in result['jobs']:
        u=j.get('apply_link') or ''
        parsed=urlsplit(u)
        if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password: continue
        item={k:j[k] for k in ('company','title','location','apply_link')}
        item.update({f:j.get(f) for f in ('early11','batch11','type11','posted','days11','extra11','ref11','pay11','updated111','epoch111')})
        item['source']=j.get('source','')
        item['direct']=supported(item)
        fresh.setdefault(key(u),item)
    descriptions={key(j['apply_link']):j.get('description','') for j in result['jobs'] if j.get('apply_link') and key(j['apply_link']) in fresh}
    flag_new(fresh)
    jobs=fresh
    total=result['total_jobs_found']
    latest={}
    message=f"{len(jobs)} matches · {sum(j['type11']=='Internship' for j in jobs.values())} internships · {sum(j['new111'] for j in jobs.values())} newly discovered. {sum(j['direct'] for j in jobs.values())} supported forms. {len(result.get('source_errors',[]))} source errors."

async def analyze(keys):
    global message
    from backend.services.job_matcher import match_job
    candidate=SimpleNamespace(**call('my-profile'))
    prefs=call('my-preferences')
    failed=0
    for n,k in enumerate(keys,1):
        if cancel.is_set(): break
        message=f"Scoring {n} of {len(keys)} · "+jobs[k]['title']
        try:
            job=dict(jobs[k],description=ext.description(jobs[k],descriptions[k]))
            result=await match_job(candidate,job,prefs['max_experience'])
            jobs[k]['analysis']=result.model_dump()
            jobs[k].pop('issue',None)
        except Exception as e:
            failed+=1
            jobs[k]['issue']=type(e).__name__
    message='Scoring stopped.' if cancel.is_set() else f"Scoring finished. {failed} errors. Check eligibility before applying."

def score(keys):
    # Keep a single event loop for the existing asynchronous Ollama client.
    global loop
    if loop is None: loop=asyncio.new_event_loop()
    loop.run_until_complete(analyze(keys))

loop=None
def draft(job):
    global latest
    global message
    global loop
    if job.get('extra11'):
        from backend.services.resume_tailor import tailor_resume
        from backend.services.resume_export import enrich
        if loop is None: loop=asyncio.new_event_loop()
        detail=dict(job,description=ext.description(job,descriptions[key(job['apply_link'])]))
        tailored=loop.run_until_complete(tailor_resume(SimpleNamespace(**call('my-profile')),detail))
        preview=dict(resume=enrich(tailored),location=job['location'],apply_link=job['apply_link'])
    else:
        preview=call('customize-resume?'+urlencode({'apply_link':job['apply_link']}),{})
    if preview['apply_link']!=job['apply_link'] or preview['location']!=job['location']:
        raise ValueError('Posting changed. Refresh the list.')
    data=call('resume-pdf',preview,True)
    valid(data)
    PDF.mkdir(exist_ok=True)
    name=re.sub('[^a-zA-Z0-9]+','_',job['company']+'_'+job['title'])[:72]+'_'+secrets.token_hex(3)+'.pdf'
    (PDF/name).write_bytes(data)
    latest[key(job['apply_link'])]=name
    message='Draft ready. Preview '+name+' before selecting it.'

def require_local(req:Request):
    if req.headers.get('host')!=HOST or req.headers.get('x-applypilot')!=TOKEN or req.headers.get('origin') not in (None,'http://'+HOST):
        raise HTTPException(403,'Open the dashboard on 127.0.0.1:8031.')

@app.get('/')
def index(request:Request):
    if request.headers.get('host')!=HOST: raise HTTPException(403)
    return HTMLResponse(Path(__file__).with_name('desk111.html').read_text(encoding='utf8').replace('TOKEN_HERE',TOKEN),
        headers={'Cache-Control':'no-store','X-Frame-Options':'DENY'})

@app.get('/state',dependencies=[Depends(require_local)])
def state():
    return dict(reports=reports,mode=mode,message=message,pending=pending,busy=busy,jobs=jobs,files=files(),history=history(),statuses=statuses,total=total,latest=latest,today=now()[:10])

@app.get('/pdf',dependencies=[Depends(require_local)])
def pdf_view(name:str):
    if name not in files(): raise HTTPException(404,'PDF unavailable')
    data=(PDF/name).read_bytes()
    valid(data)
    return Response(data,media_type="application/pdf",headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})

@app.get('/preferences',dependencies=[Depends(require_local)])
def preferences():
    return call('my-preferences')

@app.post('/preferences',dependencies=[Depends(require_local)])
def save_prefs(d:dict):
    if busy: raise HTTPException(409,'Wait until the current action finishes.')
    prefs=call('my-preferences')
    for k in ['preferred_roles','preferred_locations','excluded_companies','minimum_salary','minimum_stipend','minimum_match_score','daily_application_limit','max_experience']:
        if k in d: prefs[k]=d[k]
    req=URLRequest('http://127.0.0.1:8001/save-preferences',method='PUT',data=json.dumps(prefs).encode(),headers={'Content-Type':'application/json'})
    try:
        with urlopen(req,timeout=12) as r: return json.load(r)
    except HTTPError as e: raise HTTPException(422,'Check the numbers, roles and locations.') from e

def ask(text):
    global pending,decision
    decision=None
    pending={'id':secrets.token_hex(8),'text':text}
    try:
        while not cancel.wait(.25):
            if decision: return decision=='submit'
        return False
    finally:
        pending=None

def button(page,url):
    check(page,url)
    b=page.get_by_role('button',name=re.compile(r'^submit(?: my)? application$',re.I))
    if b.count()!=1 or not b.is_visible() or not b.is_enabled(): raise ValueError('No unique enabled Submit application button. Check the page.')
    return b

def simple(page,button,profile,pdf):
    # Fail closed on unrecognized controls, consent, custom questions or challenges.
    if page.frames[1:] or page.locator('[class*="captcha" i], [id*="captcha" i], [data-sitekey], [role=combobox], [role=checkbox], [contenteditable=true]').count():
        return False
    return button.evaluate("""(btn,v)=>{
      const f=btn.form || btn.closest('form');
      if(!f || !f.checkValidity() || new URL(f.action,location.href).origin!==location.origin) return false;
      if(document.querySelectorAll('form').length!==1) return false;
      const seen=new Set();
      for (const x of f.elements){
        if(x.type==='hidden'||x.type==='submit'||x.type==='button'||x.tagName==='FIELDSET') continue;
        if(x.type==='file'){
          if(x.files.length!==1 || x.files[0].name!==v.pdf || seen.has('pdf')) return false;
          seen.add('pdf');continue;
        }
        const k=x.id in v.fields ? x.id : x.name;
        if(!Object.hasOwn(v.fields,k) || !x.value || x.value.trim()!==v.fields[k] || seen.has(k)) return false;
        seen.add(k)
      }
      return seen.has('pdf') && seen.has('email') && seen.has('phone') &&
        (seen.has('name') || (seen.has('first_name') && seen.has('last_name')));
    }""",{'fields':dict(name=profile['name'],email=profile['email'],phone=profile['phone'],
        first_name=profile['name'].partition(' ')[0],last_name=profile['name'].partition(' ')[2]),'pdf':pdf.name})

def confirmed(page,url):
    return (urlsplit(page.url).netloc==urlsplit(url).netloc and
            page.locator('form:visible').count()==0 and bool(re.search(
            r'(thank you for applying|application (?:has been )?(?:submitted|received)|we (?:have )?received your application)',
            page.locator('body').inner_text(timeout=1500),re.I)))

def process(browser,job,pdf,profile,limit,automatic):
    global message
    url=job['apply_link']
    i=reserve(job,limit)
    page=None
    clicked=False
    sent=False
    note='Stopped before submission.'
    try:
        message='Preparing '+job['title']
        page=browser.new_page()
        page.set_default_timeout(6000)
        page.goto(url,wait_until='domcontentloaded',timeout=60000)
        page.locator('form').first.wait_for(state='attached',timeout=15000)
        check(page,url)
        if cancel.is_set(): return
        fill(page,url,profile,pdf)
        page.wait_for_timeout(1400)
        if cancel.is_set(): return
        try:
            ready=automatic and mode=='auto' and simple(page,button(page,url),profile,pdf)
        except Exception:
            ready=False
        if not ready:
            message='Review the open Chrome window. Use dashboard controls to continue.'
            if not ask(job['company']+' / '+job['title']+' / '+job['location']+' / '+pdf.name):
                return
        if cancel.is_set(): return
        b=button(page,url)
        if ready and (mode!='auto' or not simple(page,b,profile,pdf)):
            raise ValueError('Form changed. Rerun in review mode.')
        if cancel.is_set(): return
        clicked=True
        b.click(timeout=8000)
        for _ in range(35):
            page.wait_for_timeout(500)
            if confirmed(page,url):
                sent=True
                break
        note='Confirmation detected.' if sent else 'Check email or portal. No automatic retry.'
        if not sent: cancel.set()
    except Exception as exc:
        note=str(exc)[:180] if isinstance(exc,ValueError) else type(exc).__name__+' while processing form.'
        if clicked: cancel.set()
    finally:
        mark(i,'Applied' if sent else 'Unconfirmed' if clicked else 'Not sent',note)
        if page and not page.is_closed(): page.close()

def run(items,automatic):
    profile=call('my-profile')
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=False)
        try:
            for job,name in items:
                if cancel.is_set(): break
                prefs=call('my-preferences')
                if job['company'].casefold() in [x.casefold() for x in prefs['excluded_companies']]:
                    raise ValueError('Company excluded in preferences.')
                if name not in files(): raise ValueError('PDF missing. Refresh the dashboard.')
                pdf=PDF/name
                valid(pdf.read_bytes())
                process(browser,job,pdf,profile,int(prefs['daily_application_limit']),automatic)
        finally: browser.close()

def worker(fn,*args):
    global busy,message,mode
    try:
        fn(*args)
        if fn is run: message='Batch stopped or finished. Check the history below.'
    except Exception as exc:
        message=type(exc).__name__+' '+str(exc)[:210]
    finally:
        if fn is run: mode='review'
        busy=False

@app.post('/action',dependencies=[Depends(require_local)])
def action(d:dict):
    global busy,message,decision,mode
    a=d.get('action')
    with lock:
        if a=='stop':
            cancel.set()
            mode='review'
            return True
        if a in ('submit','skip'):
            if not pending or d.get('id')!=pending['id'] or decision: raise HTTPException(409,'No matching review.')
            decision=a
            return True
        if busy: raise HTTPException(409,'Wait for the current task.')
        if a=='mode':
            mode='auto' if d.get('auto') is True else 'review'
            return True
        if a=='status' and d.get('status') in statuses:
            mark(int(d['id']),d['status'],'Updated manually')
            return True
        if a=='manual' and d.get('key') in jobs:
            try:
                i=reserve(jobs[d['key']],10**8)
                mark(i,'Applied','Manually confirmed by user')
            except ValueError as e: raise HTTPException(409,str(e))
            return True
        if a=='score':
            keys=[k for k in d.get('keys',[]) if k in jobs]
            if not keys: raise HTTPException(400,'Find jobs first.')
            args=(score,list(dict.fromkeys(keys)))
        elif a=='find': args=(discover,)
        elif a=='draft' and d.get('key') in jobs: args=(draft,jobs[d['key']])
        elif a=='run' and d.get('approved') is True and d.get('mode')==mode:
            items=[(jobs[x['key']],x['pdf']) for x in d['items'] if x.get('key') in jobs and supported(jobs[x['key']]) and x.get('pdf') in files()]
            if not items or len(items)!=len(d['items']): raise HTTPException(400,'Check selected jobs and PDFs.')
            if mode=='auto' and any(j.get('analysis',{}).get('eligibility')=='Not Eligible' for j,_ in items):
                raise HTTPException(400,'Remove ineligible jobs from automatic mode.')
            args=(run,items,mode=='auto')
        else: raise HTTPException(400,'Refresh and check the selected action.')
        cancel.clear()
        busy=True
        message='Working…'
        threading.Thread(target=worker,args=args,daemon=True).start()
        return True

@app.get('/assets/{name}')
def asset(name:str):
    if name not in ['react.js','react-dom.js','desk111.js','desk111.css']:raise HTTPException(404)
    p=Path(__file__).with_name(name)
    if not p.exists(): raise HTTPException(404)
    return Response(p.read_bytes(),media_type='text/css' if name.endswith('css') else 'application/javascript')

if __name__=='__main__':
    if not all(Path(__file__).with_name(n).exists() for n in ['react.js','react-dom.js']):
        from setup_applypilot10 import install
        install()
    import uvicorn
    threading.Timer(1.5,lambda:webbrowser.open('http://'+HOST)).start()
    uvicorn.run(app,host='127.0.0.1',port=8031,access_log=False)
