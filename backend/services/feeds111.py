"""Extra public company boards. Reads are bounded and do not send candidate details."""
import json, re, html
from datetime import datetime, timezone, timedelta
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
    if source=='Himalayas':
        return remote_feed(board)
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
            push(j.get('title'),(j.get('location') or {}).get('name'),j.get('absolute_url'),j.get('content'),j.get('first_published') or j.get('first_published_at'))
    elif source=='Lever':
        data=fetch('https://api.lever.co/v0/postings/'+board+'?mode=json')
        for j in data:
            cat=j.get('categories') or {}
            loc=cat.get('location') or ''
            if str(j.get('workplaceType')).lower()=='remote': loc+=' (Remote)'
            body=' '.join([j.get('descriptionPlain') or j.get('description') or '']+[str(x.get('content') or '') for x in j.get('lists') or []]+[j.get('additionalPlain') or ''])
            push(j.get('text'),loc,j.get('applyUrl') or j.get('hostedUrl'),body,
                 typ=cat.get('commitment'),pay=(j.get('salaryDescriptionPlain') or '')[:150])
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


IST=timezone(timedelta(hours=5,minutes=30))
def parse_time(v):
    if not v: return None
    try:
        if isinstance(v,(int,float)):
            return datetime.fromtimestamp(v/1000 if v>1e11 else v,timezone.utc)
        dt=datetime.fromisoformat(str(v).replace('Z','+00:00'))
        # Date-only values have no reliable time for a rolling window.
        if not dt.tzinfo: return None
        return dt.astimezone(timezone.utc)
    except (ValueError,TypeError,OverflowError,OSError):return None

def remote_feed(query):
    data=fetch('https://himalayas.app/jobs/api/search?'+urlencode(dict(country='IN',q=query,sort='recent')))
    out=[]
    for j in data['jobs']:
        exp=parse_time(j.get('expiryDate'))
        if exp and exp<=datetime.now(timezone.utc):continue
        link=j.get('applicationLink') or ''
        if urlsplit(link).hostname not in ('himalayas.app','www.himalayas.app'):continue
        if not j.get('companyName') or not j.get('title'):continue
        latest=parse_time(j.get('pubDate'))
        out.append(dict(company=j['companyName'],title=j['title'],location='Remote · India search',
            source='Himalayas',apply_link=link,description=j.get('description') or '',
            updated111=latest.astimezone(IST).date().isoformat() if latest else '',
            posted='',kind11=j.get('employmentType') or '',extra11=True))
    return out

def clean(s):
    s=str(s).lower().replace('bangalore','bengaluru').replace('gurgaon','gurugram')
    return ' '+re.sub('[^a-z0-9]+',' ',s).strip()+' '

def job_type(j):
    t=clean(j['title'])
    kind=clean(j.get('kind11','')).strip().replace(' ','')
    if re.search(r' (interns?|internships?|co op|coop) ',t) or kind in ('intern','internship','internships','coop'):
        return 'Internship'
    return {'fulltime':'Full-time','parttime':'Part-time','contract':'Contract'}.get(kind,'Unspecified')

GROUPS=[
 ('software engineer','software developer','software engineering','software development','sde','swe','software programmer'),
 ('data engineer','data engineering','etl engineer','data platform'),
 ('data analyst','data analytics','business intelligence','bi analyst'),
 ('data scientist','data science'),
 ('ai engineer','artificial intelligence','agentic ai','generative ai','ai ml','machine learning','ml engineer','ml','genai','deep learning','ai','nlp','llm'),
 ('backend developer','backend engineer','back end','backend','python developer','python engineer','python'),
 ('react developer','react','frontend','front end','web development','web developer'),
 ('full stack developer','full stack','fullstack'),
 ('qa engineer','quality assurance','qa','sdet','software testing'),
 ('business analyst','business analysis')
]

def roles(title,p):
    t=clean(title)
    if re.search(r' (sales|marketing|recruiter|account executive|talent acquisition|human resources) ',t):
        return any(clean(r) in t for r in p['preferred_roles'] if clean(r) in (' sales ',' marketing ',' recruiter '))
    for role in p['preferred_roles']:
        r=clean(role).strip()
        if not r:continue
        if ' '+r+' ' in t:return True
        base=re.sub(r' (internship|intern)$','',r)
        for group in GROUPS:
            if base in group and any(' '+alias+' ' in t for alias in group):return True
        if base=='sde' and ' engineering intern ' in t and any(x in t for x in (' software ',' data ',' backend ',' web ',' platform ')):return True
    return False

def matches(j,p):
    title=clean(j['title'])
    loc=clean(j['location'])
    if j['company'].lower() in [v.strip().lower() for v in p['excluded_companies']]:return False
    if p['max_experience']<=1 and re.search(r' (senior|sr|staff|principal|director|manager|lead|iii|iv|architect|head) ',title):return False
    if job_type(j) not in list(p['job_types'])+['Unspecified']:return False
    if not roles(j['title'],p):return False
    remote=' remote ' in loc or ' remote ' in title
    if remote and 'Remote' not in p['work_modes']:return False
    if ' hybrid ' in loc and 'Hybrid' not in p['work_modes']:return False
    return any(clean(c) in loc or clean(c) in title for c in p['preferred_locations'] if c.strip()) or (remote and ' india ' in loc)

def annotate(j,now=None):
    now=now or datetime.now(timezone.utc)
    title=clean(j['title'])
    j['type11']=job_type(j)
    j['early11']=j['type11']=='Internship' or bool(re.search(r' (new grad|graduate|entry level|fresher|junior|early career|early careers|trainee|campus|apprentice|engineer i) ',title))
    body=re.sub(r'<[^>]+>',' ',html.unescape(j.get('description') or ''))
    j['batch11']=bool(re.search(r'(?:graduate|graduating|graduation|degree|class of|batch|campus).{0,55}2027|2027.{0,30}(?:grad|batch|campus)',j['title']+' '+body,re.I))
    dt=parse_time(j.get('posted'))
    if dt and dt>now:dt=None
    j['posted']=dt.astimezone(IST).strftime('%d %b %Y · %H:%M IST') if dt else ''
    j['epoch111']=int(dt.timestamp()) if dt else None
    j['days11']=(now-dt).total_seconds()/86400 if dt else None
    return j

def expand(base,prefs,config=None):
    if config is None:config=json.loads(Path(__file__).with_name('boards111.json').read_text(encoding='utf-8-sig'))
    boards=list(dict.fromkeys((s,b) for s,ls in config.items() for b in ls if s!='Himalayas' or 'Remote' in prefs['work_modes']))
    output=dict(base,jobs=list(base['jobs']),source_errors=list(base.get('source_errors',[])))
    reports=[]
    unique=set()
    def one(pair):
        src,b=pair
        try:
            rows=read_board(src,b)
            return rows,[j for j in rows if matches(j,prefs)],''
        except Exception as e:return [],[],str(e)[:110] or type(e).__name__
    with ThreadPoolExecutor(max_workers=4) as pool:
        for (src,b),(rows,kept,error) in zip(boards,pool.map(one,boards)):
            unique.update(j['apply_link'] for j in rows)
            output['jobs'].extend(kept)
            reports.append(dict(board=b,source=src,count=len(rows),matches=len(kept),error=error))
            if error:output['source_errors'].append(dict(company=b,source=src,error=error))
    output['total_jobs_found']+=len(unique)
    now=datetime.now(timezone.utc)
    output['jobs']=[annotate(j,now) for j in output['jobs']]
    output['jobs'].sort(key=lambda j:(-(j['epoch111'] or 0),not j['early11'],j['company']))
    return output,reports
