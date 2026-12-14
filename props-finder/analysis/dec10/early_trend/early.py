import json,csv,glob,unicodedata
def norm(s): return unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower().replace('.','')
box={};stat={}
for f in sorted(glob.glob('box_*.json')):
    b=json.load(open(f)); gid=str(b['id'])
    a,h=b['awayTeam'],b['homeTeam']
    final=b['gameState'] in ('FINAL','OFF')
    stat[gid]=dict(state=b['gameState'],final=final,away=a['abbrev'],home=h['abbrev'],as_=a['score'],hs=h['score'],pt=b['periodDescriptor'].get('periodType'))
    pb=b.get('playerByGameStats',{})
    for side,opp in [('awayTeam','homeTeam'),('homeTeam','awayTeam')]:
        for grp in ['forwards','defense','goalies']:
            for p in pb.get(side,{}).get(grp,[]):
                box[(gid,str(p['playerId']))]=dict(team=b[side]['abbrev'],ha='home' if side=='homeTeam' else 'road',sog=p.get('sog'),ssa=p.get('saveShotsAgainst'),toi=p.get('toi'),name=p['name']['default'])
def grade(side,line,val):
    if val is None: return None
    if val==line: return 'P'
    return 'W' if ((val>line) if side.upper()=='OVER' else (val<line)) else 'L'
rows=[]
for r in csv.DictReader(open('/workspace/nhl-sog/majority/flags_log.csv')):
    if r['date']!='20261210': continue
    b=box.get((r['gameId'],r['nhl_id']),{})
    st=stat[r['gameId']]
    res=grade(r['side'],float(r['line']),b.get('sog')) if st['final'] else 'inprog'
    rows.append(dict(bucket='5+' if int(r['agrees_n'])>=5 else '4/7',n=r['agrees_n'],player=r['player'],team=b.get('team'),ha=b.get('ha'),game=r['game'],side=r['side'],line=r['line'],flags=r['flags'],clean=r['clean'],sog=b.get('sog'),toi=b.get('toi'),state=st['state'],res=res))
for r in csv.DictReader(open('/workspace/nhl-sog-papertests/challenger_picks.csv')):
    if r['date']!='20261210': continue
    b=box.get((r['gameId'],r['nhl_id']),{}); st=stat[r['gameId']]
    res=grade(r['side'],float(r['line']),b.get('sog')) if st['final'] else 'inprog'
    rows.append(dict(bucket='challenger',player=r['player'],team=b.get('team'),ha=b.get('ha'),game=r['game'],side=r['side'],line=r['line'],price=r['dk_price'],sog=b.get('sog'),toi=b.get('toi'),state=st['state'],res=res))
with open('early_rows.csv','w') as f:
    w=csv.DictWriter(f,fieldnames=sorted({k for r in rows for k in r})); w.writeheader(); w.writerows(rows)
for r in rows:
    print(r['bucket'],r.get('n',''),r['player'],r['team'],r['ha'],'|',r['game'],'|',r['side'],r['line'],r.get('price',''),'| flags',r.get('flags',''),r.get('clean',''),'| SOG',r['sog'],r['toi'],'|',r['state'],r['res'])
