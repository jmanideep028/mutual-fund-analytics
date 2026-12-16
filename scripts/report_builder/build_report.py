"""Builds reports/Final_Report.pdf. Run analyze.py first. Put dashboard PNGs in dashboard_png/page1.png..page4.png to embed them."""
import json, pandas as pd
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, PageBreak, Table, TableStyle, Image, KeepTogether, NextPageTemplate)
from reportlab.platypus.tableofcontents import TableOfContents
R=json.load(open("R.json")); m=pd.read_csv("metrics.csv"); hhi=pd.read_csv("sector_hhi.csv")
BLUE=colors.HexColor("#1F4E8C"); EM=colors.HexColor("#10A37F"); LIGHT=colors.HexColor("#EAF1FA")
ss=getSampleStyleSheet()
B=ParagraphStyle("B",parent=ss["Normal"],fontName="Helvetica",fontSize=9.6,leading=14,spaceAfter=6)
H1=ParagraphStyle("H1",parent=ss["Heading1"],fontName="Helvetica-Bold",fontSize=17,textColor=BLUE,spaceBefore=4,spaceAfter=10)
H2=ParagraphStyle("H2",parent=ss["Heading2"],fontName="Helvetica-Bold",fontSize=12,textColor=EM,spaceBefore=8,spaceAfter=5,keepWithNext=1)
CAP=ParagraphStyle("CAP",parent=B,fontSize=8,leading=10,textColor=colors.grey,alignment=1)
BUL=ParagraphStyle("BUL",parent=B,leftIndent=14,bulletIndent=3,spaceAfter=3)
SM=ParagraphStyle("SM",parent=B,fontSize=7.5,leading=9,spaceAfter=0)
class Doc(BaseDocTemplate):
    def __init__(s,fn):
        super().__init__(fn,pagesize=A4,leftMargin=2*cm,rightMargin=2*cm,topMargin=2*cm,bottomMargin=1.8*cm,title="Mutual Fund Analytics Platform - Final Report",author="Jammalpur Manideep")
        s.addPageTemplates([PageTemplate("cover",[Frame(0,0,A4[0],A4[1],0,0,0,0)],onPage=s.cover),
                            PageTemplate("body",[Frame(2*cm,1.8*cm,A4[0]-4*cm,A4[1]-3.8*cm,0,0,0,0)],onPage=s.foot)])
    def cover(s,c,d):
        c.setFillColor(BLUE); c.rect(0,A4[1]-14*cm,A4[0],14*cm,fill=1,stroke=0)
        c.setFillColor(EM); c.rect(0,A4[1]-14.3*cm,A4[0],.3*cm,fill=1,stroke=0)
        c.setFillColor(colors.white); c.setFont("Helvetica-Bold",12); c.drawString(2.2*cm,A4[1]-3*cm,"BLUESTOCK FINTECH  |  CAPSTONE PROJECT")
        c.setFont("Helvetica-Bold",32); c.drawString(2.2*cm,A4[1]-6.5*cm,"Mutual Fund"); c.drawString(2.2*cm,A4[1]-8.2*cm,"Analytics Platform")
        c.setFont("Helvetica",13); c.drawString(2.2*cm,A4[1]-10*cm,"End-to-end data engineering, ETL, risk analytics and dashboard")
        c.setFont("Helvetica-Bold",16); c.drawString(2.2*cm,A4[1]-12.2*cm,"FINAL REPORT")
        c.setFillColor(colors.black); c.setFont("Helvetica",10.5)
        y=A4[1]-16*cm
        for a,b in [("Prepared by","Jammalpur Manideep, Data Analyst Intern, Bluestock Fintech Pvt. Ltd."),("Domain","Mutual Fund / Fintech"),("Data period","NAV: %s to %s | Transactions: %s to %s"%(R["start"],R["end"],*R["date_range"])),("Tools","Python, Pandas, NumPy, SciPy, SQLite, Matplotlib, Power BI / Tableau, Git"),("Report date","December 2026")]:
            c.setFont("Helvetica-Bold",10.5); c.drawString(2.2*cm,y,a); c.setFont("Helvetica",10.5); c.drawString(6*cm,y,b); y-=.9*cm
        c.setFont("Helvetica-Oblique",8); c.setFillColor(colors.grey)
        c.drawString(2.2*cm,2.2*cm,"Educational project. Data from AMFI India, mfapi.in, NSE/BSE public sources plus synthetic simulations. Not financial advice.")
        c.drawString(2.2*cm,1.7*cm,"Mutual fund investments are subject to market risks.")
    def foot(s,c,d):
        c.setFont("Helvetica",8); c.setFillColor(colors.grey); c.drawString(2*cm,1.1*cm,"Bluestock Fintech | Mutual Fund Analytics Capstone | Final Report"); c.drawRightString(A4[0]-2*cm,1.1*cm,f"Page {d.page}")
        c.setStrokeColor(EM); c.line(2*cm,1.5*cm,A4[0]-2*cm,1.5*cm)
    def afterFlowable(s,f):
        if isinstance(f,Paragraph) and f.style.name=="H1":
            s.notify("TOCEntry",(0,f.getPlainText(),s.page)) if f.style.name=="H1" else None
