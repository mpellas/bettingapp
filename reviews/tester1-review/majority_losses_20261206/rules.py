import pandas as pd, numpy as np
a=pd.read_pickle('tester1-review/majority_losses_20261206/feat.pkl')
a['half']=np.where(a.date<20261121,'Nov5-19','Nov21-Dec5')
R={'O2.5':a.sl=='OVER 2.5','model>recent':a.gap_mr_b=='model>recent','hot5':a.l5_hits>=4}
def s(m,lab):
    d=a[m]; n=len(d); w=d.W.sum(); be=d.be.mean()
    z=(w-d.be.sum())/np.sqrt((d.be*(1-d.be)).sum()) if n else 0
    hs=' | '.join(f"{h} {d[d.half==h].W.sum()}-{(d.half==h).sum()-d[d.half==h].W.sum()} {d[d.half==h].units.sum():+.2f}u" for h in ['Nov5-19','Nov21-Dec5'])
    print(f"{lab:28s} {w}-{n-w} {d.units.sum():+.2f}u wp {w/max(n,1):.3f} be {be:.3f} z {z:+.2f} || {hs}")
s(a.W>-1,'ALL 5+')
for k,m in R.items(): s(m,k)
for k,m in R.items(): s(m&a.in_band,k+' in band')
s(R['O2.5']&R['hot5'],'O2.5 & hot5'); s(R['O2.5']&R['model>recent'],'O2.5 & m>r'); s(R['hot5']&R['model>recent'],'hot5 & m>r')
any_=R['O2.5']|R['model>recent']|R['hot5']
s(any_,'any flag'); s(~any_,'none flagged'); s(~any_&a.in_band,'none flagged, in band'); s(a.in_band,'in band all')
# hot5 by side
for sd in ['OVER','UNDER']: s(R['hot5']&(a.side==sd),'hot5 '+sd)
# last week losses list
L=a[a.wk&(a.W==0)][['date','player','side','line','price','agrees_n','l5_hits','gap_mr','sig_opp','sig_move','sig_x_att','actual']]
print(L.sort_values('date').to_string())
