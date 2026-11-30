import os,json,re,hashlib
from datetime import date,datetime
from dateutil.parser import parse
from tracker import load,save,now,normalize,compare,notify,KINDS
from llm_extractor import pages,call

def validate(result,text,c,url):
    year=int(c.get('year') or re.search(r'20\d\d',c['name']).group())
    edition=result.get('edition_evidence','')
    if not edition or edition not in text or str(year) not in edition: raise ValueError('Edition not verified')
    found={}; conflicts=set()
    for item in result.get('items',[]):
        try:
            kind=item['kind']; cycle=item['cycle'].strip().lower(); evidence=item['evidence']; ce=item.get('cycle_evidence','')
            if kind not in KINDS or not re.fullmatch(r'[a-z0-9 _-]{1,40}',cycle) or not evidence or evidence not in text: continue
            if cycle!='single' and (not ce or ce not in text or cycle not in ce.lower()): continue
            if c['track']=='main' and re.search(r'workshop|poster|demo|tutorial',evidence,re.I): continue
            d=date.fromisoformat(item['date'])
            if d.year not in ({year-1,year} if kind in ('paper','abstract') else {year}): continue
            # Require date evidence to independently parse to the same calendar date.
            from tracker import DATE
            candidates=re.findall(DATE,evidence,re.I)
            if not candidates or not any(parse(x).date()==d for x in candidates): continue
            clock=item.get('time'); zone=item.get('timezone') or c.get('timezone')
            if not zone: continue
            if clock and clock not in evidence: continue
            if item.get('timezone') and item['timezone'] not in text and not (zone=='AoE' and 'anywhere on earth' in text.lower()): continue
            v={'date':d.isoformat(),'time':clock,'timezone':zone,'utc':normalize(d.isoformat(),zone,clock),'source':url,'evidence':evidence,'edition_evidence':edition,'cycle_evidence':ce,'cycle':cycle,'kind':kind,'timezone_assumed':not bool(item.get('timezone'))}
            key=cycle+'|'+kind
            if key in found and found[key]['utc']!=v['utc']: conflicts.add(key)
            found[key]=v
        except (ValueError,KeyError,TypeError,AttributeError): continue
    return {k:v for k,v in found.items() if k not in conflicts}

def run():
    configs=load('conferences.json',[]); state=load('state_v2.json',{}); history=load('history_v2.json',[])
    model=os.getenv('GEMINI_MODEL','gemini-3.5-flash-lite'); fallback=os.getenv('GEMINI_FALLBACK_MODEL','')
    for c in configs:
        entry=state.setdefault(c['id'],{'deadlines':{},'cache':{}}); entry['checked']=now(); errors=[]; merged={}; conflicts=set()
        for url,text,error in pages(c):
            if error: errors.append(error); continue
            digest=hashlib.sha256(json.dumps([text,c,model,fallback,'v2.0'],sort_keys=True).encode()).hexdigest()
            try:
                cached=entry['cache'].get(url,{})
                if cached.get('hash')==digest: found=cached['found']
                else:
                    try: found=validate(call(text,c,model),text,c,url)
                    except Exception: found={}
                    if not found and fallback: found=validate(call(text,c,fallback),text,c,url)
                    if not found: raise ValueError('No verified deadlines')
                    entry['cache'][url]={'hash':digest,'found':found}
                for k,v in found.items():
                    if k in merged and merged[k]['utc']!=v['utc']: conflicts.add(k)
                    merged[k]=v
            except Exception as e: errors.append(url+': '+type(e).__name__)
        for k in conflicts: merged.pop(k,None)
        if conflicts: errors.append('Conflicting deadlines: '+', '.join(sorted(conflicts)))
        entry['status']='ok' if merged and not errors else ('partial' if merged else 'error'); entry['error']='; '.join(errors) or ('' if merged else 'No verified deadlines')
        for k,v in merged.items():
            old=entry['deadlines'].get(k); change=compare(old,v)
            if change=='review' or (old and old['utc']!=v['utc'] and (old.get('timezone_assumed') or v.get('timezone_assumed')) and old['timezone']!=v['timezone']): continue
            if change:
                eid=hashlib.sha256(json.dumps([c['id'],k,(old or {}).get('utc'),v['utc']]).encode()).hexdigest()
                if not any(h['id']==eid for h in history): history.append({'id':eid,'conference':c['id'],'kind':k,'change':change,'old':old,'new':v,'observed':now(),'notified':not bool(old) and not entry.get('initialized')})
            entry['deadlines'][k]=v
        if merged: entry['initialized']=True
        save('state_v2.json',state); save('history_v2.json',history)
    for h in history:
        if h['change'] not in ('extended','announced') or h['notified']: continue
        try: h['notified']=notify(f"{h['conference']} — {h['kind']} {h['change']}\n{(h['old'] or {}).get('date','New')} → {h['new']['date']}\n{h['new']['source']}")
        except Exception as e: print('Notification failed:',type(e).__name__)
        save('history_v2.json',history)
if __name__=='__main__': run()