def P(t,st=B): return Paragraph(t,st)
def bl(items): return [Paragraph(i,BUL,bulletText="\u2022") for i in items]
def img(n,w=13.5,cap=None):
    from PIL import Image as PI
    iw,ih=PI.open(f"charts/{n}.png").size; h=w*ih/iw
    out=[Image(f"charts/{n}.png",w*cm,h*cm)]
    if cap: out.append(P(cap,CAP))
    return KeepTogether(out+[Spacer(1,6)])
def tbl(data,cw=None,fs=8,head=True,zebra=True,pad=3):
    data=[[Paragraph(str(c),ParagraphStyle("t",parent=SM,fontSize=fs,leading=fs+2,textColor=colors.white if (head and i==0) else colors.black,fontName="Helvetica-Bold" if (head and i==0) else "Helvetica")) for c in r] for i,r in enumerate(data)]
    t=Table(data,colWidths=cw,repeatRows=1 if head else 0)
    st=[("GRID",(0,0),(-1,-1),.3,colors.HexColor("#B8C4D6")),("VALIGN",(0,0),(-1,-1),"MIDDLE"),("TOPPADDING",(0,0),(-1,-1),pad),("BOTTOMPADDING",(0,0),(-1,-1),pad)]
    if head: st.append(("BACKGROUND",(0,0),(-1,0),BLUE))
    if zebra:
        for i in range(1,len(data)):
            if i%2==0: st.append(("BACKGROUND",(0,i),(-1,i),LIGHT))
    t.setStyle(TableStyle(st)); return t
