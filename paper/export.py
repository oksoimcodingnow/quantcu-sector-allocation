"""Executed in-memory after the final training cell by build_paper.py."""
from pathlib import Path
import json
out = Path(os.environ["QUANTCU_EXPORT"])
assert net8.index.equals(pd.period_range("2010-01","2021-12",freq="M"))
assert list(net8)==["C1","C2","C3","C4","C5","C6","EW","60/40","SPY"]
def emit(key, frame, index="Portfolio"):
    frame.to_csv(out/(key+".csv"),index_label=index,encoding="utf-8-sig")

src = pd.DataFrame(json.loads((out/"run.json").read_text(encoding="utf8"))["sources"])
src["symbols"]=src.symbols.map(", ".join)
src["missing"]=src.missing.map(json.dumps)
if not fresh_snapshot:
    fresh = json.loads(Path("audit-v1.1.json").read_text(encoding="utf8"))["fresh_run"]
    src["audit_utc"]=src.file.map({s["file"]:s.get("retrieved_utc") for s in fresh})
emit("T02",src,"Set")
emit("F03",100*six_weights[["C1","C2","C3"]],"ETF")
emit("F08_train",100*target_history.C3.unstack(),"Month")
covid_paths = net8[["C3", "EW", "60/40", "SPY"]]
covid_window = slice("2020-02", "2020-03")
covid_nav = (1 + covid_paths).cumprod()
covid_dd = 1 - covid_nav / covid_nav.cummax().clip(lower=1)
emit("A09_covid", pd.DataFrame({
    "Cumulative net return %": 100 * ((1 + covid_paths.loc[covid_window]).prod() - 1),
    "Max drawdown depth %": 100 * covid_dd.loc[covid_window].max(),
}))
details=[]
rows=[]
pre=targets_by_month[score_months[0]].C3*0
for j,m in enumerate(score_months[:2]):
    w=targets_by_month[m].C3
    r=ret_train.loc[m,w.index]
    q=(w-pre).abs().sum()
    g=w@r
    post=w*(1+r)/(1+g)
    np.testing.assert_allclose([q,g,(1-fee*q)*(1+g)-1],[turnover8.C3[m],gross8.C3[m],net8.C3[m]],atol=1e-10)
    rows.append([m,trade_dates[j].date(),quote_dates[j].date(),100*q,10000*fee*q,100*g,100*net8.C3[m]])
    details.append(pd.DataFrame({"Pre %":100*pre,"Target %":100*w,"Order pp":100*(w-pre),"Drift %":100*post}))
    pre=post
emit("T04",pd.DataFrame(rows,columns=["Month","Trade","RF quote","Q %","Fee bp","Gross %","Net %"]).set_index("Month"),"Month")
emit("A04_drift",pd.concat(details,keys=score_months[:2]),["Month","ETF"])
emit("T05",timing)
summary=scores8.loc["2010-2021"].copy()
summary["Breaches"]=limits_hit.sum()
np.testing.assert_allclose(summary["Net Sharpe"],annual_sharpe(net8),atol=1e-7)
emit("T06",summary)
emit("A06_periods",scores8,["Period","Portfolio"])
emit("A06_annual",100*annual8,"Year")
# Annualized dispersion of monthly active returns after costs.
active = net8[["EW", "60/40", "SPY"]].rsub(net8["C3"], axis="index")
assert active.shape == (144, 3) and np.isfinite(active.to_numpy()).all()
tracking_error = 100 * np.sqrt(12) * active.std(ddof=1)
emit("A06_te", tracking_error.to_frame("Annual TE pp"), "Benchmark")
emit("A06_paired",paired,"Contrast")
emit("A06_gross",100*gross8,"Month")
roll=vol12[["C2","C3"]].assign(Correlation=corr12)
assert roll.shape==(133,3) and not roll.isna().any().any()
emit("F04",roll,"Month")
emit("F05",inference,["Metric","Pair"])
emit("A05_dsr",pd.DataFrame({"Six":dsr,"Twelve":expanded_dsr(trial_paths),"Unique":expanded_dsr(trial_paths.loc[:,~trial_log["Identical to earlier path"]])}))
fees=curves.loc[[0,10,20]].T.copy()
fees.columns=["SR 0","SR 10","SR 20"]
emit("T07",fees.join(break_even.iloc[:,3:6]))
emit("A07_fixed",break_even.iloc[:,6:])
emit("A07_grid",curves,"bp")
emit("F06",pd.DataFrame({"Original":100*base_peaks.C3,"Capped":100*cap_peaks.C3}),"Month")
emit("A08_monitor",audit_stop)
paired_cap_intervals().to_csv(out/"A14_intervals.csv",index=False,encoding="utf-8-sig")
exit_grid.reset_index().to_csv(out/"A15_exit.csv",index=False,encoding="utf-8-sig")
emit("T08",pd.DataFrame([
["VaR95","EW 2010–14",">",100*warn_var,"เตือนเมื่อสิ้นเดือน"],
["ES95","EW 2010–14",">",100*warn_es,"เตือนเมื่อสิ้นเดือน"],
["Drawdown","ยอดสูงสุดสะสม","≥",100*stop_dd,"ขายสิ้นเดือนถัดไป ถือเงินสำรองเดือนที่สอง"],
["Year loss","ปีปฏิทิน",">",25,"บันทึกการผิดเกณฑ์เมื่อสิ้นปี"]],columns=["Risk","Basis","Rule","Loss %","Action"]).set_index("Risk"),"Risk")


