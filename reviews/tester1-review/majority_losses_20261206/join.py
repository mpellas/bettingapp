import pandas as pd, glob, os, re
W='tester1-review/majority_losses_20261206'
d=pd.read_csv(f'{W}/graded_sides.csv')
rows=[]
for f in sorted(glob.glob(f'{W}/sheets/*_picks.xlsx')):
    b=os.path.basename(f); m=re.match(r'(\d{8})_D_(\d{4})?_?picks',b)
    if not m: continue
    try: s=pd.read_excel(f,sheet_name='Picks')
    except Exception as e: continue
    s['date']=int(m.group(1)); s['hhmm']=m.group(2) or 'morn'; rows.append(s)
S=pd.concat(rows,ignore_index=True)
d['hhmm']=d.list_id.astype(str).str[-4:]
# match on date+hhmm, else date+morn
S['key']=S.date.astype(str)+'|'+S.player+'|'+S.side+'|'+S.line.astype(str)
d['key']=d.date.astype(str)+'|'+d.player+'|'+d.side+'|'+d.line.astype(str)
S1=S.copy(); S1['k2']=S1.key+'|'+S1.hhmm.astype(str)
d['k2']=d.key+'|'+d.hhmm
cols=[c for c in S.columns if c.startswith('sig_') or c in ['model_mu','recent_mu','p_model','p_novig','p_blend','p_shrunk','shrunk_mu','last5_shots','note','status_reason','agrees_all_n','evidence_summary','dk_price']]
a=d.merge(S1.drop_duplicates('k2')[['k2']+cols].rename(columns={'dk_price':'sheet_dk'}),on='k2',how='left')
miss=a.sig_champ.isna()
b=d[miss.values].merge(S.drop_duplicates('key',keep='last')[['key']+cols].rename(columns={'dk_price':'sheet_dk'}),on='key',how='left')
a.loc[miss.values,b.columns]=b.values
a.to_pickle(f'{W}/joined.pkl')
print(len(a), a.sig_champ.notna().sum(), a[a.date>=20261129].sig_champ.notna().mean())
print(a.groupby('date').sig_champ.apply(lambda s:s.notna().mean()).round(2).to_dict())
