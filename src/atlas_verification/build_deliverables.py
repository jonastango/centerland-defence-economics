"""Build the independent verification deliverables from the evidence files + recorded visual review."""
import pandas as pd, numpy as np, hashlib, json, os
SRC='../../EWC26_Stage3_Atlas_512_v3_ORIGINAL.csv'
OUT='../..'; os.makedirs(OUT,exist_ok=True)
A=pd.read_csv(SRC,dtype=str,keep_default_na=False)   # string-preserving read keeps structure exact
Ai=A.set_index('Region')
U=pd.read_csv('land_unmix_proposal.csv').set_index('Region')
UE=pd.read_csv('unmix_evidence.csv').set_index('Region')
PC=pd.read_csv('pixel_classification.csv').set_index('Region')
CD=pd.read_csv('contour_depth.csv').set_index('Region')
IE=pd.read_csv('inclusion_evidence.csv').set_index('Region')
VAL={"Capital":3300,"Industrial area":2300,"Bridge":2100,"City":1600,"Reservoir":1600,"Airport":1200,"Rural area":200,"Forest":100,"Mountain":50,"River":0}
PROB={"Very Low":10,"Low":15,"Medium":25,"High":40,"Very High":80}
VC,PI,UN,NA,CO='Visually confirmed','Proposed interpretation','Unresolved','N/A — Outside','Correction (visually confirmed)'
CP='Correction (proposed interpretation)'
# ---------------- recorded review decisions (from the tile and zoom review) ----------------
INC_CORR={r:('Partial',"Border stroke visibly crosses a corner/edge of the cell and an outside (black) area is visible inside the cell on both maps; Atlas said Inside. Category change only: partial cells keep full value (p.16 rule 3).") for r in ['AA2','B8','X9','Q12']}
INC_UNRES={
 'AA1':"Border apex enters the bottom edge; any fill lies within the ~1.5 px grid line. Pipeline counted 5 px (<20) and recorded Outside; this review counts 0 px beyond the grid line. Calibration-sensitive (1 px shift changes the answer).",
 'M14':"Border stroke runs along the top edge (country polygon ~4% of cell); no fill beyond the grid line. Recorded Outside. Same geometry as AC12/A14, which are recorded Partial.",
 'AC12':"Border vertex enters the top-left; pipeline counted 23 px, this review 0 px beyond the grid line. Recorded Partial; Outside equally defensible.",
 'A14':"Border passes the top-right corner; pipeline counted 27 px, this review 0 px beyond the grid line. Recorded Partial; Outside equally defensible.",
 'Q13':"Tip of the border V enters the top; 5 fill px beyond the grid line (pipeline 38 px). Recorded Partial.",
 'Z11':"Border passes the top-right corner; 6 fill px beyond the grid line (pipeline 54 px). Recorded Partial."}
LAND_CORR={
 'O4':('Forest',"Visible fill is sage green under the translucent elevation shading, with contours; unmixing gives Forest base for 98% of fill px (mean shade alpha 0.54) and no unshaded dark-grey (Rural) fill. Atlas Rural came from a palette match that read tinted green as grey. Forest $100M > Mountain $50M (p.16 rule 1)."),
 'B8':('Forest',"In-country fill is green at the left grading to green-tinted shading with contours; unmixing: Forest base 94%, no unshaded Rural. Atlas Rural came from the same tinted-green palette match."),
 'AD10':('Forest',"In-country fill continues AD9's green under shading, with contours; unmixing: Forest base 97.5%, no unshaded Rural.")}
LAND_CONFLICT={
 'B7':"User directive: white/uncoloured, not in key (no value). Source raster: in-country fill is the same light grey-blue elevation shading with contours as C7/C8 (Mountain $50M). Directive retained; needs human decision.",
 'I2':"User directive: white/uncoloured, not in key (no value). Source raster: in-country fill is light grey-blue shading with contours (Mountain $50M). Directive retained; needs human decision.",
 'C15':"User observed Rural. Source: light grey-blue shading only (unmixed shade alpha ~0.55), identical tone to cells the user observed as Mountain. Mountain retained (v3 decision); needs human decision.",
 'F6':"User observed Rural. Source: light grey-blue shading only (alpha ~0.45), identical to user-Mountain cells. Mountain retained; needs human decision.",
 'G8':"User observed Rural. Source: light grey-blue shading with contours (alpha ~0.54), identical to neighbouring F8 Mountain. Mountain retained; needs human decision."}
