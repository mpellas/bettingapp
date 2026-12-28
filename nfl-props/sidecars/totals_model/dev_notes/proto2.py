import sys, math, itertools, pickle
exec(open('/workspace/nfl-props/sidecars/totals_model/dev_notes/proto.py').read().split('if __name__')[0])
def raw(lb,hl,ridge,use_ind,s0=2004,s1=2025):
    G=S[S.season.between(s0,s1)&(S.game_type=='REG')&S.total.notna()&S.total_line.notna()]
    rows=[]
    for (se,wk),g in G.groupby(['season','week']):
        f=fit(se,wk,lb,hl,ridge,use_ind,'ratings')
        for r in g.itertuples():
            rows.append((se,wk,r.game_id,r.total,r.total_line,f['ptot'](r.home_fran,r.away_fran,r.neutral,r.indoor),r.over_odds,r.under_odds))
    return pd.DataFrame(rows,columns=['season','week','game_id','total','line','mu_raw','oo','uo'])
def calibrate(d,cal_seasons=4,bias=False):
    out=[]
    for se,g in d.groupby('season'):
        p=d[(d.season<se)&(d.season>=se-cal_seasons)]
        if len(p)<200: continue
        x=(p.mu_raw-p.line).values; y=(p.total-p.line).values
        if bias:
            A=np.vstack([np.ones_like(x),x]).T; a,w=np.linalg.lstsq(A,y,rcond=None)[0]
        else: a=0.0; w=float(x@y/(x@x))
        w=min(1,max(0,w))
        sig=float(np.std(y-a-w*x,ddof=1)); sig=min(16,max(12,sig))
        g=g.copy(); g['w']=w; g['a']=a; g['sigma']=sig
        g['mu']=g.line+a+w*(g.mu_raw-g.line)
        g['p_over']=[1-ncdf((l-m)/sig) for l,m in zip(g.line,g.mu)]
        out.append(g)
    return pd.concat(out)
if __name__=='__main__':
    res={}
    for lb,hl,rg,ui in [(4,112,10,True),(4,224,10,True),(4,365,10,True),(4,224,30,True),(4,365,30,True),(4,224,10,False)]:
        d=raw(lb,hl,rg,ui); res[(lb,hl,rg,ui)]=d
        for bias in (False,True):
            c=calibrate(d,bias=bias); dev=c[c.season.between(2010,2022)]
            sc=score(dev); print((lb,hl,rg,ui,'bias' if bias else 'nobias'),'w~',round(dev.w.mean(),3),{k:(round(float(v),4) if not isinstance(v,str) else v) for k,v in sc.items()},flush=True)
    pickle.dump(res,open('/workspace/nfl-props/sidecars/totals_model/dev_notes/raw.pkl','wb'))
