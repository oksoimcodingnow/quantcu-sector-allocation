from pathlib import Path
import shutil, hashlib, os
os.environ.setdefault("MPLCONFIGDIR",str(Path(__file__).resolve().parents[1]/"build"/"mpl-paper"))
import pandas as pd
import numpy as np
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
P=Path(__file__).resolve().parent
B=P.parent/"build"
D=P/"tables"
G=P/"figures"
ink,teal,rust,gray="#122E43","#007469","#B74616","#596F83"
def read(k):
    return pd.read_csv(D/(k+".csv"),index_col=0,keep_default_na=False)

def save(fig,k,folder=G,label=None):
    if label:
        fig.text(.5,1.01,label,ha="center",va="bottom",fontsize=9,weight="bold",color=rust)
    for ext in ("svg","pdf","png"):
        fig.savefig(folder/(k+"."+ext),metadata={"Title": label} if label else None,dpi=320,bbox_inches="tight",pad_inches=.12,facecolor="white")
    plt.close(fig)

def axis(a,d="y"):
    a.spines[:].set_visible(False)
    a.tick_params(length=0,pad=5)
    a.set_axisbelow(True)
    a.grid(visible=True,axis=d,color="#dbe3e7",linewidth=.65)

def figures(tables=D,folder=G,label=None):
    def data(key):
        return pd.read_csv(tables/(key+".csv"),index_col=0,keep_default_na=False)

    mpl.rcParams.update({"font.size":10,"axes.titlesize":11,"axes.titleweight":"bold",
        "text.color":ink,"axes.labelcolor":ink,"xtick.color":ink,"ytick.color":ink,
        "pdf.fonttype":42,"legend.frameon":False,"svg.hashsalt":"quantcu"})
    for k in ["F01","F02"]:
        f,a=plt.subplots(figsize=(7.3,2.1))
        a.axis("off")
        blocks=data(k)
        for j,(_,row) in enumerate(blocks.iterrows()):
            x=j*.255
            a.add_patch(plt.Rectangle((x,.34),.231,.62,fc=["#e9eff4","#d5eee8","#e9eff4","#fae9df"][j]))
            a.text(x+.115,.80,row.iloc[0],weight="bold",ha="center",fontsize=9.5)
            a.text(x+.115,.54,row.iloc[1].replace("|","\n"),ha="center",va="center",fontsize=9)
            if j<3: a.text(x+.243,.63,"›",ha="center",va="center",weight="bold",color=gray,fontsize=15)
        a.text(0,.09,("Regime change can make past averages misleading. Lower volatility may coincide with lower Sharpe."
                  if k=="F01" else "First fit   Dec 2004 – Nov 2009     /     Trade   Dec 2009 close     /     First holding   Jan 2010"),fontsize=8.7)
        save(f,k,folder,label)
    d=data("F03")
    f,a=plt.subplots(figsize=(7.3,4.7))
    axis(a,"x")
    y=np.arange(9)
    for j,(key,color) in enumerate(zip(d,[gray,rust,teal])):
        bars=a.barh(y+(j-1)*.25,d[key],.21,color=color,label=key)
        i=d.index.get_loc("XLP")
        a.text(d[key].iloc[i]+1,y[i]+(j-1)*.25,f"{d[key].iloc[i]:.2f}%",va="center",fontsize=8.5)
    a.set(yticks=y,yticklabels=d.index,xlim=(0,100))
    a.xaxis.set_major_formatter(PercentFormatter(100,0))
    a.invert_yaxis()
    a.legend(ncol=3,loc="upper right")
    save(f,"F03",folder,label)
    for k in ("F04","F06"):
        d=data(k)
        two=k=="F04"
        f,axes=plt.subplots(2 if two else 1,1,figsize=(7.3,4.6 if two else 2.8),sharex=True,squeeze=False)
        a=axes[0,0]
        x=pd.PeriodIndex(d.index,freq="M").to_timestamp(how="end").normalize()
        for j,col in enumerate(d.columns[:2]):
            a.plot(x,d[col],color=[rust,teal][j],ls=["--","-"][j],lw=1.65,label=col)
        a.set_title("Annualized volatility   /   trailing 12 months" if two else "Largest sector target   /   C3",loc="left")
        a.legend(loc="upper left",ncol=2,fontsize=9)
        a.set_ylim(0, max(d.iloc[:,:2].max())*1.2)
        a.yaxis.set_major_formatter(PercentFormatter(100,0))
        if two:
            b=axes[1,0]
            b.plot(x,d.Correlation,color=ink,lw=1.8)
            b.set_title("Mean of 36 pairwise correlations   /   trailing 12 months",loc="left")
            b.set_ylim(min(0, d.Correlation.min()-.02) if label else 0,1)
            f.subplots_adjust(hspace=.36)
        else:
            a.axhline(25,lw=.8,color=ink,ls=":")
        for b in axes[:,0]:
            axis(b)
            if two: b.axvspan(pd.Timestamp("2020-02-01"),pd.Timestamp("2020-03-31"),fc="#f9dfaf",zorder=-2)
            ticks=x[x.month==1]
            b.set_xticks(ticks,ticks.year,fontsize=8.5)
            b.set_xlim(x[0],x[-1])
        save(f,k,folder,label)
    f,axes=plt.subplots(1,2,figsize=(7.3,3),sharey=True)
    for a,(metric,d) in zip(axes,data("F05").groupby(level=0,sort=False)):
        axis(a,"x")
        a.axvline(0,color=gray,ls="--",lw=1)
        for j,r in enumerate(d.itertuples()):
            color=teal if d.iloc[j]['Holm p']<.05 else ink
            a.hlines(j,r.Low,r.High,color=color,lw=2)
            a.scatter(r.Gap,j,marker="D" if d.iloc[j]["Holm p"]<.05 else "o",color=color,s=24,zorder=3)
        a.set_title("Net Sharpe" if metric=="Sharpe" else "Volatility (pp)",loc="left")
        a.set_yticks(range(len(d)),d.Pair)
        a.set_ylim(len(d)-.5,-.5)
        a.locator_params(axis="x",nbins=5)
    save(f,"F05",folder,label)
    f, a = plt.subplots(figsize=(8, 3.5))
    sector_weights(a, data("F08_train") / 100)
    a.set_title("C3 target sector weights | training", loc="left")
    save(f, "F08_train", folder, label)