LAND_SLIVER={'Q13':"5 fill px: grey/rural-matching on p15, but the adjoining Q12 fill is green (Forest). Too few pixels to classify.",
             'Z11':"6 fill px of mixed colour. Too few pixels to classify.",
             'AC12':"No fill beyond the grid line; Mountain is imputed from AC11.",
             'A14':"No fill beyond the grid line; Mountain is inferred from A13/B14."}
CONT_CORR={'G5':('Yes',"A contour line crosses the in-country wedge at the bottom-right, reaching 10 px inside the cell edge (14 px of line >=4 px deep). Atlas said No.")}
CONT_UNRES={
 'H12':"A contour line touches the left edge; its deepest pixel is 2.8 px inside the cell, within the grid-line/registration tolerance. Atlas Yes ('3-px clip'). H12 is the radar site in the Stage 4 benchmark: if H12 is not mountainous, the radar must move (Stage 4 feasibility check: H13 costs +$54M).",
 'G16':"A contour line touches the top-left corner; 0 px inside the cell under this review's calibration (pipeline counted a clip). Atlas Yes."}
CONT_PI={'D7':"The in-country strip is thin; contour pixels reach 4.4 px inside (4 px >=4 deep). Atlas Yes retained as an interpretation."}
RIVER={ # region: (verified threat, status, evidence)
 'L5':('High',PI,"Inside the large High block (J3–O8); no zone outline separates the river from High neighbours."),
 'M5':('High',PI,"Inside the large High block; no separating outline."),
 'N5':('High',PI,"Inside the large High block; no separating outline."),
 'N7':('High',PI,"Inside the large High block; no separating outline."),
 'M8':('High',PI,"Inside the large High block; no separating outline."),
 'N8':('High',PI,"Inside the large High block; no separating outline."),
 'L10':('High',PI,"Enclosed by the High cluster's outline (K10 block on the left, N10 block on the right, closing line under L10–M10) and open to M9 (High)."),
 'M10':('High',PI,"Same enclosure as L10; open to M9 (High)."),
 'L11':('Low',PI,"Below the High enclosure's closing line; the VH outline is on its left; no outline on its right toward M11 (Low)."),
 'L12':('Low',CP,"The VH cluster outline runs along the K/L boundary, so the river is outside VH; there is no outline between L12 and M12 (Low). Atlas imputed VH (conservative maximum)."),
 'L13':('Low',CP,"VH outline on the K/L boundary; no outline toward M13 (Low). Atlas imputed VH."),
 'L14':('Low',CP,"VH outline on the K/L boundary; no outline toward M13 (Low). Atlas imputed VH."),
 'Y4':('Low',CP,"Lies between the East Bridge (Y3/Z3) cluster outline above and the X5–Z5 High cluster outline below, outside both; X4 and Z4 are Low. Atlas imputed High (conservative maximum)."),
 'Y5':('High',PI,"Inside the High cluster (top outline above X5–Z5); X5 and Z5 are High."),
 'Z2':('Low',CP,"Outside the AA2 Medium outline (right) and the Z3 High outline (below); Y2 is Low. Atlas imputed High."),
 'Z7':('High',PI,"West of the High cluster's outline on the Z/AA boundary, so inside the High cluster."),
 'Z8':('High',PI,"Inside the High cluster (outline on the Z/AA boundary)."),
 'Z9':('High',PI,"Inside the High cluster (outline on the Z/AA boundary)."),
 'AA9':('Very Low',PI,"East of the High cluster's outline on the Z/AA boundary; no outline toward AB9 (Very Low)."),
 'AA10':('Very Low',CP,"East of the High cluster's outline on the Z/AA boundary, so outside High; no outline toward AB10 (Very Low). Atlas imputed High."),
 'AA11':('Very Low',CP,"East of the High cluster's outline; no outline toward AB11 (Very Low). Atlas imputed Low."),
}
THREAT_SLIVER={'Q13':(UN,"5 px read Low; too few pixels."),'Z11':(UN,"6 px read Low, but the adjoining Z10 is High; too few pixels."),
 'AC12':(UN,"No fill; Very Low is imputed from AC11."),'A14':(UN,"No fill beyond the grid line; Very Low is plausible (A13/B14)."),
 'I2':(VC,"59 in-country px beyond the grid line, all Very Low."),'AC2':(VC,"29 px beyond the grid line, all Medium; matches AB2/AC3."),'AF4':(VC,"83 px beyond the grid line, Medium (83/84)."),
 'S2':(PI,"18 px; Low (15 px), consistent with T2/S3."),'U10':(PI,"Rural sliver west of the airport is inside the High outline at the T/U boundary; the 'Very Low' pixels are the airport label halo.")}
