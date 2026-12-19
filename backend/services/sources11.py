"""Extra public company boards. Reads are bounded and do not send candidate details."""
import json, re, html
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlsplit,urlencode,quote
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

def fetch(url):
    with urlopen(Request(url,headers={'Accept':'application/json','User-Agent':'ApplyPilot/11'}),timeout=18) as res:
        raw=res.read(30000001)
        if len(raw)>30000000: raise ValueError('Feed exceeds 30 MB')
        return json.loads(raw)

def smart_url(board):
    return 'https://api.smartrecruiters.com/v1/companies/'+quote(board,safe='')+'/postings'

@lru_cache(maxsize=100)
def smart_text(board,ident):
    obj=fetch(smart_url(board)+'/'+quote(ident,safe=''))
    sections=obj.get('jobAd',{}).get('sections',{})
    return ' '.join(str(sections.get(i,{}).get('text') or '') for i in
        ('jobDescription','qualifications','additionalInformation','companyDescription')).strip()

def description(j,txt):
    if not txt and j.get('source')=='SmartRecruiters' and j.get('ref11'):
        txt=smart_text(j['company'],j['ref11'])
        if not txt: raise ValueError('Description unavailable. Open the employer link.')
    return txt

def read_board(source,board):
    if not re.fullmatch(r'[A-Za-z0-9_-]+',board): raise ValueError('Check board identifier')
    rows=[]
    def push(title,loc,link,body='',date='',typ='',ident='',pay=''):
        u=urlsplit(link or '')
        if not title or u.scheme!='https' or not u.hostname or u.username or u.password: return
        rows.append(dict(company=board,title=title,location=loc or '',apply_link=link,
          source=source,description=body or '',posted=date or '',kind11=typ or '',ref11=ident,pay11=pay or '',extra11=True))
    if source=='Greenhouse':
        data=fetch('https://boards-api.greenhouse.io/v1/boards/'+board+'/jobs?content=true')
        for j in data['jobs']:
            push(j.get('title'),(j.get('location') or {}).get('name'),j.get('absolute_url'),j.get('content'),j.get('first_published'))
    elif source=='Ashby':
        data=fetch('https://api.ashbyhq.com/posting-api/job-board/'+board+'?includeCompensation=true')
        for j in data['jobs']:
            if j.get('isListed') is False: continue
            loc=' / '.join(filter(None,[j.get('location')]+[v.get('location') for v in j.get('secondaryLocations') or [] if isinstance(v,dict)]))
            if j.get('isRemote'): loc+=' (Remote)'
            push(j.get('title'),loc,j.get('jobUrl'),j.get('descriptionPlain') or j.get('descriptionHtml'),
                 j.get('publishedAt'),j.get('employmentType'),pay=(j.get('compensation') or {}).get('compensationTierSummary'))
    elif source=='SmartRecruiters':
        offset=0
        for _ in range(3):
            data=fetch(smart_url(board)+'?'+urlencode(dict(country='IN',limit=100,offset=offset)))
            items=data['content']
            for j in items:
                loc=j.get('location') or {}
                if str(loc.get('country','IN')).lower() not in ('in','india'): continue
                ident=str(j['id'])
                label=(loc.get('city') or '')+', India'+(' (Remote)' if loc.get('remote') else '')
                push(j.get('name'),label,'https://jobs.smartrecruiters.com/'+board+'/'+quote(ident,safe=''),
                     date=j.get('releasedDate'),typ=(j.get('typeOfEmployment') or {}).get('label'),ident=ident)
            offset+=len(items)
            if not items or offset>=data.get('totalFound',offset): break
    else: raise ValueError('Unknown source')
    return rows

def clean(s):
    return ' '+re.sub('[^a-z0-9]+',' ',s.lower().replace('bangalore','bengaluru').replace('gurgaon','gurugram').replace('full-stack','full stack')).strip()+' '

def matches(j,p):
    title=clean(j['title'])
    loc=clean(j['location'])
    if j['company'].lower() in [v.lower() for v in p['excluded_companies']]: return False
    if p['max_experience']<=1 and re.search(r' (senior|sr|staff|principal|director|manager|lead|iii|iv|architect) ',title): return False
    title=title.replace(' engineering ',' engineer ').replace(' software development engineer ',' software engineer ').replace(' sde ',' software engineer ').replace(' fullstack ',' full stack ').replace(' internship ',' intern ')
    if not any(clean(role) in title or (clean(role)==' sde intern ' and ' software engineer intern ' in title) for role in p['preferred_roles'] if role.strip()): return False
    remote=' remote ' in loc or ' remote ' in title
    if remote and 'Remote' not in p['work_modes']: return False
    if not (any(clean(c) in loc or clean(c) in title for c in p['preferred_locations'] if c.strip()) or remote and ' india ' in loc):return False
    return True

def annotate(j):
    title=clean(j['title'])
    typ=str(j.get('kind11') or '').lower().replace(' ','').replace('-','')
    j['type11']='Internship' if re.search(' (intern|internship|interns) ',title) or typ in ['intern','internship'] else {'fulltime':'Full-time','parttime':'Part-time','contract':'Contract'}.get(typ,'Unspecified')
    j['early11']=bool(j['type11']=='Internship' or re.search(r' (new grad|graduate|entry level|fresher|junior|early career|early careers|trainee|campus|apprentice|engineer i) ',title))
    body=re.sub(r'<[^>]+>',' ',html.unescape(j.get('description') or ''))
    j['batch11']=bool(re.search(r'(?:graduate|graduating|graduation|degree|class of|batch|campus).{0,55}2027|2027.{0,30}(?:grad|batch|campus)',j['title']+' '+body,re.I))
    try:
        date=datetime.fromisoformat(j['posted'].replace('Z','+00:00'))
        j['days11']=(datetime.now(timezone.utc).date()-date.date()).days
    except (KeyError,TypeError,ValueError,AttributeError): j['days11']=None
    return j

def expand(base,prefs,config=None):
    if config is None:config=json.loads(Path(__file__).with_name('sources11.json').read_text(encoding='utf-8-sig'))
    boards=list(dict.fromkeys((s,b) for s,ls in config.items() for b in ls))
    output=dict(base,jobs=list(base['jobs']),source_errors=list(base.get('source_errors',[])))
    reports=[dict(board='Existing backend',source='Greenhouse + Lever',count=base['total_jobs_found'],matches=len(base['jobs']),error=', '.join(str(e.get('company','Unknown')) for e in output['source_errors']))]
    def one(pair):
        src,b=pair
        try:
            rows=read_board(src,b)
            return rows,[j for j in rows if matches(j,prefs)],''
        except Exception as e:return [],[],str(e)[:110] or type(e).__name__
    with ThreadPoolExecutor(max_workers=3) as pool:
        for (src,b),(allrows,rows,error) in zip(boards,pool.map(one,boards)):
            output['total_jobs_found']+=len(allrows)
            output['jobs'].extend(rows)
            reports.append(dict(board=b,source=src,count=len(allrows),matches=len(rows),error=error))
            if error:output['source_errors'].append(dict(company=b,source=src,error=error))
    output['jobs']=[j for j in map(annotate,output['jobs']) if j['type11']=='Unspecified' or j['type11'] in prefs['job_types']]
    output['jobs'].sort(key=lambda j:(not j['early11'],not j['batch11'],j['days11'] if j['days11'] is not None else 99999))
    return output,reports