def sector_weights(ax, weights, *, month_end=False):
    months = pd.PeriodIndex(weights.index, freq="M")
    dates = months.to_timestamp(how="end" if month_end else "start").normalize()
    ax.stackplot(dates, *weights.to_numpy().T, labels=weights.columns,
                 colors=plt.get_cmap("tab10").colors[:len(weights.columns)])
    ax.set_ylim(0, 1)
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    axis(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -.16), ncol=5, fontsize=8)

def render():
    D.mkdir(exist_ok=True)
    G.mkdir(exist_ok=True)
    for k in ("T02 T04 T05 T06 T07 T08 F03 F04 F05 F06 F08_train A09_covid A04_drift A05_dsr A06_periods A06_annual A06_te A06_paired A06_gross A07_fixed A07_grid A08_monitor A14_intervals A15_exit window_errors cap_exit method_checks issuer_checks risk cap25 trial_log").split():
        shutil.copyfile(B/(k+".csv"),D/(k+".csv"))
    def write(k,heads,rows):
        for folder in (B,D):
            pd.DataFrame(rows,columns=heads).to_csv(folder/(k+".csv"),index=False,encoding="utf-8-sig")
    write("T01",["เกณฑ์","ช่วงวัด","วิธีตัดสิน"],[
        ["คัดเลือก","ฝึก 12 ปี","เลือก Sharpe สุทธิสูงสุดในกลุ่มที่ผ่านเกณฑ์รายปี"],
        ["ผลต่าง Sharpe","การประเมินภายหลัง","C3 ลบค่าสูงสุดของพอร์ตอ้างอิงทั้งสาม ต้องมากกว่าศูนย์"],
        ["ขาดทุนรายปี","ทุกปีปฏิทิน","ผลตอบแทนสุทธิทบต้นต้องไม่ต่ำกว่า −25% ในทุกปี"]])
    write("T03",["วิธีกำหนดน้ำหนัก","Diagonal","Sample","Constant-correlation shrinkage"],[
        ["Minimum variance","C1","C2","C3"],["Equal risk contribution","C4","C5","C6"]])
    write("F01",["Step","Channel","Description"],[
        [1,"Estimation","Noisy pairwise|correlations"],[2,"Shrinkage","Pull toward the|pairwise mean"],[3,"Allocation","Sector weights|and turnover"],[4,"Outcome","Volatility, costs|and net Sharpe"]])
    write("F02",["Step","Phase","Description"],[
        [1,"Warm-up","Nov 2004 to|Dec 2009"],[2,"Training","2010 to 2021|3 × 4 years"],[3,"Stress slice","Feb to Mar 2020|within training"],[4,"Held out","Sealed|dates pending"]])
    s=read("T06")
    assert s.loc["C3","Net Sharpe"]<s.loc["60/40","Net Sharpe"]
    assert (read("F06").Original>25+1e-6).sum()==141
    np.testing.assert_allclose(read("F08_train").sum(axis=1),100,atol=1e-6)
    figures()
    gallery()