FEAT={ # verified feature footprint (asset clusters by land type + icon + label), peaks, pass, bridges
 **{c:'Reservoir (icon M3)' for c in ['L3','M3','N3']}, **{c:'Dam (icon M4)' for c in ['L4','M4','N4']},
 **{c:'Oil Refinery (icon S4)' for c in ['R4','S4']}, **{c:'Northern Airstrip — 2-region runway (icon U3)' for c in ['T3','U3']},
 **{c:'Power Station (icon Q7)' for c in ['Q6','Q7','R7']}, 'H6':'Castle (icon)',
 **{c:'Border Town (icon A10)' for c in ['A9','A10']}, **{c:'Mine (icon F10)' for c in ['E10','F10','F11','G11']},
 **{c:'Midtown west (icon K9)' for c in ['J9','K9','L9','J10','K10']}, **{c:'Midtown east (icon O9)' for c in ['O8','N9','O9','N10']},
 **{c:'Data Centre (icon Q11)' for c in ['P11','Q11']}, **{c:'Steel Works (icon I14)' for c in ['H14','I14','I15']},
 **{c:'Capital Airport — 3-region runway (icon V9)' for c in ['U9','V9','W9']},
 **{c:'Capital (star icon W6)' for c in ['V5','W5','U6','V6','W6','X6','V7','W7','X7','W8']},
 **{c:'East City (icon AB3)' for c in ['AB2','AC2','AA3','AB3','AC3','AD3','AB4','AC4']},
 **{c:'University (icon AC7)' for c in ['AB7','AC7','AC8']},
 **{c:'East Bridge' for c in ['Y3','Z3']}, **{c:'Capital Bridge' for c in ['Y6','Z6']}, 'N6':'North Bridge','M9':'Central Bridge',
 **{c:'Western Mountain Pass (case p.20)' for c in ['B10','C10','D10']},
}
PEAK={'M2':'Summit marker ▲ 2,770 m','E8':'Summit marker ▲ 3,709 m','C13':'Summit marker ▲ 3,447 m','AB11':'Summit marker ▲ 2,528 m'}
rows=[]; changes=[]; unres=[]
corr=A.copy().set_index('Region')
for reg in A.Region:
    a=Ai.loc[reg]; inc=a['FINAL Country inclusion']; lt=a['FINAL Land type']; th=a['FINAL Threat zone']; ct=a['FINAL Mountain contours']
    r=dict(Region=reg,**{'Grid column':a['Grid column'],'Grid row':a['Grid row']})
    r.update({'v3 Inclusion':inc,'v3 Land type':lt,'v3 Value ($M)':a['FINAL Economic value ($M)'],'v3 Contours':ct,'v3 Threat':th,'v3 Damage p (%)':a['FINAL Damage probability if war (%)'],'v3 Named asset':a['Named asset / special feature (draft, preserved)']})
    ie=IE.loc[reg]; ev_inc=f"country-polygon share {ie.poly_frac_full:.3f}; fill px beyond grid line {int(ie.fill_px_beyond_gridline)}"
    # ---- inclusion
    vinc,sinc,einc=inc,VC,ev_inc
    if reg in INC_CORR: vinc,sinc=INC_CORR[reg][0],CO; einc=INC_CORR[reg][1]+' '+ev_inc
    elif reg in INC_UNRES: sinc=UN; einc=INC_UNRES[reg]+' '+ev_inc
    elif reg in ('V10','W10'): einc="Fully below the border; the apparent fill is the 'Capital Airport' label halo (matches Notion Human Review Batch 1). "+ev_inc
    elif reg=='B11': einc="Fully inside; the reduced polygon share is caused by the 'Border Town' label. "+ev_inc
    r.update({'Verified inclusion':vinc,'Inclusion status':sinc,'Inclusion evidence (this review)':einc})
    out = inc=='Outside' and reg not in INC_UNRES
    if inc=='Outside':
        for k in ['Land type','Value ($M)','Contours','Threat','Damage p (%)']: r['Verified '+k]=''
        for k in ['Land','Contour','Threat']: r[k+' status']=NA if reg not in INC_UNRES else 'Not assessed — depends on unresolved inclusion'
        r['Land evidence (this review)']=r['Contour evidence (this review)']=r['Threat evidence (this review)']=''
    else:
        ue=U.loc[reg] if reg in U.index else None; um=UE.loc[reg] if reg in UE.index else None
        alpha=None if um is None or pd.isna(um.get('U_mean_alpha',np.nan)) else float(um['U_mean_alpha'])
        opq=None if um is None or pd.isna(um.get('U_opaque_shading',np.nan)) else float(um['U_opaque_shading'])
        comp='' if ue is None or pd.isna(ue.get('U_candidates',np.nan)) else f"independent candidates: {ue['U_candidates']}; dominant: {ue['U_dominant']}; mean shade alpha {ue['U_mean_alpha']}"
        vlt,slt,elt=lt,VC,comp
        if reg in LAND_CORR: vlt,slt=LAND_CORR[reg][0],CO; elt=LAND_CORR[reg][1]
        elif reg in LAND_CONFLICT: slt=UN; elt=LAND_CONFLICT[reg]+' '+comp
        elif reg in LAND_SLIVER: slt=UN; elt=LAND_SLIVER[reg]
        elif reg=='S2': slt=PI; elt='18 px sliver; 15 px are flat Rural grey. '+comp
        elif lt=='Mountain':
            if opq is not None and opq>=0.5: elt='Opaque light grey-blue elevation fill (legend Mountain swatch). '+comp
            else:
                slt=PI; elt='Light-grey translucent shading over a grey base (no green); classed Mountain under the user rule (light grey = Mountain, p.15 legend swatch). '+comp
                if ue is not None and isinstance(ue.get('U_candidates'),str) and 'Rural area' in ue['U_candidates']:
                    elt+=' NOTE: part of the cell has near-unshaded dark-grey tone; under p.16 rule 1 a Rural+Mountain cell would take Rural $200M. The user explicitly classed this cell Mountain.'
        elif lt=='Forest' and alpha is not None and alpha>0.3:
            slt=PI; elt='Green base under translucent shading; Forest > Mountain under p.16 rule 1. '+comp
        elif lt=='Rural area' and alpha is not None and alpha>0.3:
            elt='Mixed: dark-grey Rural fill plus shaded fill; Rural $200M under p.16 rule 1. '+comp
        elif lt=='Airport': elt='Flat airport grey-blue fill with runway icon; no contours. '+comp
        elif lt=='Bridge': elt='Bridge deck (orange, flared ends) on both maps; highest value, Bridge $2,100M. '+comp
        elif lt=='River': elt='Opaque river blue on both maps. '+comp
        elif reg=='B7' or reg=='I2': pass
        if ue is not None and isinstance(ue.get('U_land'),str) and slt==VC and ue['U_land'] not in (vlt,) and not (vlt=='Airport' and ue['U_land'] in ('Mountain','Airport')) and vlt!='Bridge':
            slt=PI; elt+=f" [pixel proposal differs: {ue['U_land']}]"
        r['Verified Land type']=vlt; r['Land status']=slt; r['Land evidence (this review)']=elt
        r['Verified Value ($M)']=str(VAL[vlt]) if vlt in VAL else ''
        # ---- contours
        cd=CD.loc[reg]; ec=f"contour px in cell {int(cd.contour_px_total)}; max depth inside edge {cd.max_depth_px} px"
        vct,sct=ct,VC
        if reg in CONT_CORR: vct,sct=CONT_CORR[reg][0],CO; ec=CONT_CORR[reg][1]+' '+ec
        elif reg in CONT_UNRES: sct=UN; ec=CONT_UNRES[reg]+' '+ec
        elif reg in CONT_PI: sct=PI; ec=CONT_PI[reg]+' '+ec
        elif reg=='M2': ec="The only dark marks are the ▲ 2,770 m summit marker and its text (not contour lines); no contour line enters beyond the grid line. "+ec
        r['Verified Contours']=vct; r['Contour status']=sct; r['Contour evidence (this review)']=ec
        # ---- threat
        if reg in RIVER: vth,sth,eth=RIVER[reg]; eth='River overlay hides the threat fill; zone-outline reading: '+eth
        elif reg in THREAT_SLIVER: vth=th; sth,eth=THREAT_SLIVER[reg]
        else:
            pc=PC.loc[reg]; vth=th; sth=VC
            eth=f"p18 fill: {pc.P_threat} (share {pc.get('P_threat_share','')})"
            if str(pc.P_threat)!=th: sth=PI; eth+=' [check]'
        r['Verified Threat']=vth; r['Threat status']=sth; r['Threat evidence (this review)']=eth
        r['Verified Damage p (%)']=str(PROB[vth]) if vth in PROB else ''
    # ---- features
    f=[x for x in [FEAT.get(reg,''),PEAK.get(reg,'')] if x]
    named=a['Named asset / special feature (draft, preserved)']
    fs=VC
    fnote='Icon cell matches the v3 named asset.' if named else ''
    if f and not named: fnote='Not recorded in v3 (v3 records the icon cell only); proposed addition, not applied to the corrected CSV.'
    r['Verified features / assets (this review)']='; '.join(f); r['Feature status']=fs if (f or named) else ('' if inc=='Outside' else 'None present — visually confirmed'); r['Feature note']=fnote
    # ---- overall
    st=[r.get(k) for k in ['Inclusion status','Land status','Contour status','Threat status']]
    if any(s==UN for s in st): ov='Unresolved item(s)'
    elif any(isinstance(s,str) and s.startswith('Correction') for s in st): ov='Corrected'
    elif inc=='Outside': ov='Outside — visually confirmed'
    elif any(s==PI for s in st): ov='Confirmed with proposed interpretation(s)'
    else: ov='Fully visually confirmed'
    r['Overall cell status (independent AI review)']=ov
    r['Human sign-off']='Not yet — independent human verification has NOT occurred'
    rows.append(r)
    # ---- corrected CSV + change log
    def log(field,old,new,basis,status,effect):
        changes.append(dict(Region=reg,Field=field,**{'v3 value':old,'Corrected value':new,'Status':status,'Evidence and reasoning':basis,'Exposure effect ($M, conditional on war)':effect}))
    if reg in INC_CORR:
        corr.loc[reg,'FINAL Country inclusion']='Partial'; corr.loc[reg,'Inclusion classification status']='Source-confirmed (independent AI review 2026-12-17)'
        log('FINAL Country inclusion',inc,'Partial',INC_CORR[reg][1],CO,0)
    if reg in LAND_CORR:
        nl=LAND_CORR[reg][0]; p=float(a['FINAL Damage probability if war (%)'])/100
        corr.loc[reg,'FINAL Land type']=nl; corr.loc[reg,'FINAL Economic value ($M)']=str(VAL[nl]); corr.loc[reg,'Land classification status']='Evidence-based interpretation (independent AI review 2026-12-17: base colour unmixed under elevation shading)'
        corr.loc[reg,'Value used in provisional exposure ($M)']=str(VAL[nl])
        eff=round((VAL[nl]-VAL[lt])*p,1)
        log('FINAL Land type / FINAL Economic value ($M)',f"{lt} / {VAL[lt]}",f"{nl} / {VAL[nl]}",LAND_CORR[reg][1],CO,eff)
    if reg in CONT_CORR:
        corr.loc[reg,'FINAL Mountain contours']='Yes'; corr.loc[reg,'Mountainous for defence']='Yes'; corr.loc[reg,'Contour classification status']='Source-confirmed (independent AI review 2026-12-17)'
        log('FINAL Mountain contours / Mountainous for defence','No','Yes',CONT_CORR[reg][1],CO,0)
    if reg in RIVER and RIVER[reg][1]==CP:
        nt=RIVER[reg][0]
        corr.loc[reg,'FINAL Threat zone']=nt; corr.loc[reg,'FINAL Damage probability if war (%)']=str(PROB[nt]); corr.loc[reg,'Threat classification status']='Evidence-based interpretation (zone-outline reading, independent AI review 2026-12-17; replaces neighbour imputation)'
        log('FINAL Threat zone / damage probability',f"{th} / {PROB[th]}",f"{nt} / {PROB[nt]}",RIVER[reg][2],CP,0)
    for k,d in [('inclusion',INC_UNRES),('land',{**LAND_CONFLICT,**LAND_SLIVER}),('contours',CONT_UNRES)]:
        if reg in d: unres.append(dict(Region=reg,Field=k,**{'v3 value (retained in corrected CSV)':{'inclusion':inc,'land':f"{lt or '(none)'} / {a['FINAL Economic value ($M)'] or 0}",'contours':ct}[k],'Evidence and reason it cannot be classified confidently':d[reg]}))
    if reg in THREAT_SLIVER and THREAT_SLIVER[reg][0]==UN:
        unres.append(dict(Region=reg,Field='threat',**{'v3 value (retained in corrected CSV)':th,'Evidence and reason it cannot be classified confidently':THREAT_SLIVER[reg][1]}))
