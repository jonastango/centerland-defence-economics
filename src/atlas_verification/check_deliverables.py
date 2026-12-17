"""Independent checks on the verification deliverables. Run from scripts/."""
import pandas as pd, hashlib, json, sys
B='..'; ok=[]
def chk(name,cond): ok.append((name,bool(cond))); print(('PASS ' if cond else 'FAIL ')+name)
v3=pd.read_csv(f'{B}/EWC26_Stage3_Atlas_512_v3_ORIGINAL.csv',dtype=str,keep_default_na=False)
v4=pd.read_csv(f'{B}/EWC26_Stage3_Atlas_512_v4_CORRECTED.csv',dtype=str,keep_default_na=False)
VT=pd.read_csv(f'{B}/EWC26_Atlas_512_Verification_Table.csv'); CL=pd.read_csv(f'{B}/EWC26_Atlas_Change_Log.csv'); UR=pd.read_csv(f'{B}/EWC26_Atlas_Unresolved_Cells.csv')
sha=lambda p: hashlib.sha256(open(p,'rb').read()).hexdigest()
chk('original v3 preserved byte-identical to stage3/EWC26_Stage3_Atlas_512_v3.csv', sha(f'{B}/EWC26_Stage3_Atlas_512_v3_ORIGINAL.csv')==sha(f'{B}/../EWC26_Stage3_Atlas_512_v3.csv'))
chk('gate model ewc26_model.py unchanged (SHA 3da064f8…)', sha(f'{B}/../../stage4/inputs/ewc26_model.py')=='3da064f8647f2f899a3c63b02ae12a1ef6291f3a4969ecbd1c134f94dbe99168')
chk('corrected CSV keeps 512 rows and identical column order', len(v4)==512 and list(v4.columns)==list(v3.columns) and (v4.Region==v3.Region).all())
chk('no row marked Verified; verification column unchanged', (v4.verification==v3.verification).all() and not v4.verification.str.fullmatch('Verified').any())
VAL={"Capital":3300,"Industrial area":2300,"Bridge":2100,"City":1600,"Reservoir":1600,"Airport":1200,"Rural area":200,"Forest":100,"Mountain":50,"River":0}
PROB={"Very Low":10,"Low":15,"Medium":25,"High":40,"Very High":80}
ins=v4[v4['FINAL Country inclusion']!='Outside']
chk('value matches case table for every classified in-country cell', all(int(float(r['FINAL Economic value ($M)']))==VAL[r['FINAL Land type']] for _,r in ins.iterrows() if r['FINAL Land type']))
chk('damage probability matches case table for every in-country cell', all(int(float(r['FINAL Damage probability if war (%)']))==PROB[r['FINAL Threat zone']] for _,r in ins.iterrows()))
chk('B7 and I2 still unclassified (user directive)', (v4.set_index('Region').loc[['B7','I2'],'FINAL Land type']=='').all())
diff=[(r,c) for c in v3.columns for r,a,b in zip(v3.Region,v3[c],v4[c]) if a!=b and c not in ('Atlas version','Changes vs v2 FINAL')]
cells_diff=set(r for r,_ in diff); cells_log=set(CL.Region)
chk(f'every changed cell is in the change log and vice versa ({len(cells_log)} cells)', cells_diff==cells_log)
num=lambda d: (pd.to_numeric(d['FINAL Economic value ($M)'],errors='coerce').fillna(0), pd.to_numeric(d['FINAL Damage probability if war (%)'],errors='coerce').fillna(0)/100)
def X(d):
    d=d[d['FINAL Country inclusion'].isin(['Inside','Partial'])]; v,p=num(d); return v.sum(),(v*p).sum()
tv3,x3=X(v3); tv4,x4=X(v4)
chk(f'v3 exposure recomputed from cells = 74,970 (got {x3:,.1f})', abs(x3-74970)<1e-6)
chk(f'v4 exposure = v3 + sum of logged effects ({x4:,.1f} = {x3:,.1f} + {CL["Exposure effect ($M, conditional on war)"].sum():,.1f})', abs(x4-(x3+CL['Exposure effect ($M, conditional on war)'].sum()))<1e-6)
chk('333 in-country cells unchanged in count', (v4['FINAL Country inclusion']!='Outside').sum()==333)
st=VT.set_index('Region')
unres_cells=set(st.index[st['Overall cell status (independent AI review)']=='Unresolved item(s)'])
chk(f'unresolved list covers exactly the cells with unresolved status ({len(unres_cells)})', unres_cells==set(UR.Region))
chk('verification table has 512 rows and every in-country cell has all four field statuses', len(VT)==512 and VT.loc[VT['v3 Inclusion']!='Outside',['Inclusion status','Land status','Contour status','Threat status']].notna().all().all())
chk('no claim of human verification in the table', (VT['Human sign-off'].str.startswith('Not yet')).all())
chk('capital = 10 regions (case p.15)', (v4['FINAL Land type']=='Capital').sum()==10)
json.dump({'checks':[{'check':n,'pass':p} for n,p in ok]},open(f'{B}/verification_checks.json','w'),indent=1)
print(f"{sum(p for _,p in ok)}/{len(ok)} checks passed"); sys.exit(0 if all(p for _,p in ok) else 1)