entries=[
("T01","เกณฑ์ตัดสินของกองทุน","ลงทุนเต็มจำนวน ห้ามขายชอร์ตและกู้ยืม หาก Sharpe เท่ากันให้เลือกยอดซื้อขายต่ำกว่า แล้วจึงใช้รหัสที่น้อยกว่า หากไม่มีผู้ผ่านให้รายงานว่าไม่มีตัวเลือก","METHODOLOGY.md"),
("F01","การปรับสหสัมพันธ์อาจเปลี่ยนความเสี่ยงได้อย่างไร","สมมติฐานคือการลดความคลาดเคลื่อนของสหสัมพันธ์อาจลดความผันผวน หากโครงสร้างตลาดเปลี่ยน ค่าเฉลี่ยเดิมอาจให้สัญญาณผิด","กรอบแนวคิด"),
("T02","ข้อมูลรายวันและการตรวจสอบย้อนหลัง","Yahoo Finance ผ่าน yfinance สกุล USD ใช้ราคาปรับแล้วของ ETF และราคา Close ของ ^IRX ซึ่งขาด 5 วัน ใช้เฉพาะค่าล่าสุดก่อนซื้อขาย อายุไม่เกิน 7 วัน ไม่ทราบวันโหลดชุดเดิม ตรวจซ้ำ 19 ธ.ค. 2026 UTC ส่วนต่างจากรายงานกองทุน XLF ปีบัญชี 2016 เท่ากับ −37.20 bp และ XLU ปีบัญชี 2018 เท่ากับ −12.20 bp ยังอธิบายส่วนต่างไม่ได้ทั้งหมด","96–99 · HISTORICAL_AUDIT.md"),
("F02","เส้นเวลาและการซื้อขายครั้งแรก","ประมาณค่าจากผลตอบแทน 60 เดือนถึง พ.ย. 2009 ซื้อขายสิ้น ธ.ค. 2009 และรับผลตอบแทน ม.ค. 2010 ช่วงวิกฤตอยู่ภายในข้อมูลฝึก","44–48"),
("T03","หกวิธีจัดพอร์ตจากข้อมูลชุดเดียวกัน","เปรียบเทียบ C3 กับ C2 และ C6 กับ C5 เพื่อแยกผลการปรับสหสัมพันธ์ เทียบ C2 กับ C1 และ C5 กับ C4 เพื่อดูผลของการใช้สหสัมพันธ์ตัวอย่าง","36, 46"),
("F03","น้ำหนักเป้าหมายเดือนมกราคม 2010","ตัวอย่างหน้าต่างแรกใช้ข้อมูลชุดสั้น แถบแสดงสัดส่วนเงินลงทุนในแต่ละ ETF น้ำหนัก XLP สูงแม้หลังปรับสหสัมพันธ์","14–40"),
("T04","จากน้ำหนักหลังราคาเปลี่ยนถึงผลสุทธิ","รวมยอดซื้อและขายเทียบกับน้ำหนักที่เปลี่ยนตามราคา ค่าธรรมเนียม 10 bp ต่อมูลค่าซื้อขาย ผลสุทธิ = (1 − cQ)(1 + g) − 1 ดูน้ำหนักรายกองในภาคผนวก A04","44–48, 56"),
("T05","ความไวต่อการใช้ข้อมูลล่วงหน้า","คอลัมน์ +1M ใช้ราคาปิดขณะซื้อขาย ส่วน +2M ใช้ข้อมูลเดือนที่ถือ ทั้งสองใช้ตรวจความคลาดเคลื่อนเท่านั้น","60, 101"),
("T06","ผลสุทธิของพอร์ตต่อเนื่องตลอด 144 เดือน","C3 นำในหกวิธีด้วย Sharpe 1.09112 สูงกว่า EW 0.96009 แต่ต่ำกว่า 60/40 ที่ 1.19796 พอร์ตอ้างอิงที่สามคือ SPY 100% TO/yr คือมูลค่าซื้อขายต่อปีเป็นเท่าของพอร์ต รวมการลงทุนครั้งแรก","50, 58, 75"),
("F04","ความผันผวนและสหสัมพันธ์ย้อนหลัง 12 เดือน","กราฟบนแสดงความผันผวนสุทธิปรับเป็นรายปี กราฟล่างเฉลี่ยสหสัมพันธ์ 36 คู่ แถบสีแสดง ก.พ.–มี.ค. 2020 หน้าต่างที่ซ้อนกันมีข้อมูลร่วมกัน","69"),
("F05","ความไม่แน่นอนของผลต่างรายคู่","สุ่มบล็อกแบบวงกลมร่วมกัน 10,000 ครั้ง บล็อกละ 6 เดือน เส้นแสดงช่วง 95% รายคู่ รูปข้าวหลามตัดใช้เมื่อ p หลังปรับ Holm ต่ำกว่า 0.05 จาก 10 การทดสอบ ค่า DSR ของ C3 จาก 12 แบบเท่ากับ 0.999129 ซึ่งไม่บอกว่า C3 ชนะ C2","62, 71–72, 91"),
("T07","ต้นทุนและจุดคุ้มทุน","ใช้ต้นทุนเดียวกันทั้งสองฝั่ง หน่วย bp ต่อมูลค่าซื้อขาย C3 ตามหลัง 60/40 ตั้งแต่ต้นทุนศูนย์ จุดตัด 22.8 bp เป็นการเทียบกับ C1 เท่านั้น เทียบ SPY 100% แยกต่างหาก","64"),
("F06","น้ำหนักสูงสุดรายกลุ่มภายใต้เพดาน 25%","น้ำหนักเดิมของ C3 เกิน 25% ใน 141 จาก 144 เดือน หลังดูผลฝึกและก่อนเปิดข้อมูลทดสอบ เลือก C3 ที่จำกัดน้ำหนักรายกลุ่มที่ 25% เพื่อลดการกระจุกตัว","86–93"),
("T08","เกณฑ์เตือนและการหยุดลงทุน","ค่าเตือนมาจาก EW ปี 2010–2014 ช่วงติดตามปี 2015–2021 C3 มีเดือนเตือน 4 และ 3 เดือนตามลำดับซึ่งอาจซ้อนกัน ไม่มีสัญญาณขาย การใช้เงินสำรองยังรอยืนยัน","75–84")]

