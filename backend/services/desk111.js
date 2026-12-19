'use strict';
const h=React.createElement, {useState:state,useEffect:effect}=React;
const pages=['Overview','Jobs','Applications','Resumes','Settings'];
function box(cls,...xs){return h('div',{className:cls},...xs)}
function text(t){return h('p',null,t)}
function btn(t,f,cls='',disabled=false){return h('button',{className:cls,onClick:f,disabled},t)}
function chip(t,good=false){return h('span',{className:good?'chip ok':'chip'},t)}
function select(value,values,change,label){return h('select',{value,'aria-label':label,onChange:e=>change(e.target.value)},...values.map(x=>h('option',{key:x,value:x},x||label)))}
function checkbox(t,checked,fn,disabled=false){return h('label',null,h('input',{type:'checkbox',checked,onChange:e=>fn(e.target.checked),disabled}),t)}
function link(j){return h('a',{href:j.apply_link||j.link,target:'_blank',rel:'noopener noreferrer'},j.title+' ↗')}
async function api(path,body){
 const r=await fetch('/'+path,{cache:'no-store',method:body?'POST':'GET',headers:{'X-ApplyPilot':window.deskToken,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});
 if(!r.ok){let detail;try{detail=(await r.json()).detail}catch{} throw Error(detail||'Check that the backend is running on port 8001.')}
 return path.startsWith('pdf?')?r.blob():r.json()
}
function App(){
 const [s,set]=state(null),[tab,go]=state('Overview'),[err,error]=state(''),[prefs,configure]=state(null),[dark,theme]=state(localStorage.theme==='dark'),[q,search]=state(''),[company,co]=state(''),[loc,where]=state(''),[kind,type]=state(''),[chosen,choose]=state({}),[pdfs,pick]=state({}),[preview,show]=state(null),[ack,approve]=state(false),[status,filter]=state(''),[online,connected]=state(false);
 effect(()=>{let live=true,t;async function refresh(){try{let d=await api('state');if(live){set(d);connected(true)}}catch{connected(false)}finally{if(live)t=setTimeout(refresh,1550)}}refresh();return()=>{live=false;clearTimeout(t)}},[]);
 effect(()=>{api('preferences').then(configure).catch(e=>error(e.message))},[]);
 effect(()=>{document.body.classList.toggle('dark',dark);localStorage.theme=dark?'dark':'light'},[dark]);
 async function act(action,args={}){try{error('');await api('action',{action,...args});set(await api('state'))}catch(e){error(e.message)}}
 async function view(name){try{const b=await api('pdf?name='+encodeURIComponent(name));show({url:URL.createObjectURL(b),name})}catch(e){error(e.message)}}
 const [onlyNew,newOnly]=state(false);
 const state11=[state(""),state(""),state("")];
 if(!s)return box('status','Connecting to the local dashboard…');
 const entries=Object.entries(s.jobs), hist=s.history, busy=s.busy||!online;
 const applied=hist.filter(j=>!['Unconfirmed','Not sent'].includes(j.status)), today=hist.filter(j=>j.stamp.startsWith(s.today)&&j.status!=='Not sent').length;
 const [source,src]=state11[0], [career,stage]=state11[1], [age,days]=state11[2];
 const visible=entries.filter(([,j])=>!onlyNew||j.new111).filter(([k,j])=>(!source||j.source===source)&&(!career||(career==='Early career'?j.early11:career==='2027 mentioned'?j.batch11:j.type11===career))&&(!age||j.epoch111!=null&&Date.now()/1000-j.epoch111>=0&&Date.now()/1000-j.epoch111<=Number(age)*86400)).filter(([k,j])=>(j.company+' '+j.title+' '+j.location).toLowerCase().includes(q.toLowerCase())&&(!company||company===j.company)&&(!loc||loc===j.location)&&(!kind||(kind==='Direct'?j.direct:kind==='Manual'?!j.direct:j.analysis?.match_score!=null&&j.analysis.match_score>=(prefs?.minimum_match_score??70)&&j.analysis.eligibility!=='Not Eligible')));
 const options=field=>['',...new Set(entries.map(([,j])=>j[field]).filter(Boolean))];
 const selection=entries.filter(([k])=>chosen[k]);
 function start(){
   if(!selection.length||!ack)return error('Check eligibility and select at least one application.');
   if(selection.some(([k])=>!s.files.includes(pdfs[k])))return error('Select a reviewed PDF for every job.');
   if(!confirm((s.mode==='auto'?'Allow automatic submission for these jobs?':'Open and fill these jobs for review?')+'\n'+selection.map(([k,j])=>j.company+' / '+j.title+' / '+pdfs[k]).join('\n')))return;
   act('run',{mode:s.mode,approved:true,items:selection.map(([key])=>({key,pdf:pdfs[key]}))});approve(false);choose({})
 }
 function card([k,j]){
   const a=j.analysis,old=hist.find(x=>x.jobkey===k&&x.status!=='Not sent'),file=pdfs[k]||'',draft=s.latest[k];
   return h('article',{key:k},box('between',box('job',box('logo',j.company[0].toUpperCase()),box('',h('h2',null,link(j)),text(j.company+' · '+j.location+' · '+j.source))),box('flex',chip(old?.status||(j.direct?'Direct form':'Manual link'),j.direct&&!old),a?chip(a.match_score==null?'Unscored':a.match_score+'% skills',a.match_score!=null&&a.match_score>=(prefs?.minimum_match_score??70)&&a.eligibility!=='Not Eligible'):null)),
   box('tags',j.new111&&chip('New since last search',true),j.early11&&chip('Early career',true),j.batch11&&chip('2027 mentioned'),j.type11&&j.type11!=='Unspecified'&&chip(j.type11),j.posted?chip('Published '+j.posted):chip('Posting date unavailable'),j.updated111&&chip('Updated '+j.updated111),typeof j.pay11==='string'&&j.pay11&&chip(j.pay11)),
   a&&h('details',null,h('summary',null,a.eligibility+' · '+a.experience_required),text('Matched — '+(a.matched_skills||[]).join(', ')),text('Missing — '+(a.missing_skills||[]).join(', ')),text(a.recommendation)),
   j.issue&&text('Scoring error — '+j.issue),
   box('tools flex',btn('Score',()=>act('score',{keys:[k]}),'',busy),btn('Draft PDF',()=>act('draft',{key:k}),'',busy),
   draft&&btn('View draft',()=>view(draft),'link'),
   j.direct&&!old&&select(file,['',...s.files],v=>{pick({...pdfs,[k]:v});approve(false)},'Choose reviewed PDF'),
   file&&btn('Preview',()=>view(file),'link'),
   !old&&(j.direct?checkbox('Select',!!chosen[k],v=>{choose({...chosen,[k]:v});approve(false)},busy):btn('Log as applied',()=>{if(confirm('Have you already submitted this job on the employer site?'))act('manual',{key:k})},'',busy))))
 }
 const count=f=>entries.filter(([,j])=>f(j)).length;
 const pill=(label,active,fn)=>btn(label,fn,active?'active':'');
 const jobs=box('',box('pills',
 pill('All · '+entries.length,!career&&!age&&!onlyNew,()=>{stage('');days('');newOnly(false);co('');where('');src('');type('');search('')}),
 pill('Internships · '+count(j=>j.type11==='Internship'),career==='Internship',()=>stage(career==='Internship'?'':'Internship')),
 pill('Latest 24h',age==='1',()=>days(age==='1'?'':'1')),
 pill('Last 3 days',age==='3',()=>days(age==='3'?'':'3')),
 pill('Last 7 days',age==='7',()=>days(age==='7'?'':'7')),
 pill('New since last search · '+count(j=>j.new111),onlyNew,()=>newOnly(!onlyNew))),
 box('jump',h('small',null,'More searches in India  ·  '),
 ...[['LinkedIn internships','https://www.linkedin.com/jobs/search/?keywords=Software%20Engineering%20Intern&location=India&f_TPR=r86400&sortBy=DD'],['Indeed latest jobs','https://in.indeed.com/jobs?q=software+engineer+fresher&l=India&fromage=1&sort=date'],['Internshala','https://internshala.com/internships/computer-science-internship/'],['Unstop','https://unstop.com/internships'],['Naukri','https://www.naukri.com/software-engineer-fresher-jobs']].map(([t,u])=>h('a',{key:t,href:u,target:'_blank',rel:'noopener noreferrer'},t+' ↗'))),
 s.reports?.length>0&&h('section',null,h('details',null,h('summary',null,'Source report · '+s.reports.length+' groups'),box('sources',...s.reports.map(r=>box('source',h('strong',null,r.board),text(r.source),r.error&&box('error',r.error),text(r.matches+' candidates / '+r.count+' fetched')))),text('Counts are before duplicate removal. SmartRecruiters scans up to three pages in India. Himalayas dates describe updates, not publication.'))),
 box('flex',select(source,options('source'),src,'All sources'),select(career,['','Early career','Internship','Full-time','2027 mentioned'],stage,'All levels'),select(age,['','1','3','7','14','30'],days,'Any age'),text('Age in days · newest published first. Undated jobs appear under Any age.'),btn('Clear filters',()=>{newOnly(false);src('');stage('');days('');co('');where('');type('');search('')},'link')),
 box('flex',h('input',{className:'wide',placeholder:'Search roles and locations',value:q,onChange:e=>search(e.target.value)}),select(company,options('company'),co,'All companies'),select(loc,options('location'),where,'All locations'),select(kind,['','Direct','Manual','Above threshold'],type,'All listings')),
 box('between',h('h2',null,visible.length+' listings'),btn('Score visible jobs',()=>act('score',{keys:visible.map(x=>x[0])}),'link',busy||!visible.length)),
 visible.length?visible.map(card):h('section',null,text(entries.length?'Clear your filters to see more listings.':'Choose Find jobs to check internships and recent postings. The first search establishes a baseline.')),
 h('section',null,h('h2',null,'Application queue · '+selection.length),...selection.map(([k,j])=>box('between',text(j.title+' · '+(pdfs[k]||'PDF needed')),btn('Remove',()=>{choose({...chosen,[k]:false});approve(false)},'link'))),
 text('Check the job location, eligibility, compensation, work authorization and the attachment. Sites may save details immediately. Skill scores alone do not verify eligibility.'),
 checkbox('Automatic submission for this batch',s.mode==='auto',v=>{approve(false);act('mode',{auto:v})},busy),
 text(s.mode==='auto'?'Selected simple forms may submit immediately. Additional questions pause for review.':'Review each form in Chrome before approving it here.'),
 checkbox('I verified the roles, PDFs and permission to automate these forms.',ack,approve,busy),
 box('tools',btn(s.mode==='auto'?'Start automatic batch':'Start review',start,'primary',busy||!ack||!selection.length))));
 const log=box('',h('section',null,h('h2',null,'Current status distribution'),...s.statuses.map(label=>{let n=hist.filter(x=>x.status===label).length;return box('',box('between',btn(label,()=>filter(status===label?'':label),'link'),String(n)),box('bar',h('div',{style:{width:(100*n/(hist.length||1))+'%'}})))})),
 select(status,['',...s.statuses],filter,'All statuses'),text('Unconfirmed attempts block repeat submissions. Verify with the employer before marking Not sent.'),
 ...hist.filter(j=>!status||status===j.status).map(j=>h('article',{key:j.id},box('between',link(j),select(j.status,s.statuses,v=>{if(!busy&&confirm('Change this entry to '+v+'?'))act('status',{id:j.id,status:v})},'Status')),text(j.company+' · '+j.stamp.slice(0,16).replace('T',' ')+' IST · '+j.note))));
 const library=box('',text('PDFs from generated_resumes on this computer.'),...s.files.map(n=>h('article',{key:n},box('between',h('strong',null,n),btn('Preview',()=>view(n))))));
 const settings=prefs?h('section',null,h('h2',null,'Saved search and limits'),text('Separate list values with commas. Salary and stipend are saved preferences. Confirm actual pay on each listing.'),
 h('form',{onSubmit:async e=>{e.preventDefault();const out={};for(let [k,v] of new FormData(e.target)){out[k]=Array.isArray(prefs[k])?v.split(',').map(x=>x.trim()).filter(Boolean):Number(v)}try{await api('preferences',out);configure(await api('preferences'));error('');alert('Saved. Use Find jobs to refresh listings.')}catch(e){error(e.message)}}},box('grid',...Object.entries({preferred_roles:'Roles',preferred_locations:'Locations',excluded_companies:'Excluded companies',minimum_salary:'Annual salary floor (INR)',minimum_stipend:'Monthly stipend floor (INR)',minimum_match_score:'Skill threshold (%)',daily_application_limit:'Applications per day',max_experience:'Maximum required experience (years)'}).map(([k,label])=>h('label',{key:k},label,Array.isArray(prefs[k])?h('textarea',{name:k,rows:3,defaultValue:prefs[k].join(', ')}):h('input',{type:'number',name:k,required:true,min:k==='daily_application_limit'?1:0,max:k==='minimum_match_score'?100:undefined,defaultValue:prefs[k]})))),box('tools',h('button',{className:'primary',disabled:busy},'Save preferences')))):text('Start the backend on port 8001 and refresh this page.');
 const stats=box('stats',...[['Discovered',s.total],['Filtered jobs',entries.length],['Applications',applied.length],['Interviews',hist.filter(j=>j.status==='Interview').length]].map(([l,n])=>box('stat',h('small',null,l),h('strong',null,n.toLocaleString()),h('i'))));
 return box('',h('aside',null,h('b',null,h('svg',{viewBox:'0 0 32 32'},h('rect',{width:32,height:32,rx:9,fill:'#776cf8'}),h('path',{d:'M5 15 27 6 18 27 14 18 23 10 12 16Z',fill:'white'})),'ApplyPilot'),...pages.map(p=>btn(p,()=>go(p),tab===p?'on':'')),h('small',null,'LOCAL WORKSPACE · IST'),btn(dark?'Light mode':'Dark mode',()=>theme(!dark))),
 h('main',null,h('header',null,box('',h('h1',null,tab==='Overview'?'Jobs & internships':tab),text(today+' / '+(prefs?.daily_application_limit??'—')+' daily slots used · '+(s.mode==='auto'?'Automatic batch':'Review mode'))),box('flex',busy&&btn('Stop batch',()=>act('stop'),'danger'),btn('Find jobs',()=>{choose({});approve(false);co('');where('');type('');search('');newOnly(false);src('');stage('');days('');go('Overview');act('find')},'primary',busy))),
 tab==='Overview'&&stats,box('status',online?s.message:'Disconnected. Check port 8031.'),err&&box('error',err),
 s.pending&&h('section',{className:'review'},h('h2',null,'Review in Chrome'),text(s.pending.text),text('Complete missing fields. Submit only once using this dashboard.'),box('flex',btn('Submit this application',()=>{if(confirm('Send this application now?'))act('submit',{id:s.pending.id})},'primary'),btn('Skip and close',()=>act('skip',{id:s.pending.id})))),
 ({Overview:jobs,Jobs:jobs,Applications:log,Resumes:library,Settings:settings})[tab]),
 preview&&box('overlay',box('dialog',box('between',preview.name,btn('Close',()=>{URL.revokeObjectURL(preview.url);show(null)})),h('iframe',{src:preview.url,title:'Resume preview'}))))
}
ReactDOM.createRoot(document.getElementById('app')).render(h(App));
