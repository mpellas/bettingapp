import pandas as pd,numpy as np,glob,unicodedata
P='/workspace/nhl-sog/oddspapi_test/betprops_xcheck_20261130/pinnacle_sog_snapshots_1245_and_1545_pt.csv'
norm=lambda s: unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower().replace('.','').replace("'",'').strip()
pin=pd.read_csv(P); pin['k']=pin.player.map(norm); pin['line']=pin.line.astype(float)
am=lambda d: np.nan if pd.isna(d) or float(d)<=1.0 else (round((float(d)-1)*100) if float(d)>=2 else round(-100/(float(d)-1)))
out=[]
for snap,col in [('20261130_1246','snap_1245pm_pt'),('20261130_1550','snap_345pm_pt')]:
    b=pd.read_csv(f'raw/{snap}/shots.csv'); b['k']=b.player.map(norm); b['line']=b.line.astype(float)
    m=b.merge(pin[['k','line',f'{col}_over_amer',f'{col}_under_amer']],on=['k','line'],how='left')
    m['snap']=snap; m['pin_over']=m[f'{col}_over_amer']; m['pin_under']=m[f'{col}_under_amer']
    m['bp_over']=m.over_dec.map(am); m['bp_under']=m.under_dec.map(am)
    out.append(m[['snap','game','player','line','book','bp_over','bp_under','pin_over','pin_under']])
a=pd.concat(out); a.to_csv('compare_rows.csv',index=False)
pp=a[a.book=='pinnacle']
print('== BetProps pinnacle rows vs OddsPapi Pinnacle =='); print(pp.to_string(index=False))
print('\n== coverage: player-lines per snapshot ==')
for s,x in a.groupby('snap'):
    pl=x.drop_duplicates(['player','line'])
    print(s,'BetProps player-lines',len(pl),'with OddsPapi Pinnacle',pl.pin_over.notna().sum(),'books',x.book.value_counts().to_dict())
# our DK captures
dk=pd.concat([pd.read_csv(f).assign(pass_=f[-8:-4]) for f in sorted(glob.glob('/workspace/nhl-sog/picks/20261130_D_[0-9][0-9][0-9][0-9].csv'))])
dk['k']=dk.player.map(norm); dk['line']=dk.line.astype(float)
print('\nDK D-capture player-lines',dk.drop_duplicates(['k','line']).shape[0])
bk=a[a.snap=='20261130_1246'].copy(); bk['k']=bk.player.map(norm)
j=dk.drop_duplicates(['k','line']).merge(bk.drop_duplicates(['k','line'])[['k','line']],on=['k','line'],how='inner')
print('DK player-lines also on BetProps free view (12:46)',len(j))
pk=pin.drop_duplicates(['k','line']); jj=dk.drop_duplicates(['k','line']).merge(pk[['k','line','snap_1245pm_pt_over_amer','snap_1245pm_pt_under_amer']],on=['k','line'])
print('DK player-lines with OddsPapi Pinnacle',len(jj))
jj[['player','line','over','under','snap_1245pm_pt_over_amer','snap_1245pm_pt_under_amer','pass_']].to_csv('dk_vs_pinnacle_1245.csv',index=False)