def gallery():
    body=["""<!doctype html><html lang="th"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>QuantCU · ภาพและตาราง</title><style>
body{max-width:940px;margin:auto;padding:4vw;color:#122e43;background:#f3f6f6;font:16px/1.65 Tahoma,sans-serif}
section{background:white;margin:24px 0;padding:3%;border-top:3px solid #007469;break-inside:avoid}b,a{color:#00695f}a{margin-right:12px}
img{width:100%}h2{margin:6px 0 16px;font-size:22px}div{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
td,th{padding:7px;text-align:right;border-bottom:1px solid #dee6e8}th{background:#e9f2f2}td:first-child,th:first-child{text-align:left}small{color:#596f83}article{margin:12px 0}
@media print{body{background:white;font:14pt 'TH Sarabun New',Tahoma}table{font:inherit}section{padding:0}article,nav{display:none}div{overflow:visible}}
</style><body><b>QUANTCU &nbsp; / &nbsp; THEME A &nbsp; / &nbsp; 2010–2021</b>
<h1>สหสัมพันธ์กับการจัดพอร์ต ETF รายกลุ่ม</h1>
<p>ชุดภาพและตารางสำหรับเขียนรายงาน · ผลช่วงฝึกเท่านั้น · พอร์ตอ้างอิง EW, 60/40 และ SPY 100% · ปิดชุดทดสอบไว้</p><nav>"""]
    body.extend(f'<a href="#{k}">{k}</a>' for k,*_ in entries)
    body.append('</nav>')
    for page,(k,title,note,source) in enumerate(entries,2):
        kind="ภาพ" if k.startswith("F") else "ตาราง"
        body.append(f'<section id="{k}"><b>หน้า {page} &nbsp; / &nbsp; {kind} {int(k[1:])}</b><h2>{title}</h2>')
        links=f'<a href="tables/{k}.csv">CSV</a>'
        if k.startswith("F"):
            body.append(f'<img src="figures/{k}.svg" alt="{title}">')
            links+="".join(f'<a href="figures/{k}.{e}">{e.upper()}</a>' for e in ("pdf","svg","png"))
        else:
            d=read(k)
            if k=="T02": d=d[["symbols","fields","first","last","rows"]]
            if k=="T06": d=d[["Net Sharpe","CAGR %","Vol %","Max DD %","TO/yr","Breaches"]]
            d=d.replace({"Behind at zero":"แพ้ที่ 0","Ahead through 500":"นำถึง 500"})
            body.append("<div>"+d.reset_index().to_html(index=False,border=0,float_format=lambda x:f"{x:.5f}" if k in ("T05","T06","T07") else f"{x:.4f}")+"</div>")
        body.append(f'<p>{note}</p><small>ที่มา · {source}</small><article>{links}</article></section>')
    body.append("<h2>ภาคผนวกและไฟล์ตรวจสอบ</h2>")
    if (P / "first-weights.md").is_file():
        body.append('<a href="first-weights.md">First rebalance weights</a>')
    body.append('<section><h2>น้ำหนักเป้าหมาย C3 ในช่วงฝึก</h2>'
                '<img src="figures/F08_train.svg" alt="C3 sector weights during training">'
                '<a href="figures/F08_train.pdf">PDF</a> '
                '<a href="figures/F08_train.svg">SVG</a> '
                '<a href="figures/F08_train.png">PNG</a> '
                '<a href="tables/F08_train.csv">CSV</a></section>')
    for f in sorted(D.glob("*.csv")):
        if f.stem not in {k for k,*_ in entries}:
            body.append(f'<a href="tables/{f.name}">{f.stem}</a> ')
    (P/"index.html").write_text("\n".join(body)+"</body></html>",encoding="utf8")
    files=[P/"index.html", P/"first-weights.md",*sorted(D.glob("*.csv")),*sorted(G.glob("*.*"))]
    (P/"manifest.sha256").write_text("".join(hashlib.sha256(f.read_bytes()).hexdigest()+"  "+f.relative_to(P).as_posix()+"\n" for f in files),encoding="utf8")

if __name__=="__main__":
    render()
