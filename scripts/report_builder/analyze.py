"""Computes the fund metrics and charts that build_report.py turns into the PDF."""
import re, pandas as pd, numpy as np, json, glob
from scipy import stats
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, seaborn as sns
import os
P=os.environ.get("RAW_DIR","data/raw").rstrip("/\\")+"/"   # folder with the 10 raw CSVs
os.makedirs("charts",exist_ok=True)
f=lambda k:glob.glob(P+f"*{k}*.csv")[0]
fm=pd.read_csv(f("01_fund_master")); nav=pd.read_csv(f("02_nav"),parse_dates=["date"])
aum=pd.read_csv(f("03_aum"),parse_dates=["date"]); sip=pd.read_csv(f("04_monthly"))
cat=pd.read_csv(f("05_category")); fol=pd.read_csv(f("06_industry")); sp=pd.read_csv(f("07_scheme"))
tx=pd.read_csv(f("08_investor"),parse_dates=["transaction_date"]); hold=pd.read_csv(f("09_portfolio")).drop_duplicates(["amfi_code","stock_symbol"])
bm=pd.read_csv(f("10_bench"),parse_dates=["date"])
R={}
sns.set_theme(style="whitegrid"); BLUE="#1F4E8C"; EM="#10A37F"
def save(n): plt.tight_layout(); plt.savefig(f"charts/{n}.png",dpi=130); plt.close()
short=lambda s:re.sub(r" Fund","",s).replace(" - Regular Plan - Growth","").replace(" - Regular - Growth","").replace(" - Direct Plan - Growth"," (D)").replace(" - Direct - Growth"," (D)")
fm["short"]=fm.scheme_name.map(short)
# returns
pv=nav.pivot(index="date",columns="amfi_code",values="nav"); ret=pv.pct_change().dropna()
bp=bm.pivot(index="date",columns="index_name",values="close_value"); bret=bp.pct_change().dropna()
RF=0.065; rows=[]
for c in pv.columns:
    r=ret[c]; n=len(pv); yrs=lambda y:(pv[c].iloc[-1]/pv[c].iloc[-252*y-1])**(1/y)-1 if n>252*y else np.nan
    ann=r.mean()*252; vol=r.std()*np.sqrt(252); sh=(ann-RF)/vol
    ds=np.sqrt((np.minimum(r-RF/252,0)**2).mean())*np.sqrt(252); so=(ann-RF)/ds
    sl=stats.linregress(bret["NIFTY100"].loc[r.index],r); alpha=sl.intercept*252; beta=sl.slope
    dd=(pv[c]/pv[c].cummax()-1); mdd=dd.min(); tr=dd.idxmin(); pk=pv[c].loc[:tr].idxmax()
    var=np.percentile(r,5); cvar=r[r<=var].mean()
    te=(r-bret["NIFTY100"].loc[r.index]).std()*np.sqrt(252)
    rows.append(dict(amfi_code=c,cagr_1y=yrs(1),cagr_3y=yrs(3),ann_ret=ann,vol=vol,sharpe=sh,sortino=so,alpha=alpha,beta=beta,r2=sl.rvalue**2,max_dd=mdd,dd_peak=pk,dd_trough=tr,var95=var,cvar95=cvar,te=te))
