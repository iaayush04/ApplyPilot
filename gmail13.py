"""Read-only Gmail import. Email content never enters the submission pipeline."""
import os, json, re, base64
from email import policy, message_from_bytes
from email.utils import parseaddr
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from datetime import datetime
from backend.services import feeds111 as feeds

HOME=Path(os.getenv('LOCALAPPDATA',Path.home()))/'ApplyPilot'
TOKEN=HOME/'gmail13.dat'
SCOPES=['https://www.googleapis.com/auth/gmail.readonly']
DOMAINS={'linkedin.com':'LinkedIn','indeed.com':'Indeed','indeed.co.in':'Indeed',
         'indeedmail.com':'Indeed','internshala.com':'Internshala'}
TAGS={'Rejection':r'unfortunately|not selected|not (?:be )?(?:moving|proceeding)|regret to inform|unsuccessful',
      'Interview':r'interview','Assessment':r'assessment|coding test|online test',
      'Shortlist':r'shortlist','Receipt':r'application received|received your application|thank you for applying|thanks for applying|application submitted'}

def platform(host):
    return next((v for k,v in DOMAINS.items() if host==k or host.endswith('.'+k)),None)

def canonical(url):
    try:
        u=urlsplit(url)
        if u.scheme!='https' or not u.hostname or u.netloc.lower()!=u.hostname or '\\' in url:return
        src=platform(u.hostname)
        if src=='LinkedIn':
            m=re.fullmatch(r'/(?:comm/)?jobs/view/(?:[\w%-]+-)?(\d+)/?',u.path)
            if m:return src,'https://www.linkedin.com/jobs/view/'+m[1]
        if src=='Indeed':
            q=parse_qs(u.query)
            k=(q.get('jk') or q.get('vjk') or [''])[0]
            if re.fullmatch('[a-zA-Z0-9_-]{6,64}',k):return src,'https://in.indeed.com/viewjob?jk='+k
        if src=='Internshala' and re.fullmatch(r'/(?:internship|job)/detail/[\w-]+/?',u.path):
            return src,'https://internshala.com'+u.path.rstrip('/')
    except ValueError:pass

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]
        self.link=None
    def handle_starttag(self,tag,attrs):
        if tag=='a':
            self.link=canonical(dict(attrs).get('href') or '')
            self.text=[]
    def handle_data(self,t):
        if self.link:self.text.append(t)
    def handle_endtag(self,tag):
        if tag=='a' and self.link:
            self.links.append((*self.link,' '.join(' '.join(self.text).split())[:160]))
            self.link=None

def parse(data,p):
    msg=message_from_bytes(base64.urlsafe_b64decode(data['raw']+'==='),policy=policy.default)
    sub=' '.join(str(msg.get('subject','')).split())[:200]
    sender=platform(parseaddr(str(msg.get('from','')))[1].lower().split('@')[-1])
    link='https://mail.google.com/mail/u/0/#all/'+data['id']
    date=datetime.fromtimestamp(int(data['internalDate'])/1000,feeds.IST).strftime('%d %b %H:%M')
    snippet=' '.join(data.get('snippet','').split())[:165]
    if re.search(r'\b(?:verification|security|one.time|login|sign.in|password|otp|passcode|new device|authentication|verify your|two.factor|access code|pin code)\b',sub+' '+snippet,re.I):return
    if re.search(r'\b(?:recently posted|people viewed your profile|new messages?|you may know|reacted to this post|popular in your network)\b',sub,re.I):return
    sub=re.sub(r'\b\d{4,8}\b','[number]',sub)
    tag=next((k for k,v in TAGS.items() if re.search(v,sub+' '+snippet,re.I)),None)
    if tag:
        yield ('Updates',date+' · Possible '+tag+' · '+sub,link,'Verify details in Gmail')
    if not sender:return
    parser=Links()
    for part in msg.walk():
        if part.is_attachment() or part.get_content_type() not in ('text/html','text/plain'):continue
        body=part.get_content()[:800000]
        if part.get_content_type()=='text/html':parser.feed(body)
        else:
            for url in re.findall(r'https://[^\s<>"]+',body):
                pair=canonical(url.rstrip('.,)'))
                if pair:parser.links.append((*pair,''))
    found=False
    for src,url,title in parser.links:
        title=re.sub(r'\b\d{4,8}\b','[number]',title)
        if src!=sender:continue
        if not title or re.fullmatch(r'(view|apply|see|check).{0,24}',title,re.I):
            title=urlsplit(url).path.split('/')[-1].replace('-',' ') if src=='Internshala' else sub
        if not feeds.roles(title,p) or re.search(r'\b(senior|sr|lead|director|principal|staff)\b',title,re.I) and p['max_experience']<=1:continue
        typ=feeds.job_type(dict(title=title))
        if typ!='Unspecified' and typ not in p['job_types']:continue
        found=True
        yield ('Manual',src+' · '+title,url,'Alert received '+date+' IST · '+typ+' · Check company, location, pay and registration')
    if not found and not tag and re.search(r'job|intern|hiring|vacanc|career|opening',sub,re.I):
        yield ('Other alerts',sender+' · '+sub,link,date+' IST · No matching direct link extracted')

def sync(p,interactive=False):
    import win32crypt, requests
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    HOME.mkdir(exist_ok=True)
    if interactive:
        path=HOME/'credentials.json'
        if not path.exists():raise SystemExit('Save your Google Desktop client JSON at '+str(path))
        flow=InstalledAppFlow.from_client_secrets_file(str(path),SCOPES,autogenerate_code_verifier=True)
        creds=flow.run_local_server(host='127.0.0.1',port=0,prompt='consent')
    else:
        raw=win32crypt.CryptUnprotectData(TOKEN.read_bytes(),None,None,None,0)[1]
        creds=Credentials.from_authorized_user_info(json.loads(raw),SCOPES)
    if not creds.valid:creds.refresh(Request())
    if not creds.refresh_token:raise RuntimeError('Reconnect Gmail')
    tmp=TOKEN.with_suffix('.tmp')
    tmp.write_bytes(win32crypt.CryptProtectData(creds.to_json().encode(),'ApplyPilot',None,None,None,0))
    tmp.replace(TOKEN)
    def get(path,**params):
        res=requests.get('https://gmail.googleapis.com/gmail/v1/users/me/'+path,params=params,
                         headers={'Authorization':'Bearer '+creds.token},timeout=18,allow_redirects=False)
        res.raise_for_status()
        return res.json()
    account=get('profile')['emailAddress']
    print('Gmail connected:',account)
    rows={}
    q='newer_than:7d -in:sent -in:drafts {from:linkedin.com from:indeed.com from:indeed.co.in from:indeedmail.com from:internshala.com subject:interview subject:shortlisted subject:assessment subject:application subject:"coding test" subject:"thank you for applying"}'
    page=get('messages',q=q,maxResults=80)
    if page.get('nextPageToken'):rows['cap']=('Issues','Gmail scan limited to 80 recent messages','','Narrow alerts if needed')
    for m in page.get('messages',[]):
        try:
            for row in parse(get('messages/'+m['id'],format='raw'),p):rows.setdefault(row[2],row)
        except Exception as e:rows[m['id']]=('Issues','Unreadable message','','Check Gmail · '+type(e).__name__)
    return list(rows.values())
