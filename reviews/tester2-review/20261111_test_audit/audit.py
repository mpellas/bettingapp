import csv,math
import openpyxl
from collections import defaultdict
N='/workspace/nhl-sog/'
g=[x for x in csv.DictReader(open(N+'majority/graded_sides.csv')) if x['result'] in('W','L')]
cache={}
def sheet(lid):
    if lid not in cache:
        ws=openpyxl.load_workbook(N+'sheets/'+lid.replace('_','_D_',1)+'_picks.xlsx',read_only=True)['Picks']
        rows=list(ws.iter_rows(values_only=True)); h=rows[0]
        cache[lid]=(h,{(r[2],r[3],float(r[4])):r for r in rows[1:]})
    return cache[lid]
T=['sig_champ','sig_chal','sig_shrunk','sig_toi','sig_opp','sig_lineup','sig_move','sig_x_hit','sig_x_books','sig_x_rest','sig_x_att','sig_x_total']
out=[];miss=0
for x in g:
    h,m=sheet(x['list_id']); r=m.get((x['player'],x['side'],float(x['line'])))
    if r is None: miss+=1; continue
    for t in T: x[t]=r[h.index(t)] if t in h else None
    out.append(x)
print('decided',len(g),'joined',len(out),'missing',miss)
def be(xs):
    s=0
    for x in xs:
        p=float(x['price']); s+= (-p/(-p+100)) if p<0 else 100/(p+100)
    return s/len(xs)
def rec(xs):
    if not xs: return 'n=0'
    w=sum(x['result']=='W' for x in xs); n=len(xs); u=sum(float(x['units']) for x in xs)
    return f"{w}-{n-w} ({100*w/n:.1f}% vs {100*be(xs):.1f}% BE) {u:+.2f}u n={n}"
rows=[]
for t in T:
    print(t)
    for s,lab in (('+','passes'),('-','fails'),('0','neutral')):
        xs=[x for x in out if x[t]==s]; print('  ',lab,rec(xs))
        rows.append([t,lab,len(xs),sum(x['result']=='W' for x in xs),round(sum(float(x['units']) for x in xs),2)])
    na=[x for x in out if x[t] not in('+','-','0')]
    if na: print('   n/a',len(na))
csv.writer(open('test_audit.csv','w')).writerows([['test','state','n','wins','units']]+rows)
# opponent test split by side
for sd in ('OVER','UNDER'):
    for s in '+-0': print('sig_opp',sd,s,rec([x for x in out if x['side']==sd and x['sig_opp']==s]))
# by date for sig_opp +
for d in sorted({x['date'] for x in out}): print('sig_opp + ',d,rec([x for x in out if x['date']==d and x['sig_opp']=='+']))