m=pd.DataFrame(rows).merge(fm[["amfi_code","short","fund_house","sub_category","category","plan","expense_ratio_pct","risk_category"]],on="amfi_code")
for k in ["sharpe","alpha","max_dd"]: pass
rk=lambda s,asc=True:s.rank(pct=True,ascending=asc)*100
m["score"]=0.30*rk(m.cagr_3y)+0.25*rk(m.sharpe)+0.20*rk(m.alpha)+0.15*rk(m.expense_ratio_pct,False)+0.10*rk(m.max_dd)
m=m.sort_values("score",ascending=False).reset_index(drop=True); m.to_csv("metrics.csv",index=False)
R["daily_n"]=int(ret.size); R["ret_max"]=float(ret.abs().max().max()); R["days"]=len(pv)
R["start"]=str(pv.index.min().date()); R["end"]=str(pv.index.max().date())
eq=m[m.category=="Equity"]
# charts
# 1 nav rebased
plt.figure(figsize=(8,4)); 
reb=pv/pv.iloc[0]*100
for c in reb.columns: plt.plot(reb.index,reb[c],lw=.6,alpha=.6)
plt.title("All 40 schemes: NAV rebased to 100 (Jan 2022)"); plt.ylabel("Rebased NAV"); save("c1_nav")
# 2 AUM by AMC
aum["yr"]=aum.date.dt.year; a=aum.sort_values("date").groupby(["fund_house","yr"]).aum_lakh_crore.last().unstack()
a.sort_values(a.columns[-1],ascending=False).plot(kind="bar",figsize=(8,4),colormap="Blues"); plt.title("AUM by fund house, year-end (Rs lakh crore)"); plt.xticks(rotation=35,ha="right"); plt.xlabel(""); save("c2_aum")
R["aum_last"]=a.iloc[:,-1].sort_values(ascending=False).round(2).to_dict(); R["aum_cols"]=[int(x) for x in a.columns]
# 3 SIP
sip["d"]=pd.to_datetime(sip.month+"-01"); fig,ax=plt.subplots(figsize=(8,3.6)); ax.plot(sip.d,sip.sip_inflow_crore,color=EM,marker="o",ms=3)
i=sip.sip_inflow_crore.idxmax(); ax.annotate(f"Peak Rs {sip.sip_inflow_crore[i]:,.0f} cr",(sip.d[i],sip.sip_inflow_crore[i]),xytext=(-110,-10),textcoords="offset points",arrowprops=dict(arrowstyle="->")); ax.set_title("Monthly SIP inflow (Rs crore)"); save("c3_sip")
R["sip_first"]=[sip.month[0],int(sip.sip_inflow_crore[0])]; R["sip_peak"]=[sip.month[i],int(sip.sip_inflow_crore[i])]; R["sip_last"]=[sip.month.iloc[-1],int(sip.sip_inflow_crore.iloc[-1])]
R["sip_acc"]=[float(sip.active_sip_accounts_crore.iloc[0]),float(sip.active_sip_accounts_crore.iloc[-1])]
# 4 category heatmap
h=cat.pivot(index="category",columns="month",values="net_inflow_crore"); plt.figure(figsize=(8,4)); sns.heatmap(h,cmap="RdYlGn",center=0,cbar_kws={"label":"Rs crore"}); plt.title("Net inflow by category and month"); plt.xlabel(""); plt.ylabel(""); save("c4_cat")
tot=cat.groupby("category").net_inflow_crore.sum().sort_values(ascending=False); R["cat_top"]=tot.head(5).round(0).to_dict(); R["cat_bottom"]=tot.tail(2).round(0).to_dict()
# 5 folios
fol["d"]=pd.to_datetime(fol.month+"-01"); plt.figure(figsize=(8,3.4)); plt.plot(fol.d,fol.total_folios_crore,color=BLUE,marker="o"); plt.title("Industry folios (crore)"); save("c5_folio")
R["fol"]=[fol.month[0],float(fol.total_folios_crore[0]),fol.month.iloc[-1],float(fol.total_folios_crore.iloc[-1])]
# tx
tx.loc[tx.city=="Gurugram","state"]="Haryana"
tx["ym"]=tx.transaction_date.dt.to_period("M").astype(str)
R["tx_n"]=len(tx); R["tx_inv"]=tx.investor_id.nunique(); R["tx_mix"]=tx.transaction_type.value_counts().to_dict()
R["tx_amt_mix"]=(tx.groupby("transaction_type").amount_inr.sum()/1e7).round(0).to_dict()
s=tx[tx.transaction_type=="SIP"]
ag=s.groupby("age_group").amount_inr.mean().round(0); R["sip_age"]=ag.to_dict()
fig,ax=plt.subplots(1,2,figsize=(8,3.5)); sns.boxplot(data=s,x="age_group",y="amount_inr",order=sorted(s.age_group.unique()),ax=ax[0],color="#9CC3E6",showfliers=False); ax[0].set_title("SIP amount by age group (Rs)")
tx.drop_duplicates("investor_id").age_group.value_counts().sort_index().plot(kind="pie",ax=ax[1],autopct="%1.0f%%",colors=sns.color_palette("Blues",5)); ax[1].set_ylabel(""); ax[1].set_title("Investor age mix"); save("c6_demo")
R["age_mix"]=(tx.drop_duplicates("investor_id").age_group.value_counts(normalize=True)*100).round(1).to_dict()
st=tx.groupby("state").amount_inr.sum().sort_values()/1e7; plt.figure(figsize=(8,3.8)); st.plot(kind="barh",color=BLUE); plt.title("Transaction amount by state (Rs crore)"); plt.ylabel(""); save("c7_state")
R["state_amt_all"]=round(float(tx.amount_inr.sum()/1e7),0); R["state_top"]=st.sort_values(ascending=False).head(5).round(0).to_dict()
sc=tx.groupby("state").size().sort_values(ascending=False); R["state_cnt_top"]=sc.head(3).to_dict()
tier=tx.groupby("city_tier").amount_inr.sum(); R["tier"]=(tier/tier.sum()*100).round(1).to_dict(); R["tier_sip"]=s.groupby("city_tier").amount_inr.mean().round(0).to_dict()
R["gender"]=(tx.drop_duplicates("investor_id").gender.value_counts(normalize=True)*100).round(1).to_dict()
mv=tx.groupby("ym").size(); R["mv_first"]=[mv.index[0],int(mv.iloc[0])]; R["mv_last"]=[mv.index[-1],int(mv.iloc[-1])]
R["date_range"]=[str(tx.transaction_date.min().date()),str(tx.transaction_date.max().date())]
R["weekend_pct"]=round(float((tx.transaction_date.dt.dayofweek>=5).mean()*100),1)
# corr
sel=eq.head(10).amfi_code.tolist(); plt.figure(figsize=(6.5,5.2)); cm=ret[sel].corr(); cm.index=cm.columns=[fm.set_index("amfi_code").short[c][:18] for c in sel]; sns.heatmap(cm,cmap="Blues",annot=False,vmin=cm.values.min()); plt.title("Correlation of daily returns (top 10 equity funds)"); save("c8_corr")
R["corr_mean"]=float((cm.values.sum()-10)/90); R["corr_min"]=float(cm.values.min())
# sector
hh=hold.merge(fm[["amfi_code","short"]],on="amfi_code"); sec=hh.groupby("sector").weight_pct.mean().sort_values(ascending=False); plt.figure(figsize=(6.5,4)); 
plt.pie(sec.values,labels=sec.index,autopct="%1.0f%%",pctdistance=.8,wedgeprops=dict(width=.45),textprops={"fontsize":7}); plt.title("Average sector weight across equity funds"); save("c9_sector")
R["sec_top"]=sec.head(4).round(2).to_dict()
hhi=hh.groupby(["amfi_code","short"]).apply(lambda g:(g.groupby("sector").weight_pct.sum()**2).sum()).reset_index(name="hhi").sort_values("hhi",ascending=False); hhi.to_csv("sector_hhi.csv",index=False)
R["hhi_top"]=hhi.head(3)[["short","hhi"]].round(0).values.tolist(); R["hhi_low"]=hhi.tail(3)[["short","hhi"]].round(0).values.tolist(); R["n_hold_funds"]=int(hhi.shape[0])
# risk-return scatter
plt.figure(figsize=(7,4.4)); 
for sub,g in m.groupby("sub_category"): plt.scatter(g.vol*100,g.ann_ret*100,label=sub,s=35)
plt.xlabel("Volatility (% a year)"); plt.ylabel("Annualised return (%)"); plt.legend(fontsize=6,ncol=2); plt.title("Risk vs return, all 40 schemes"); save("c10_scatter")
# top10 scorecard bar
t=m.head(10)[::-1]; plt.figure(figsize=(7,3.8)); plt.barh(t.short.str[:30],t.score,color=EM); plt.title("Top 10 funds by composite score (0-100)"); save("c11_score")
# benchmark chart top5 eq
top5=eq.head(5).amfi_code.tolist(); end=pv.index[-1]; st3=pv.index[-756]
plt.figure(figsize=(8,4)); 
for c in top5: x=pv[c].loc[st3:]; plt.plot(x.index,x/x.iloc[0]*100,label=fm.set_index("amfi_code").short[c][:26])
for b,ls in [("NIFTY50","--"),("NIFTY100",":")]: x=bp[b].loc[st3:]; plt.plot(x.index,x/x.iloc[0]*100,ls,color="k",label=b)
plt.legend(fontsize=6); plt.title("Top 5 equity funds vs Nifty 50 / Nifty 100 (last 3 years, base 100)"); save("c12_bench")
# rolling sharpe
plt.figure(figsize=(8,3.6))
for c in top5: r=ret[c]; rs=(r.rolling(90).mean()*252-RF)/(r.rolling(90).std()*np.sqrt(252)); plt.plot(rs.index,rs,lw=.9,label=fm.set_index("amfi_code").short[c][:24])
plt.axhline(0,color="k",lw=.5); plt.legend(fontsize=6); plt.title("Rolling 90-day Sharpe ratio"); save("c13_rs")
# VaR bar
v=m[m.category=="Equity"].sort_values("var95").head(10)[::-1]; plt.figure(figsize=(7,3.6)); plt.barh(v.short.str[:28],v.var95*100,color="#C0392B"); plt.title("Worst 10 equity funds by 1-day VaR 95% (%)"); save("c14_var")
# cohort / sip continuity
tx["first_year"]=tx.groupby("investor_id").transaction_date.transform("min").dt.year
co=tx.groupby("first_year").agg(investors=("investor_id","nunique"),invested=("amount_inr",lambda x:0)).reset_index()
inv=tx[tx.transaction_type!="Redemption"]
coh=inv.assign(first_year=tx.loc[inv.index,"first_year"]).groupby("first_year").agg(total_inv_cr=("amount_inr",lambda x:x.sum()/1e7)); coh["avg_sip"]=s.assign(first_year=tx.loc[s.index,"first_year"]).groupby("first_year").amount_inr.mean()
coh["investors"]=tx.groupby("first_year").investor_id.nunique(); coh["top_fund"]=inv.assign(first_year=tx.loc[inv.index,"first_year"]).groupby(["first_year","amfi_code"]).amount_inr.sum().groupby(level=0).idxmax().map(lambda t:fm.set_index("amfi_code").short[t[1]])
R["cohort"]=coh.round(1).reset_index().values.tolist()
g=s.sort_values("transaction_date").groupby("investor_id"); cnt=g.size(); ok=cnt[cnt>=6].index
gap=g.transaction_date.apply(lambda x:x.diff().dt.days.mean()).loc[ok]
R["sip6"]=int(len(ok)); R["atrisk"]=int((gap>35).sum()); R["sip_inv"]=int(len(cnt)); R["gap_med"]=float(gap.median())
# recommender
rec={}
for lv in ["Low","Moderate","High","Very High"]:
    g2=m[m.risk_category==lv].nlargest(3,"sharpe")[["short","sharpe","cagr_3y"]]; rec[lv]=g2.round(2).values.tolist()