corr.loc[:,'Atlas version']='v4 — v3 with corrections from the independent AI verification (2026-12-17); NOT human-verified'
changed=sorted(set(c['Region'] for c in changes))
for reg in changed:
    corr.loc[reg,'Changes vs v2 FINAL']=(corr.loc[reg,'Changes vs v2 FINAL']+' | ' if corr.loc[reg,'Changes vs v2 FINAL'] else '')+'v4: '+'; '.join(f"{c['Field']}: {c['v3 value']} -> {c['Corrected value']}" for c in changes if c['Region']==reg)
corr=corr.reset_index()[A.columns]
assert list(corr.columns)==list(A.columns) and len(corr)==512
assert (corr['verification']==A['verification']).all()
V=pd.DataFrame(rows); C=pd.DataFrame(changes); R=pd.DataFrame(unres)
# economic impact of unresolved items (exposure given war, $M), stated as alternative-reading deltas
IMP={('AA1','inclusion'):"+50 if Partial (Rural $200M x Medium 25%)",('M14','inclusion'):"+30 if Partial (Rural x Low)",('AC12','inclusion'):"-5 if Outside",('A14','inclusion'):"-5 if Outside",
     ('Q13','inclusion'):"-30 if Outside; -15 if Forest",('Z11','inclusion'):"-30 if Outside; +50 if High",('B7','land'):"+5 if Mountain",('I2','land'):"+5 if Mountain",
     ('C15','land'):"+15 if Rural",('F6','land'):"+15 if Rural",('G8','land'):"+15 if Rural",('Q13','land'):'see inclusion',('Z11','land'):'see inclusion',('AC12','land'):'see inclusion',('A14','land'):'see inclusion',
     ('H12','contours'):"0 (feasibility: radar site; relocation to H13 costs +$54M)",('G16','contours'):"0 (tank-placement eligibility only)",('Q13','threat'):'see inclusion',('Z11','threat'):'see inclusion',('AC12','threat'):'0 (VL elsewhere is implausible)',('A14','threat'):'0'}
