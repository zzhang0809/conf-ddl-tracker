import json, os, re, hashlib, smtplib, ssl
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from email.message import EmailMessage
import requests
from bs4 import BeautifulSoup
from dateutil.parser import parse
ROOT=Path(__file__).parent
DATA=ROOT/'data'
KINDS={'abstract':r'abstract (?:submission|registration|deadline)','paper':r'(?:full |regular )?paper submission|submission deadline','notification':r'(?:author |acceptance )?notification','camera_ready':r'camera[ -]ready'}
DATE=r'\b(?:\d{4}-\d{2}-\d{2}|(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?\s+\d{1,2}(?:st|nd|rd|th)?[,]?\s+\d{4}|\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.?\s+\d{4})\b'
def load(name, default):
 p=DATA/name; return json.loads(p.read_text()) if p.exists() else default
def save(name,obj):
 p=DATA/name; tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n'); tmp.replace(p)
def now(): return datetime.now(timezone.utc).isoformat()
def normalize(date, zone, clock=None):
 tz=timezone(timedelta(hours=-12)) if zone=='AoE' else ZoneInfo(zone)
 d=parse(date).date(); t=datetime.strptime(clock or '23:59','%H:%M').time()
 return datetime.combine(d,t,tz).astimezone(timezone.utc).isoformat()
def extract(html,c):
 soup=BeautifulSoup(html,'html.parser')
 for x in soup.select('script,style,del,s,strike,nav,footer'): x.decompose()
 blocks=soup.select(c.get('selector','tr, li, p, dd'))
 found={}; ambiguous=set()
 for b in blocks:
  line=' '.join(b.stripped_strings)
  if re.search(r'workshop|tutorial|poster|demo|doctoral',line,re.I) and c['track']=='main': continue
  kinds=[k for k,p in KINDS.items() if re.search(p,line,re.I)]
  if 'abstract' in kinds and 'paper' in kinds and not re.search(r'paper submission',line,re.I): kinds.remove('paper')
  dates=re.findall(DATE,line,re.I)
  if len(kinds)!=1 or len(dates)!=1: continue
  k=kinds[0]; zone=c.get('timezone','AoE')
  if re.search(r'\bAoE\b|anywhere on earth',line,re.I): zone='AoE'
  elif re.search(r'\bUTC\b',line): zone='UTC'
  elif re.search(r'\b(?:PST|PDT|EST|EDT|CET|CEST|GMT)\b',line): continue
  times=re.findall(r'\b([01]?\d|2[0-3]):([0-5]\d)\b',line)
  if len(times)>1 or re.search(r'\b(?:am|pm|noon|midnight)\b',line,re.I): continue
  clock=':'.join(times[0]).zfill(5) if times else None
  try: value=normalize(dates[0],zone,clock)
  except (ValueError,KeyError): continue
  item={'utc':value,'date':parse(dates[0]).date().isoformat(),'timezone':zone,'time':clock,'evidence':line,'source':c['url']}
  if k in found and found[k]['utc']!=value: ambiguous.add(k)
  found[k]=item
 return {k:v for k,v in found.items() if k not in ambiguous}
def compare(old,new):
 if not old: return 'announced'
 if old['utc']==new['utc']: return None
 if old['date']==new['date'] and (not old.get('time') or not new.get('time')): return 'review'
 return 'extended' if new['utc']>old['utc'] else 'earlier'
def notify(message):
 token=os.getenv('TELEGRAM_BOT_TOKEN'); chat=os.getenv('TELEGRAM_CHAT_ID')
 if token and chat:
  r=requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':message},timeout=30); r.raise_for_status(); return True
 if os.getenv('SMTP_HOST'):
  m=EmailMessage(); m['Subject']='Conference deadline update'; m['From']=os.environ['SMTP_FROM']; m['To']=os.environ['SMTP_TO']; m.set_content(message)
  with smtplib.SMTP_SSL(os.environ['SMTP_HOST'],int(os.getenv('SMTP_PORT','465')),context=ssl.create_default_context(),timeout=30) as s:
   s.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD']); s.send_message(m)
  return True
 return False
def run():
 configs=load('conferences.json',[]); state=load('state.json',{}); history=load('history.json',[])
 for c in configs:
  entry=state.setdefault(c['id'],{'deadlines':{}}); entry['checked']=now()
  try:
   r=requests.get(c['url'],timeout=30,headers={'User-Agent':'AcademicDeadlineTracker/1.0'}); r.raise_for_status(); found=extract(r.text,c)
   if not found: raise ValueError('No unambiguous deadlines extracted; check selector or page format')
   entry['status']='ok'; entry.pop('error',None); entry['missing']=sorted(set(KINDS)-set(found))
   for k,v in found.items():
    old=entry['deadlines'].get(k); change=compare(old,v)
    if change:
     event={'id':hashlib.sha256(json.dumps([c['id'],k,old,v],sort_keys=True).encode()).hexdigest(),'conference':c['id'],'kind':k,'change':change,'old':old,'new':v,'observed':now(),'notified':False}
     if not any(h['id']==event['id'] for h in history): history.append(event)
     if change=='review': continue
    entry['deadlines'][k]=v
  except Exception as e: entry['status']='error'; entry['error']=str(e)
 save('state.json',state); save('history.json',history)
 for h in history:
  if h['change'] not in ('extended','announced') or h['notified']: continue
  try:
   h['notified']=notify(f"{h['conference']} — {h['kind']} {h['change']}\n{(h['old'] or {}).get('date','New')} → {h['new']['date']} ({h['new']['timezone']})\n{h['new']['source']}")
  except Exception as e: print('Notification failed:',type(e).__name__)
  save('history.json',history)
if __name__=='__main__': run()
