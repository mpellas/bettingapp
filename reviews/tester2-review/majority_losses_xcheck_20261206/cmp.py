import sys, os, pandas as pd
sys.path.insert(0,'/mnt/bot/workspace/nhl-sog/majority')
import grade_majority as gm, majority_flags as mf
R=pd.read_csv('/workspace/tester2-review/majority_losses_xcheck_20261206/rebuilt.csv')
dates=sorted(R.date.astype(str).unique())
passes,_=gm.discover_passes(dates); info=mf.player_info(); out=[]
for d,h,s in passes:
    if not s: continue
    p=gm.sides_from_sheet(s,d,h,gm.load_d_index(d),gm.load_fliff(d),flags_always=True)
    if p is not None and len(p): out.append(p)
M=pd.concat(out); M['date']=M.date.astype(int)
L=pd.read_csv('/mnt/bot/workspace/nhl-sog/majority/graded_sides.csv')[['list_id','player','side','line','result','units']]
M=M.merge(L,on=['list_id','player','side','line'],how='inner'); M=M[M.agrees_n>=5]
J=M.merge(R[['list_id','player','side','line','f_hot','f_gap','f_o25','hits5']],on=['list_id','player','side','line'],how='inner')
print('module 5+ rows',len(M),'joined',len(J))
for a,b in [('HOT','f_hot'),('MODEL_AHEAD','f_gap'),('O25','f_o25')]:
    m=J['flags'].fillna('').str.contains(a); print(a,'module',m.sum(),'raw',J[b].sum(),'disagree',(m!=J[b]).sum())
    if (m!=J[b]).sum(): print(J[m!=J[b]][['list_id','player','side','line','hits5','flags']].head(10).to_string())
def rec(x): return f"{(x.result=='W').sum()}-{(x.result=='L').sum()}, {x.units.sum():+.2f}u"
for a in ['O25','HOT','MODEL_AHEAD','GAME4']: print(a,rec(M[M['flags'].fillna('').str.contains(a)]))
print('CLEAN',rec(M[M.clean==True]),'| all',rec(M))