R['Alternative-reading exposure effect ($M)']=[IMP.get((a,b),'') for a,b in zip(R.Region,R.Field)]
R['Materiality']=['Material for feasibility (Stage 4 radar site)' if a=='H12' else 'Economic, small' for a in R.Region]
V.to_csv(f'{OUT}/EWC26_Atlas_512_Verification_Table.csv',index=False)
corr.to_csv(f'{OUT}/EWC26_Stage3_Atlas_512_v4_CORRECTED.csv',index=False)
C.to_csv(f'{OUT}/EWC26_Atlas_Change_Log.csv',index=False)
R.to_csv(f'{OUT}/EWC26_Atlas_Unresolved_Cells.csv',index=False)
# totals
def exposure(df):
    d=df[df['FINAL Country inclusion'].isin(['Inside','Partial'])]
    v=pd.to_numeric(d['FINAL Economic value ($M)'],errors='coerce').fillna(0); p=pd.to_numeric(d['FINAL Damage probability if war (%)'],errors='coerce').fillna(0)/100
    return float(v.sum()), float((v*p).sum())
tv3,x3=exposure(A); tv4,x4=exposure(corr)
summ=dict(v3_total_value=tv3,v3_exposure=x3,v4_total_value=tv4,v4_exposure=x4,
          overall=V['Overall cell status (independent AI review)'].value_counts().to_dict(),
          inclusion_status=V['Inclusion status'].value_counts().to_dict(),land_status=V['Land status'].value_counts().to_dict(),
          contour_status=V['Contour status'].value_counts().to_dict(),threat_status=V['Threat status'].value_counts().to_dict(),
          n_changes=len(C),n_changed_cells=len(changed),n_unresolved_items=len(R),n_unresolved_cells=R.Region.nunique(),
          sha_v3=hashlib.sha256(open(SRC,'rb').read()).hexdigest(),
          sha_v4=hashlib.sha256(open(f'{OUT}/EWC26_Stage3_Atlas_512_v4_CORRECTED.csv','rb').read()).hexdigest(),
          inclusion_v4=corr['FINAL Country inclusion'].value_counts().to_dict())
json.dump(summ,open(f'{OUT}/verification_summary_numbers.json','w'),indent=1)
print(json.dumps(summ,indent=1)); print(C[['Region','Field','v3 value','Corrected value','Status','Exposure effect ($M, conditional on war)']].to_string())
print(R[['Region','Field','Alternative-reading exposure effect ($M)']].to_string())
print(V[V['Land status']=='Proposed interpretation'][['Region','v3 Land type','Land evidence (this review)']].to_string()[:6000])