if fresh_snapshot:
    # Values quoted in running text that are absent from the exhibit tables.
    first_corr = monthly_returns.corr()
    adjusted_corr = pd.DataFrame(c3_corr, index=C2.index, columns=C2.columns)
    wealth10 = 100 * (1 + net8.C3).prod()
    wealth20 = 100 * (1 + stress8.C3).prod()
    prose = [
        (128, "XLP variance x10000", "10.8070", C2.loc["XLP","XLP"] * 10000),
        (128, "XLP XLU covariance x10000", "8.2659", C2.loc["XLP","XLU"] * 10000),
        (128, "XLU variance x10000", "18.7639", C2.loc["XLU","XLU"] * 10000),
        (131, "XLP monthly vol %", "3.29", monthly_returns.XLP.std() * 100),
        (131, "XLU monthly vol %", "4.33", monthly_returns.XLU.std() * 100),
        (142, "Mean correlation", "0.6331", mean_corr(monthly_returns)),
        (142, "Intensity", "0.5307", delta),
        (142, "XLP XLU sample", "0.5805", first_corr.loc["XLP","XLU"]),
        (142, "XLP XLU adjusted", "0.6084", adjusted_corr.loc["XLP","XLU"]),
        (142, "XLP XLV sample", "0.7101", first_corr.loc["XLP","XLV"]),
        (142, "XLP XLV adjusted", "0.6692", adjusted_corr.loc["XLP","XLV"]),
        (169, "C6 XLP %", "17.53", six_weights.loc["XLP","C6"] * 100),
        (204, "January wealth", "98.5327", 100 * (1 + net8.C3.iloc[0])),
        (204, "February wealth", "100.7865", 100 * (1 + net8.C3.iloc[:2]).prod()),
        (277, "C3 monthly Sharpe", "0.31498", monthly_sr.C3),
        (277, "Hurdle", "0.00922", hurdle),
        (277, "C3 standard error", "0.09191", sr_se.C3),
        (283, "Trial correlation", "0.9345", trial_corr),
        (322, "C3 vs C1 crossover bp", "22.80", first_crossing("C3","C1")),
        (324, "Wealth 10bp", "430.65", wealth10),
        (324, "Wealth 20bp", "425.35", wealth20),
        (324, "Wealth difference", "5.30", wealth10 - wealth20),
        (355, "Worst C3 monthly loss %", "9.7992", -100 * net8.C3.min()),
        (357, "Calibration drawdown %", "15.93", 100 * cal_dd),
    ]
    pd.DataFrame(prose,columns=["Line","Claim","Frozen","Fresh"]).to_csv(out/"prose.csv",index=False)