R["rec"]=rec
# summaries
R["top10"]=m.head(10)[["short","sub_category","cagr_3y","sharpe","alpha","expense_ratio_pct","max_dd","score"]].round(3).values.tolist()
R["bot5"]=m.tail(5)[["short","sub_category","cagr_3y","sharpe","score"]].round(3).values.tolist()
R["best_sharpe_eq"]=eq.nlargest(5,"sharpe")[["short","sharpe","sortino"]].round(2).values.tolist()
R["worst_dd"]=m.nsmallest(5,"max_dd")[["short","max_dd","dd_peak","dd_trough"]].assign(dd_peak=lambda d:d.dd_peak.astype(str).str[:10],dd_trough=lambda d:d.dd_trough.astype(str).str[:10]).round(3).values.tolist()
R["var_top"]=v.iloc[::-1].head(3)[["short","var95","cvar95"]].round(4).values.tolist()
R["te_top5"]=m[m.amfi_code.isin(top5)][["short","te","beta","alpha"]].round(3).values.tolist()
R["sub_avg"]=eq.groupby("sub_category")[["cagr_3y","sharpe","alpha","vol"]].mean().round(3).reset_index().values.tolist()
R["dr"]=m.groupby("plan").expense_ratio_pct.mean().round(2).to_dict()
R["cagr3_best"]=m.nlargest(3,"cagr_3y")[["short","cagr_3y"]].round(3).values.tolist()
R["alpha_pos"]=int((eq.alpha>0).sum()); R["n_eq"]=len(eq)
R["liquid_sharpe"]=m[m.sub_category.str.contains("Liquid")][["short","sharpe"]].round(1).values.tolist()
R["neg_sharpe"]=int((m.sharpe<0).sum())
R["bench_ret"]={b:round(float((bp[b].iloc[-1]/bp[b].iloc[-757])**(1/3)-1),4) for b in bp.columns}
json.dump(R,open("R.json","w"),indent=1,default=str)

