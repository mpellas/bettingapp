import pandas as pd, numpy as np
a=pd.read_pickle('tester1-review/majority_losses_20261207/joined.pkl')
a=a[a.result.isin(['W','L'])&(a.agrees_n>=5)].copy()
print('dupes', a.duplicated(['date','player','side','line']).sum())
a['wk']=a.date>=20261129
a['W']=(a.result=='W').astype(int)
a['be']=np.where(a.price<0,-a.price/(-a.price+100),100/(a.price+100))
a['sl']=a.side+' '+a.line.astype(str)
a['gap_mr']=a.model_mu-a.recent_mu
a['gap_mr_b']=pd.cut(np.where(a.side=='OVER',a.gap_mr,-a.gap_mr),[-9,-0.3,0.3,9],labels=['model<recent','close','model>recent'])
l5=[[float(x) for x in str(v).split(',') if x.strip().replace('.','').isdigit()] for v in a.last5_shots]
a['l5_hits']=[sum((x>ln) if s=='OVER' else (x<ln) for x in v) for v,ln,s in zip(l5,a.line,a.side)]
a['l5b']=pd.cut(a.l5_hits,[-1,1,3,5],labels=['0-1 of 5','2-3','4-5'])
a['pb']=pd.cut(a.price,[-1000,-150,-121,-101,1000],labels=['<=-150','-149..-121','-120..-101','+100up'])
a['opp_move']=a.sig_opp.astype(str)+a.sig_move.astype(str)
def tab(c,df):
    g=df.groupby(c,observed=True).agg(n=('W','size'),w=('W','sum'),u=('units','sum'),be=('be','mean'))
    g['wp']=g.w/g.n; g['wp-be']=g.wp-g.be; return g
out=[]
for c in ['sl','pb','gap_mr_b','l5b','sig_toi','sig_opp','sig_lineup','sig_move','sig_x_hit','sig_x_att','sig_x_total','sig_x_rest','agrees_n','in_band']:
    t=tab(c,a[a.wk]).add_prefix('wk_').join(tab(c,a).add_prefix('all_'))
    print('\n==',c); print(t[['wk_n','wk_w','wk_u','all_n','all_w','all_u','all_wp','all_be']].round(2))
a.to_pickle('tester1-review/majority_losses_20261207/feat.pkl')