pc=lambda x,d=1:f"{x*100:.{d}f}%"
S=[]
S+= [NextPageTemplate("body"),PageBreak()]
toc=TableOfContents(); toc.levelStyles=[ParagraphStyle("t1",fontName="Helvetica-Bold",fontSize=10.5,leftIndent=0,spaceBefore=6,leading=14),ParagraphStyle("t2",fontName="Helvetica",fontSize=9,leftIndent=14,leading=12)]
S+=[Paragraph("Table of Contents",ParagraphStyle("TT",parent=H1)),toc,PageBreak()]
eq=m[m.category=="Equity"]; top=m.iloc[0]
# 1 Exec summary
S+=[P("1. Executive Summary",H1),
P("This project built a complete Mutual Fund Analytics Platform for Bluestock Fintech. Raw public data about 40 Indian mutual fund schemes was cleaned with Python, stored in a 12-table SQLite star schema, analysed for return and risk, and presented through a four-page interactive dashboard. This report documents what was built, what the data shows, and how far the results can be trusted."),
P("Headline numbers",H2),
tbl([["What","Value"],
["Schemes / fund houses analysed","40 schemes (34 equity, 6 debt) from 10 fund houses"],
["NAV history",f"{R['daily_n']+40:,} daily NAV rows = 40 funds x {R['days']:,} business days ({R['start']} to {R['end']})"],
["Investor transactions",f"{R['tx_n']:,} transactions by {R['tx_inv']:,} investors, {R['date_range'][0]} to {R['date_range'][1]}"],
["Industry AUM, top 10 AMCs (Dec 2025)","Rs 62.74 lakh crore (SBI MF largest at Rs 12.50 lakh crore)"],
["Monthly SIP inflow",f"Rs {R['sip_first'][1]:,} crore (Jan 2022) to Rs {R['sip_peak'][1]:,} crore (Dec 2025), about 2.7x"],
["Industry folios",f"{R['fol'][1]} crore (Jan 2022) to {R['fol'][3]} crore (Dec 2025)"],
["Best composite score",f"{top.short} ({top.score:.1f} / 100)"],
["Best 3-year CAGR",f"{R['cagr3_best'][0][0]} ({pc(R['cagr3_best'][0][1])} a year)"],
["Highest risk",f"Small cap funds: worst drawdown {pc(R['worst_dd'][0][1])} ({R['worst_dd'][0][0]})"]],cw=[5.5*cm,11.5*cm],fs=8.5),
Spacer(1,8),P("Five key findings",H2)]
S+=bl([f"<b>Mid and large cap funds led on risk-adjusted return.</b> The top four composite scores are Mirae Asset Large Cap, HDFC Mid-Cap Opportunities, ICICI Pru Midcap and Kotak Flexicap.",
f"<b>Small cap funds paid poorly for their risk.</b> Their average volatility is {pc(R['sub_avg'][7][4])} a year against {pc(R['sub_avg'][5][4])} for large cap, yet their average 3-year CAGR is only {pc(R['sub_avg'][7][1])}.",
f"<b>SIP investing grew strongly.</b> Monthly inflow rose from Rs {R['sip_first'][1]:,} crore to Rs {R['sip_peak'][1]:,} crore, and active SIP accounts from {R['sip_acc'][0]} to {R['sip_acc'][1]} crore.",
f"<b>Direct plans are cheaper.</b> Average expense ratio is {R['dr']['Direct']}% for Direct and {R['dr']['Regular']}% for Regular plans, a 0.57 percentage point gap that compounds over years.",
"<b>The simulated data has limits.</b> Fund NAVs show almost no correlation with the benchmark indices, so regression alpha and beta are not meaningful here (Sections 7.4, 8.5 and 12). The workflow is correct; the data is the limiting factor."])
S.append(PageBreak())
# 2 Context
S+=[P("2. Business Context and Objectives",H1),
P("India's mutual fund industry manages over Rs 81 lakh crore across 1,908 schemes and 26.12 crore investor folios (December 2025). Monthly SIP inflows reached an all-time high of Rs 31,002 crore. Retail investors and advisors still struggle to compare funds fairly, because data is scattered across AMFI pages in different formats."),
P("2.1 Problems addressed",H2),
tbl([["ID","Problem","How this project solves it"],
["P1","Data is fragmented (TXT, PDF, HTML)","One ETL pipeline and one SQLite database"],
["P2","Hard to compare funds on a risk-adjusted basis","Sharpe, Sortino, drawdown, VaR for all 40 schemes"],
["P3","No easy benchmark tracking","Fund vs Nifty 50 / Nifty 100 comparison and tracking error"],
["P4","Investor behaviour is a blind spot","Demographic, geographic and cohort analysis"],
["P5","Reports are slow static PDFs","Refreshable four-page dashboard"]],cw=[1.2*cm,6.3*cm,9.5*cm]),Spacer(1,8),
P("2.2 Objectives and where they are delivered",H2),
tbl([["#","Objective","Report section"],["O1","Build an ETL pipeline","4"],["O2","Design a normalised SQL schema","6"],["O3","Exploratory data analysis","7"],["O4","Performance and risk metrics","8"],["O5","Interactive BI dashboard","10"],["O6","Investor transaction patterns","7.3 and 9"],["O7","Fund versus benchmark comparison","8.5"],["O8","Document and present the project","This report and the 12-slide deck"]],cw=[1.2*cm,9*cm,6.8*cm]),PageBreak()]
# 3 Data
S+=[P("3. Data Sources and Datasets",H1),
P("All data comes from public sources: AMFI India (NAV, AUM, folios, SIP), mfapi.in (live NAV through a free JSON API), and NSE/BSE (index levels). NAV values are anchored to real AMFI values and simulated forward. Investor transactions are synthetic but follow realistic distributions. This matters for how far conclusions can be generalised (Section 12)."),
tbl([["#","Dataset","Rows","Content"],["01","fund_master","40","Scheme code, AMC, category, expense ratio, risk grade, manager"],["02","nav_history","46,000","Daily NAV, 40 schemes, Jan 2022 to May 2026"],["03","aum_by_fund_house","90","AUM of 10 AMCs on 9 reporting dates"],["04","monthly_sip_inflows","48","SIP inflow, accounts, SIP AUM"],["05","category_inflows","144","Net inflow, 12 categories x 12 months"],["06","industry_folio_count","21","Folios split by equity, debt, hybrid"],["07","scheme_performance","40","Returns, Sharpe, alpha, beta as supplied"],["08","investor_transactions","32,778","SIP, Lumpsum, Redemption with demographics"],["09","portfolio_holdings","322","Top stock holdings of 34 equity funds"],["10","benchmark_indices","8,050","7 indices x 1,150 days"]],cw=[1*cm,4.2*cm,1.8*cm,10*cm]),
Spacer(1,6),P("Note: <i>09_portfolio_holdings.csv</i> was uploaded twice (byte-identical copies). One copy was kept so holdings are not counted twice.",B),PageBreak()]
# 4 ETL
S+=[P("4. System Architecture and ETL Pipeline",H1),
P("The pipeline follows Extract, Transform, Load, Analyse, Visualise. Each layer reads the output of the one before it, so the whole project can be re-run from the raw files with one command."),
tbl([["Layer","What happens","Tools"],
["1. Extract","Read the 10 CSV files; fetch live NAV for 6 schemes from mfapi.in (codes 125497, 119551, 120503, 118632, 119092, 120841)","pandas, requests"],
["2. Transform","Parse dates, sort, drop duplicates, check NAV > 0, forward-fill gaps, standardise text, add flags and derived columns","pandas, numpy"],
["3. Load","Create tables from schema.sql first, then append data (parents before children)","sqlite3, SQL"],
["4. Analyse","Returns, CAGR, Sharpe, Sortino, alpha, beta, drawdown, VaR, scorecard, cohorts","numpy, scipy"],
["5. Visualise","Four dashboard pages with slicers, plus 14 report charts","Power BI / Tableau, matplotlib"]],cw=[2.4*cm,11*cm,3.6*cm]),
P("4.1 Design choices that matter",H2)]
S+=bl(["<b>Paths use pathlib</b>, never hard-coded drive letters, so the code runs on any computer.","<b>Create tables from schema.sql, then append.</b> Using to_sql(if_exists='replace') would silently remove the primary-key, foreign-key and CHECK rules.","<b>Flag, do not delete</b> rows that look odd but cannot be proven wrong. Deleting 28% of transactions would bias every later result.","<b>Units in column names</b> (_crore, _lakh_crore, _pct) prevent mixing scheme-level and industry-level AUM.","<b>One master script</b> (run_pipeline.py) runs every step in order and writes a data-quality log."])
S.append(PageBreak())
# 5 cleaning
S+=[P("5. Data Cleaning and Quality Findings",H1),
P("Every cleaning step was logged. The table below lists the real issues found. A plain dropna() would have missed four of them."),
tbl([["#","Finding","Rows","Action taken"],
["1","NAV file already has every business day (no gaps)","0 imputed","Kept forward-fill as a safety net; report honestly that nothing needed fixing"],
["2","Gurugram appeared under both Delhi and Haryana","873","State set to Haryana"],
["3","Transactions dated Saturday or Sunday",f"9,231 ({R['weekend_pct']}%)","Kept, added is_weekend_txn flag"],
["4","SIP amounts below the Rs 500 scheme minimum","880","Kept, added sip_below_min_flag"],
["5","Investors with both Verified and Pending KYC on different dates","1,974","Kept per transaction; dim_investor stores latest status"],
["6","Liquid funds show extreme Sharpe in the supplied file (up to 7.68)","3 funds","Recomputed from NAV; not compared with equity"],
["7","AUM and folio files are on irregular dates, not quarterly or monthly","9 and 21 dates","Documented; not interpolated"],
["8","Duplicate holdings file","322 rows","One copy kept"]],cw=[.8*cm,7.2*cm,2.6*cm,6.4*cm]),
Spacer(1,8),P("Checks that passed: 0 duplicate (code, date) pairs; 0 NAV values at or below zero; largest single-day NAV move %s (no outliers above 10%%); weights of all 34 equity funds sum to 100 +/- 0.02; AUM in lakh crore matches AUM in crore; all expense ratios lie between 0.55%% and 1.64%%."%pc(R['ret_max'])),PageBreak()]
# 6 DB
S+=[P("6. Database Design",H1),
P("The SQLite database <i>bluestock_mf.db</i> has 12 tables in a star schema: 3 dimension tables describe things (fund, date, investor) and 9 fact tables record numbers (NAV, transactions, performance and so on). Every fact table points to a dimension through a foreign key."),
tbl([["Table","Type","Key columns","Rows"],["dim_fund","Dimension","amfi_code (PK)","40"],["dim_date","Dimension","date_id (PK), year, quarter, fiscal_year","1,612"],["dim_investor","Dimension","investor_id (PK), state, age_group","5,000"],["fact_nav","Fact","amfi_code + nav_date","46,000"],["fact_transactions","Fact","tx_id (PK), investor_id, amfi_code","32,778"],["fact_performance","Fact","amfi_code","40"],["fact_portfolio","Fact","amfi_code, stock_symbol","322"],["fact_aum","Fact","fund_house, aum_date","90"],["fact_sip_industry","Fact","month","48"],["fact_category_inflow","Fact","month, category","144"],["fact_folio","Fact","month","21"],["fact_benchmark","Fact","index_name, bm_date","8,050"]],cw=[4.2*cm,2.2*cm,8.2*cm,2.4*cm]),
Spacer(1,8),P("Quality rules inside the schema: CHECK constraints (nav > 0, amount_inr > 0, expense ratio between 0.1 and 2.5), foreign keys with PRAGMA foreign_keys = ON, and 7 indexes on join columns. After loading, <b>PRAGMA foreign_key_check</b> returned no rows and <b>PRAGMA integrity_check</b> returned ok. Twelve analytical SQL queries (JOIN, CTE, LAG, RANK OVER PARTITION BY, CASE WHEN) all ran without errors."),PageBreak()]
# 7 EDA
S+=[P("7. Exploratory Data Analysis",H1),P("7.1 Fund prices and industry growth",H2),
img("c1_nav",12,"Figure 1. NAV of all 40 schemes rebased to 100. Small and mid cap funds spread out most; liquid and gilt funds climb slowly."),
P(f"Industry AUM for the 10 largest fund houses reached Rs 62.74 lakh crore at the end of 2025. SBI Mutual Fund leads with Rs 12.50 lakh crore, then ICICI Prudential (10.74) and HDFC (9.30). The top three hold about half of the combined total."),
img("c2_aum",11.5,"Figure 2. Year-end AUM by fund house."),
P("7.2 SIP, category flows and folios",H2),
img("c3_sip",12,f"Figure 3. Monthly SIP inflow rose from Rs {R['sip_first'][1]:,} crore to the Rs {R['sip_peak'][1]:,} crore peak in Dec 2025."),
P(f"Active SIP accounts almost doubled from {R['sip_acc'][0]} crore to {R['sip_acc'][1]} crore. Total folios grew from {R['fol'][1]} to {R['fol'][3]} crore, so industry reach roughly doubled in four years."),
img("c5_folio",11,"Figure 4. Industry folio count in crore."),
P("Over the 12 months of FY 2024-25, Liquid funds took the largest net inflow (Rs %s crore), followed by Sectoral/Thematic (Rs %s crore), Flexi Cap (Rs %s crore), Large &amp; Mid Cap (Rs %s crore) and Short Duration (Rs %s crore). ELSS and Gilt were the smallest."%tuple(f"{v:,.0f}" for v in R['cat_top'].values())),
img("c4_cat",12,"Figure 5. Net inflow heatmap by category and month (green = money in, red = money out)."),
P("7.3 Investor behaviour",H2),
P(f"The 5,000 investors made {R['tx_mix']['SIP']:,} SIP, {R['tx_mix']['Lumpsum']:,} Lumpsum and {R['tx_mix']['Redemption']:,} Redemption transactions. SIPs are the most frequent but small: total SIP money is about Rs {R['tx_amt_mix']['SIP']:.0f} crore against Rs {R['tx_amt_mix']['Lumpsum']:.0f} crore for lumpsums and Rs {R['tx_amt_mix']['Redemption']:.0f} crore for redemptions. Investors aged 26-35 are the biggest group ({R['age_mix']['26-35']}%), and {R['gender']['Male']}% of investors are male."),
img("c6_demo",14,"Figure 6. SIP amount by age group (left) and investor age mix (right). Average SIP is similar across ages (Rs 10,900 to Rs 11,600)."),
img("c7_state",11.5,"Figure 7. Transaction amount by state. Haryana leads (Rs 37 crore, 3,609 transactions) after the Gurugram correction."),
P(f"T30 cities contribute {R['tier']['T30']}% of transaction value and B30 cities {R['tier']['B30']}%. Average SIP is almost the same in both (Rs {R['tier_sip']['T30']:,.0f} vs Rs {R['tier_sip']['B30']:,.0f}), so B30 investors are as willing to invest as T30 investors."),
P("7.4 Correlation and sector mix",H2),
img("c8_corr",9.5,f"Figure 8. Correlation of daily returns, top 10 equity funds. Average pairwise correlation is {R['corr_mean']:.3f}."),
P("<b>Warning:</b> real equity funds usually move together (correlation 0.7 to 0.95). Near-zero correlation shows that the NAV series were simulated independently for each fund. This is the most important data limitation in the project."),
img("c9_sector",9.5,"Figure 9. Average sector weight across the 34 equity funds with holdings data."),
P("Consumer Goods (14.2%), Diversified (12.1%), IT (11.4%) and Utilities (11.1%) are the largest average sector weights."),PageBreak()]
# 8 Performance
S+=[P("8. Fund Performance Analytics",H1),
P("All metrics were computed from daily NAV with the formulas below. 252 trading days a year and a risk-free rate of 6.5% (RBI repo rate proxy) were used."),
tbl([["Metric","Formula"],["Daily return","NAV(t) / NAV(t-1) - 1"],["CAGR","(NAV end / NAV start) ^ (1/years) - 1, using trading days (252 per year)"],["Sharpe","(annual return - 6.5%) / annual volatility"],["Sortino","(annual return - 6.5%) / downside volatility (only days below the risk-free daily rate)"],["Alpha, Beta","OLS regression of fund daily returns on Nifty 100 daily returns; alpha = intercept x 252"],["Max drawdown","minimum of (NAV / running maximum - 1)"],["Tracking error","std(fund return - benchmark return) x sqrt(252)"],["Scorecard","30% 3yr CAGR rank + 25% Sharpe rank + 20% alpha rank + 15% expense rank (lower is better) + 10% drawdown rank"]],cw=[3*cm,14*cm]),
P("Because the NAV history is 4.4 years long, a true 5-year CAGR cannot be computed from NAV. The 1-year and 3-year CAGRs are computed; the 5-year column in the supplied performance file was not recomputed.",B),
P("8.1 Risk versus return",H2),img("c10_scatter",11.5,"Figure 10. Annualised return against volatility for all 40 schemes."),
P("8.2 Fund scorecard: top 10",H2)]
rows=[["Rank","Fund","Type","3y CAGR","Sharpe","Exp. ratio","Max DD","Score"]]
for i,(n,sub,c3,sh,al,er,dd,sc) in enumerate(R["top10"],1): rows.append([i,n,sub,pc(c3),f"{sh:.2f}",f"{er:.2f}%",pc(dd),f"{sc:.1f}"])
S+=[tbl(rows,cw=[1.1*cm,5*cm,2.4*cm,1.8*cm,1.5*cm,1.8*cm,1.7*cm,1.5*cm]),Spacer(1,6),img("c11_score",10.5,"Figure 11. Composite score, top 10 funds."),
P("Bottom five: "+"; ".join(f"{n} ({sc:.1f})" for n,sub,c3,sh,sc in R['bot5'])+". HDFC Top 100 and UTI Mid Cap have negative Sharpe ratios, meaning they earned less than the 6.5% risk-free rate for the risk taken."),
P("8.3 Category comparison (equity funds, averages)",H2)]
rows=[["Sub-category","3y CAGR","Sharpe","Volatility"]]+[[a,pc(b),f"{c:.2f}",pc(e)] for a,b,c,d,e in R["sub_avg"]]
S+=[tbl(rows,cw=[5*cm,3*cm,3*cm,3*cm]),Spacer(1,4),
P("Flexi Cap (25.8%) and Mid Cap (20.6%) delivered the highest average 3-year CAGR. Small Cap had the lowest (8.0%) with the highest volatility (25.2%). ELSS shows the best average Sharpe but contains only one fund, so treat it with caution."),
P("8.4 Drawdowns",H2),
tbl([["Fund","Max drawdown","Peak date","Trough date"]]+[[a,pc(b),c,d] for a,b,c,d in R["worst_dd"]],cw=[5.5*cm,3*cm,3.5*cm,3.5*cm]),
P("The five deepest drawdowns are all small cap funds. SBI Small Cap (Direct) fell 52.6% from January 2023 to October 2025, meaning an investor needed a 111% gain just to break even."),
P("8.5 Benchmark comparison and tracking error",H2),img("c12_bench",12.5,"Figure 12. Top 5 equity funds against Nifty 50 and Nifty 100 over the last 3 years (base 100)."),
tbl([["Fund","Tracking error vs Nifty 100","Beta","Alpha (regression)"]]+[[a,pc(b),f"{c:.2f}",pc(d)] for a,b,c,d in R["te_top5"]],cw=[5.5*cm,4.5*cm,2.5*cm,4.5*cm]),
P(f"Over the last 3 years Nifty 50 returned {pc(R['bench_ret']['NIFTY50'])} a year and Nifty 100 {pc(R['bench_ret']['NIFTY100'])} a year in this dataset. The top 5 funds beat both by a wide margin. Tracking errors of 19% to 24% are very high (an index fund would be under 1%), because the funds and indices were simulated independently."),
P("<b>Important:</b> beta is about zero and R-squared about 0.001 for every fund. Regression alpha therefore just equals each fund's own annual return and carries no benchmark information. In this report, alpha is used as the project's rubric requires, but the simplified alpha in the supplied file (3-year return minus benchmark 3-year return) is the more usable figure for this dataset."),PageBreak()]
# 9 Advanced
S+=[P("9. Advanced Analytics and Risk",H1),P("9.1 Value at Risk (VaR 95%) and CVaR",H2),
P("VaR (95%) is the 5th percentile of daily returns: on 95% of days the loss should be smaller than this. CVaR is the average loss on the worst 5% of days."),
img("c14_var",10.5,"Figure 13. The ten equity funds with the largest 1-day VaR."),
tbl([["Fund","VaR 95% (1 day)","CVaR 95% (1 day)"]]+[[a,pc(b,2),pc(c,2)] for a,b,c in R["var_top"]],cw=[7*cm,4.5*cm,4.5*cm]),
P("Small cap funds carry the highest daily tail risk: on a bad day (1 in 20) they can lose over 2.5%, and the average of the worst days is about 3.2%."),
P("9.2 Rolling 90-day Sharpe ratio",H2),img("c13_rs",12,"Figure 14. Rolling 90-day Sharpe of the five top-ranked equity funds."),
P("Rolling Sharpe swings between strongly positive and negative, so a fund's ranking in one period does not guarantee the next. Investors should not pick a fund from a single snapshot."),
P("9.3 Investor cohort and SIP continuity",H2)]
rows=[["First-transaction year","Investors","Total invested (Rs crore)","Average SIP (Rs)","Top fund"]]+[[int(a),int(c),f"{b:.1f}",f"{d:,.0f}",e] for a,b,d,c,e in [(r[0],r[1],r[2],r[3],r[4]) for r in R["cohort"]]]
S+=[tbl(rows,cw=[3.5*cm,2.2*cm,3.8*cm,3*cm,4.5*cm]),Spacer(1,4),
P(f"The 2024 cohort holds nearly all investors (4,803 of 5,000) because the transaction data starts in January 2024 and ends in May 2025, so the 2025 cohort is very small (197 investors) and should not be compared directly."),
P(f"Of {R['sip_inv']:,} investors who made SIPs, {R['sip6']:,} made six or more. Their median gap between SIP payments is {R['gap_med']:.0f} days, and {R['atrisk']:,} of the {R['sip6']:,} ({R['atrisk']/R['sip6']*100:.0f}%) exceed the 35-day at-risk threshold. In real life, SIPs run every 30 days, so this very high rate shows that the synthetic transactions are not monthly schedules. The method is valid; the number should not be quoted as an industry statistic."),
P("9.4 Fund recommender",H2),P("The recommender takes an investor's risk level and returns the three funds with the highest Sharpe ratio in that risk grade."),]
rows=[["Risk level","#1","#2","#3"]]+[[k]+[f"{a} (Sharpe {b:.2f})" for a,b,c in v]+[""]*(3-len(v)) for k,v in R["rec"].items()]
S+=[tbl(rows,cw=[2.4*cm,4.9*cm,4.9*cm,4.9*cm]),Spacer(1,4),
P("Low-risk results are liquid and gilt funds with Sharpe at or below 0.5, since their return barely exceeds the 6.5% risk-free rate. This is expected, not an error."),
P("9.5 Sector concentration (HHI)",H2),
P("HHI is the sum of squared sector weights: higher means more concentrated. Highest: "+", ".join(f"{a} ({b:,.0f})" for a,b in R['hhi_top'])+". Lowest (most diversified): "+", ".join(f"{a} ({b:,.0f})" for a,b in R['hhi_low'])+". Funds with high HHI depend on a few sectors, so a bad quarter in those sectors hurts them more."),PageBreak()]
# 10 Dashboard
S+=[P("10. Interactive Dashboard",H1),
P("The Power BI (or Tableau) dashboard connects to the cleaned CSVs and the SQLite database and has four pages. Every page has at least two slicers."),
tbl([["Page","Main visuals","Slicers"],["1. Industry Overview","KPI cards (AUM, SIP, folios, schemes); AUM trend; AUM by AMC","Fund house, Year"],["2. Fund Performance","Return vs risk scatter (bubble = AUM); sortable scorecard; NAV vs benchmark","Fund house, Category, Plan"],["3. Investor Analytics","Amount by state; SIP/Lumpsum/Redemption donut; age vs average SIP; monthly volume","State, Age group, City tier"],["4. SIP and Market Trends","SIP bars + Nifty 50 line; category heatmap; top 5 categories FY25","Date range, Category"]],cw=[3.6*cm,9.2*cm,4.2*cm]),Spacer(1,8)]
pngs=[Path("dashboard_png")/f"page{i}.png" for i in range(1,5)]
cells=[]
for i,p in enumerate(pngs,1):
    if p.exists():
        from PIL import Image as PI
        iw,ih=PI.open(p).size
        cells.append([Image(str(p),8.2*cm,8.2*cm*ih/iw),P(f"Figure D{i}. Dashboard page {i}",CAP)])
    else:
        cells.append([P(f"[ Insert screenshot of dashboard page {i} here ]",CAP),Spacer(1,3*cm)])
