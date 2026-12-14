"""De-vig sensitivity (Tester1, 2026-11-29). Methods copied from penaltyblog's formulas, not installed.
Two-way market: Pinnacle over/under American at our D snapshot. EV = p_fair * dec(DK) - 1."""
import numpy as np, pandas as pd
from scipy.optimize import brentq
def imp(a): a=float(a); return 100/(a+100) if a>0 else -a/(-a+100)
def dec(a): a=float(a); return 1+a/100 if a>0 else 1+100/-a
def mult(q): return q/q.sum()
def additive(q): return q-(q.sum()-1)/len(q)
def power(q):
    k=brentq(lambda k:(q**k).sum()-1,0.5,5); return q**k
def shin(q):
    S=q.sum(); n=len(q)
    def p(z): return (np.sqrt(z*z+4*(1-z)*q*q/S)-z)/(2*(1-z))
    z=brentq(lambda z:p(z).sum()-1,0,0.4); return p(z)
M={'multiplicative':mult,'additive':additive,'power':power,'shin':shin}
d=pd.read_csv('pinnacle_sides.csv')
d=d[d.exclude_reason.isna() & d.pin_over_amer_snap.notna() & d.pin_under_amer_snap.notna()].copy()
for name,f in M.items():
    ps=[]
    for o,u,s in zip(d.pin_over_amer_snap,d.pin_under_amer_snap,d.side):
        q=np.array([imp(o),imp(u)]); p=f(q); ps.append(p[0] if s.upper()=='OVER' else p[1])
    d['p_'+name]=ps
    d['ev_'+name]=d['p_'+name]*d.dk_price.map(dec)-1
d['chk']=(d.p_multiplicative-d.fair_prob_our).abs()
print('multiplicative vs Yinzer max abs diff', round(d.chk.max(),6), 'rows', len(d))
ib=d.in_band.astype(str).str.lower()=='true'; a=d.agrees_n
G={'All majority':d.group=='majority','Exactly 4/7 in band':(d.group=='majority')&ib&(a==4),
   'Exactly 5/7 in band':(d.group=='majority')&ib&(a==5),'6+/7 in band':(d.group=='majority')&ib&(a>=6),
   'Official skips':d.group!='majority'}
rows=[]
for g,m in G.items():
    x=d[m]; r={'group':g,'n':len(x),'W-L':f"{(x.result=='W').sum()}-{(x.result=='L').sum()}",'units':round(x.profit_1u_dk.sum(),1)}
    for name in M:
        r[name+' beat%']=round(100*(x['ev_'+name]>0).mean(),1); r[name+' EV%']=round(100*x['ev_'+name].mean(),1)
    rows.append(r)
T=pd.DataFrame(rows); print(T.to_string(index=False)); T.to_csv('devig_summary.csv',index=False)
d.to_csv('devig_sides.csv',index=False)
print(d.group.value_counts().to_dict())