grid=Table([[cells[0],cells[1]],[cells[2],cells[3]]],colWidths=[8.5*cm,8.5*cm])
grid.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("ALIGN",(0,0),(-1,-1),"CENTER")]))
S.append(grid)
S.append(PageBreak())
# 11 Recs
S+=[P("11. Recommendations",H1),P("For investors and advisors",H2)]
S+=bl(["<b>Prefer Direct plans</b> when comfortable choosing funds alone. The average expense-ratio saving is about 0.57 percentage points a year.","<b>Match fund to risk, not to last year's return.</b> Small cap funds had the deepest drawdowns (up to 52.6%); only investors with 7+ year horizons should hold them.","<b>Use risk-adjusted measures (Sharpe, Sortino, drawdown)</b> next to returns when shortlisting funds.","<b>Check portfolio concentration.</b> Prefer lower-HHI funds if you want diversification.","<b>Review laggards:</b> HDFC Top 100 and UTI Mid Cap earned less than the risk-free rate over three years in this dataset."])
S+=[P("For Bluestock Fintech",H2)]
S+=bl(["Replace simulated NAV and transaction data with live AMFI / mfapi.in data and re-run the pipeline; the code is already parameterised for this.","Schedule the ETL script to run every weekday evening so the dashboard stays current.","Add an alert for SIP investors whose payment gap exceeds 35 days, and test it on real data first.","Add portfolio-overlap and Monte Carlo projection modules as the next development stage."])
S+=[P("12. Limitations",H1)]
S+=bl(["<b>Simulated NAV.</b> NAV paths are anchored to real values but simulated forward, with near-zero correlation between funds and benchmarks (average %.3f). Beta, alpha, correlation and tracking-error conclusions are not reliable."%R['corr_mean'],
"<b>Synthetic transactions.</b> Behaviour statistics (SIP gaps, age mix, state split) show method, not real market behaviour.",
"<b>Short windows.</b> Transactions cover 17 months; NAV covers 4.4 years, so 5-year CAGR cannot be computed and cohorts are uneven.",
"<b>Simplified supplied columns.</b> In the supplied performance file, alpha is return minus benchmark return, Morningstar ratings are simulated from Sharpe, and 3 Liquid funds have unusable Sharpe values. This report recomputes metrics from NAV; the two sources differ and both are kept.",
"<b>Ranking method.</b> The scorecard uses percentile ranks and a fixed weighting, so small differences in rank are not meaningful and results depend on the weights. Regression alpha (20% weight) is close to raw return in this data.",
"<b>Liquid and gilt funds</b> are ranked in the same scorecard as equity funds, which is not a like-for-like comparison.",
"<b>Not financial advice.</b> This is a learning project."])
S+=[P("13. Conclusion",H1),
P("The project met all eight objectives. A reproducible pipeline cleaned and loaded ten datasets into a 12-table database with zero constraint violations. Return and risk metrics were computed for all 40 schemes, a transparent 0-100 scorecard ranked them, and a four-page dashboard presents the results. The analysis shows how a data team separates real information (growth of SIPs, cost gap between Direct and Regular plans, small cap drawdown risk) from artefacts of synthetic data (zero correlation, very high tracking error). Pointing out those artefacts, rather than hiding them, is what makes the results trustworthy."),
P("Appendix A. Full metrics for all 40 schemes",H1),
P("Sorted by composite score. CAGR 1y/3y and volatility are annual; Sharpe and Sortino use Rf = 6.5%.")]
rows=[["#","Scheme","Type","1y CAGR","3y CAGR","Vol","Sharpe","Sortino","Max DD","VaR95","ER %","Score"]]
for i,r in m.iterrows(): rows.append([i+1,r.short[:30],r.sub_category[:11],pc(r.cagr_1y),pc(r.cagr_3y),pc(r.vol),f"{r.sharpe:.2f}",f"{r.sortino:.2f}",pc(r.max_dd),pc(r.var95,2),f"{r.expense_ratio_pct:.2f}",f"{r.score:.1f}"])
S+=[tbl(rows,cw=[.7*cm,4.2*cm,1.9*cm,1.25*cm,1.25*cm,1.1*cm,1.1*cm,1.2*cm,1.3*cm,1.2*cm,.9*cm,1.1*cm],fs=6.5,pad=1.2),
P("Appendix B. Files delivered",H1),
tbl([["Item","Location"],["ETL pipeline","scripts/etl_pipeline.py, scripts/run_pipeline.py"],["Database and schema","data/db/bluestock_mf.db (not committed), sql/schema.sql, sql/queries.sql"],["Notebooks","notebooks/01 to 05 (.ipynb)"],["Metric tables","fund_scorecard.csv, alpha_beta.csv, var_cvar_report.csv, sector_hhi.csv"],["Dashboard","dashboard/bluestock_mf.pbix and Dashboard.pdf"],["Report and slides","reports/Final_Report.pdf, reports/Bluestock_MF_Presentation.pptx"]],cw=[4.5*cm,12.5*cm])]
d=Doc("Final_Report.pdf"); 
S.insert(0,PageBreak()) if False else None
d.multiBuild(S)
print("done")
