# -*- coding: utf-8 -*-
from io import BytesIO
import os
import numpy as np
import pandas as pd
import streamlit as st


# ---------------------------
# Güvenli secrets/ENV okuma
# ---------------------------
def safe_secret(key, default=""):
    try:
        return st.secrets[key]
    except Exception:
        return os.environ.get(key, default)

# ---------------------------
# Opsiyonel ML
# ---------------------------
try:
    from sklearn.ensemble import IsolationForest
except Exception:
    IsolationForest = None

# ---------------------------
# Uygulama başlığı
# ---------------------------
st.set_page_config(page_title="Gelişmiş Risk Analizi", layout="wide")
st.title("Kurgan Öncesi **Gelişmiş** Risk Analizi ve Anomali Tespiti")
st.caption("Mizan + Satış/Alış Faturaları + Çoklu Banka ekstreleri ile risk skoru, mutabakat ve açıklama taslakları. "
           "⚠️ Bu araç iç denetim/uyum amaçlıdır.")

# ---------------------------
# Giriş
# ---------------------------
if "auth" not in st.session_state:
    st.session_state.auth = False

c1, c2, c3 = st.columns([2,2,1])
with c1:
    _user = st.text_input("Kullanıcı (opsiyonel):", value=st.session_state.get("user",""))
with c2:
    pwd = st.text_input("Parola:", type="password", help="Demo: demo")
with c3:
    if st.button("Giriş", type="primary"):
        APP_PASS = safe_secret("APP_PASS", "")
        if pwd.strip() in ("demo", APP_PASS):
            st.session_state.auth = True
            st.session_state.user = _user
            st.success("Giriş başarılı! Veri yükleme aktif.")
            st.rerun()
        else:
            st.session_state.auth = False
            st.error("Parola hatalı.")
if not st.session_state.auth:
    st.stop()
st.divider()

# ---------------------------
# Yardımcılar
# ---------------------------
def _read_any(file):
    """CSV/Excel toleranslı oku."""
    name = getattr(file, "name", "").lower()
    if name.endswith(".csv"):
        for args in [
            dict(sep=",", encoding="utf-8"),
            dict(sep=";", encoding="cp1254"),
            dict(sep=";", encoding="utf-8", engine="python"),
        ]:
            try:
                file.seek(0); return pd.read_csv(file, **args)
            except Exception:
                pass
        file.seek(0); return pd.read_csv(file, engine="python")
    try:
        return pd.read_excel(file)
    except Exception:
        file.seek(0); return pd.read_excel(file, engine="openpyxl")

def parse_amount(x):
    """Virgül/nokta ayracı normalize ederek sayılaştır."""
    if pd.isna(x): return np.nan
    s = str(x).replace("\u00A0", " ").strip()
    if s.count(",")==1 and s.count(".")>=1 and s.rfind(",")>s.rfind("."):
        s = s.replace(".", "").replace(",", ".")
    elif s.count(",")==0 and s.count(".")>=1 and not s.split(".")[-1].isdigit():
        s = s.replace(".", "")
    elif s.count(",")==1 and s.count(".")==0:
        s = s.replace(",", ".")
    try:
        return float(s)
    except Exception:
        return pd.to_numeric(s, errors="coerce")

def series0(df: pd.DataFrame, col: str | None) -> pd.Series:
    """Kolon yoksa sıfır seri döndür."""
    if col is None or col not in df.columns:
        return pd.Series(0.0, index=df.index, dtype="float64")
    return pd.to_numeric(df[col], errors="coerce").fillna(0.0).astype(float)

def normalize_mizan(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Başlık satırı gömülü Excel’lerde başlığı bulup normalize et."""
    df = df_raw.copy()
    header_row = None
    for i, row in df.iterrows():
        if row.astype(str).str.contains("HESAP KODU", case=False, na=False).any():
            header_row = i; break
    if header_row is not None:
        cols = df.iloc[header_row].tolist()
        df = df.iloc[header_row+1:].reset_index(drop=True)
        df.columns = [str(c).strip().upper().replace("İ","I") for c in cols]
    else:
        df.columns = [str(c).strip().upper().replace("İ","I") for c in df.columns]
    for c in df.columns:
        if any(k in c for k in ["BORC","ALACAK","BAKIYE","TUTAR","TOPLAM"]):
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df

def normalize_invoices(df_raw: pd.DataFrame) -> pd.DataFrame:
    df = df_raw.copy()
    df.columns = [c.replace("\n"," ").strip() for c in df.columns]
    dcol = next((c for c in df.columns if "tarih" in c.lower()), None)
    if dcol: df[dcol] = pd.to_datetime(df[dcol], errors="coerce", dayfirst=True, infer_datetime_format=True)
    acol = next((c for c in df.columns if ("toplam" in c.lower()) or ("tutar" in c.lower()) or ("amount" in c.lower())), None)
    if acol: df[acol] = df[acol].map(parse_amount)
    tcol = next((c for c in df.columns if "tür" in c.lower() or "tur" in c.lower() or "type" in c.lower()), None)
    if tcol: df[tcol] = df[tcol].astype(str).str.upper().str.replace("ALIŞ","ALIS")
    return df

def read_isbank_csv(file_obj, account_label="Hesap") -> pd.DataFrame:
    """İş Bankası CSV normalize."""
    try:
        df = pd.read_csv(file_obj, sep=";", encoding="cp1254", decimal=",", thousands=".")
    except Exception:
        file_obj.seek(0)
        df = pd.read_csv(file_obj, sep=";", encoding="utf-8", decimal=",", thousands=".")
    rename_map = {}
    for c in df.columns:
        u = str(c).strip().upper().replace("İ","I")
        if u in ("TARIH","TARİH"): rename_map[c]="Tarih"
        elif u=="TUTAR": rename_map[c]="Tutar"
        elif "ACIKLAMA" in u or "AÇIKLAMA" in u: rename_map[c]="Açıklama"
        elif u in ("ISLEM","İŞLEM"): rename_map[c]="İŞLEM"
        elif u in ("BAKIYE","BAKİYE"): rename_map[c]="Bakiye"
    df.rename(columns=rename_map, inplace=True)
    if "Tarih" in df.columns: df["Tarih"] = pd.to_datetime(df["Tarih"], dayfirst=True, errors="coerce")
    if "Tutar" in df.columns: df["Tutar"] = df["Tutar"].map(parse_amount)
    if "Tutar" in df.columns: df["Yön"] = np.where(df["Tutar"]>=0,"Giriş","Çıkış")
    else: df["Yön"] = ""
    if "Açıklama" in df.columns: df["IBAN"] = df["Açıklama"].str.extract(r"(TR\d{24})", expand=False)
    else: df["IBAN"] = np.nan
    df["Karşı VKN"] = ""
    if "İŞLEM" in df.columns:
        df["Kanal"] = df["İŞLEM"].map({"FA":"EFT","PH":"Ödeme","KM":"KMH","KP":"Kredi Kartı","DB":"Banka","DN":"Banka"}).fillna("BANKA")
    else:
        df["Kanal"] = "BANKA"
    df["Hesap"] = account_label
    return df

def month_period(series):
    return pd.to_datetime(series, errors="coerce", dayfirst=True).dt.to_period("M")

# ---------------------------
# Sidebar ayarları
# ---------------------------
st.sidebar.header("⚙️ Eşikler & Ağırlıklar")

exp_ratio_thr   = st.sidebar.slider("Gider/Ciro Eşiği", 0.3, 1.5, 0.8, 0.05)
cash_share_thr  = st.sidebar.slider("Nakit/Toplam Çıkış Eşiği", 0.05, 0.8, 0.25, 0.05)
pos_refund_thr  = st.sidebar.slider("POS İade/Pos Satış Eşiği", 0.0, 0.6, 0.15, 0.05)
wknd_share_thr  = st.sidebar.slider("Hafta Sonu Payı Eşiği", 0.05, 0.9, 0.35, 0.05)
big_txn_thr     = st.sidebar.number_input("Büyük Tekil Çıkış Alt Sınırı (TL)", value=100000, step=5000)
recon_tol       = st.sidebar.number_input("Mutabakat Toleransı (TL)", value=200.0, step=50.0)

weights = {
    "exp_ratio":   st.sidebar.slider("Ağırlık: Gider/Ciro", 0, 30, 20),
    "loss_add":    st.sidebar.slider("Ağırlık: Zarar Ek Puan", 0, 20, 10),
    "gross_margin":st.sidebar.slider("Ağırlık: Brüt Kâr Aykırılığı", 0, 20, 10),
    "neg_stock":   st.sidebar.slider("Ağırlık: Negatif Stok", 0, 30, 20),
    "vat":         st.sidebar.slider("Ağırlık: KDV Dengesizliği", 0, 30, 20),
    "cash":        st.sidebar.slider("Ağırlık: Yüksek Nakit Çıkışı", 0, 20, 12),
    "round_trip":  st.sidebar.slider("Ağırlık: Aynı Gün Giriş-Çıkış", 0, 20, 15),
    "pos_refund":  st.sidebar.slider("Ağırlık: Yüksek POS İade", 0, 20, 10),
    "wknd":        st.sidebar.slider("Ağırlık: Hafta Sonu Yoğunluğu", 0, 15, 8),
    "structuring": st.sidebar.slider("Ağırlık: Parçalı Ödeme", 0, 20, 12),
    "big_txn":     st.sidebar.slider("Ağırlık: Büyük Tekil Çıkış", 0, 20, 10),
    "ml":          st.sidebar.slider("Ağırlık: ML Anomali", 0, 20, 12),
    "recon":       st.sidebar.slider("Ağırlık: Banka-Fatura Uyuşmazlığı", 0, 25, 15),
    "concentration": st.sidebar.slider("Ağırlık: Karşı Taraf Yoğunlaşması", 0, 20, 10),
}

# ---------------------------
# Veri yükleme
# ---------------------------
st.subheader("📁 Veri Yükleme")
c1, c2, c3 = st.columns([1.2,1.2,1.6])
with c1:
    mizan_f  = st.file_uploader("Mizan", type=["xlsx","xls","csv"], key="mizan")
with c2:
    satis_f  = st.file_uploader("**Satış Faturaları** (opsiyonel)", type=["xlsx","xls","csv"], key="satis")
with c3:
    alis_f   = st.file_uploader("**Alış Faturaları** (opsiyonel)", type=["xlsx","xls","csv"], key="alis")

st.write("**Banka Ekstreleri (birden fazla dosya seçebilirsin)**")
bank_files = st.file_uploader("Banka Ekstreleri", type=["xlsx","xls","csv"], key="banks", accept_multiple_files=True)

# Örnek veri / gerçek veri
if mizan_f is None and satis_f is None and alis_f is None and not bank_files:
    st.info("Örnek verilerle çalışıyorum.")
    df_mizan = normalize_mizan(pd.DataFrame({
        "HESAP KODU":["600","610","391","190","770"],
        "ALACAK":[1_200_000,0,216_000,0,0],
        "BORC":[0,780_000,0,0,260_000],
        "HESAP ADI":["Yurtiçi Satışlar","Satışların Maliyeti","Hesaplanan KDV","Devreden KDV","Genel Yönetim Giderleri"]
    }))
    df_satis = pd.DataFrame({"Fatura Tarihi": pd.date_range("2025-01-01", periods=6, freq="MS"),
                             "Toplam":[10000,12000,11500,15000,14000,16000],
                             "VKN/TCKN":["1111111111"]*6})
    df_satis = normalize_invoices(df_satis)
    df_alis  = pd.DataFrame({"Fatura Tarihi": pd.date_range("2025-01-03", periods=6, freq="MS"),
                             "Toplam":[7000,9000,8500,11000,9000,10000],
                             "VKN/TCKN":["2222222222"]*6})
    df_alis = normalize_invoices(df_alis)
    bankA = pd.DataFrame({"Tarih": pd.date_range("2025-01-01", periods=10, freq="D"),
                          "Tutar":[5000,-3000,4500,-7000,12000,-4000,8000,-9000,3000,-15000],
                          "Açıklama":[""]*10})
    bankA["Yön"] = np.where(bankA["Tutar"]>=0,"Giriş","Çıkış"); bankA["Kanal"]="EFT"; bankA["Hesap"]="BankaA"
    df_bank = bankA
else:
    df_mizan = normalize_mizan(_read_any(mizan_f)) if mizan_f else pd.DataFrame()
    df_satis = normalize_invoices(_read_any(satis_f)) if satis_f else pd.DataFrame()
    df_alis  = normalize_invoices(_read_any(alis_f)) if alis_f else pd.DataFrame()
    banks = []
    for bf in bank_files or []:
        nm = getattr(bf,"name","").rsplit(".",1)[0]
        if nm.lower().find("is bank")>=0 or getattr(bf,"name","").lower().endswith(".csv"):
            banks.append(read_isbank_csv(bf, account_label=nm))
        else:
            dfb = _read_any(bf)
            if "Tarih" in dfb.columns: dfb["Tarih"]=pd.to_datetime(dfb["Tarih"], dayfirst=True, errors="coerce")
            if "Tutar" in dfb.columns: dfb["Tutar"]=dfb["Tutar"].map(parse_amount)
            if "Tutar" in dfb.columns and "Yön" not in dfb.columns:
                dfb["Yön"]=np.where(dfb["Tutar"]>=0,"Giriş","Çıkış")
            dfb["Kanal"]=dfb.get("Kanal","BANKA"); dfb["Hesap"]=nm
            banks.append(dfb)
    df_bank = pd.concat(banks, ignore_index=True) if banks else pd.DataFrame()

with st.expander("🧾 Önizleme", expanded=False):
    if not df_mizan.empty: st.write("**Mizan**"); st.dataframe(df_mizan.head(20), height=220)
    if not df_satis.empty: st.write("**Satış Faturaları**"); st.dataframe(df_satis.head(20), height=220)
    if not df_alis.empty:  st.write("**Alış Faturaları**");  st.dataframe(df_alis.head(20),  height=220)
    if not df_bank.empty:  st.write("**Banka (birleşik)**"); st.dataframe(df_bank.head(20),  height=220)

st.divider()

# ---------------------------
# Mizan/Fatura kuralları (Kaynak açıklamalarıyla)
# ---------------------------
st.subheader("🧮 Mizan/Fatura Kuralları")
rows = []; risk = 0

def add_row(title, pts, aciklama, kaynak):
    rows.append({"Risk Konusu": title, "Skor": pts, "Açıklama": aciklama, "Kaynak": kaynak})

# Mizan alanları
k_code = next((c for c in df_mizan.columns if "HESAP KODU" in c.upper() or "HESAP KOD" in c.upper()), None)
k_borc = next((c for c in df_mizan.columns if "BORC" in c.upper() and "BAKIYE" not in c.upper()), None)
k_alac = next((c for c in df_mizan.columns if "ALACAK" in c.upper() and "BAKIYE" not in c.upper()), None)
k_borc_bak = next((c for c in df_mizan.columns if "BORC BAKIYESI" in c.upper()), None)
k_alac_bak = next((c for c in df_mizan.columns if "ALACAK BAKIYESI" in c.upper()), None)

# Ciro kaynağı
ciro_kaynagi = st.radio("Ciro Kaynağı", ["Mizan 6xx", "Satış Faturaları"], index=0,
                        help="Satış faturası yüklüysen 'Satış Faturaları'nı seçebilirsin.")

# Ciro ve gider
total_rev, total_exp = 0.0, 0.0
rev_source = ""
exp_source = ""
if ciro_kaynagi=="Satış Faturaları" and not df_satis.empty:
    inv_amt_s  = next((c for c in df_satis.columns if "toplam" in c.lower() or "tutar" in c.lower() or "amount" in c.lower()), None)
    if inv_amt_s:
        total_rev = float(series0(df_satis, inv_amt_s).sum()); rev_source=f"Satış faturaları '{inv_amt_s}' toplamı"
    if not df_mizan.empty and k_code is not None:
        codes = df_mizan[k_code].astype(str).str.strip()
        total_exp = float(series0(df_mizan, k_borc)[codes.str.startswith("7")].sum()); exp_source="Mizan 7xx BORÇ toplamı"
else:
    if not df_mizan.empty and k_code is not None:
        codes = df_mizan[k_code].astype(str).str.strip()
        total_rev = float(series0(df_mizan, k_alac)[codes.str.startswith("6")].sum()); rev_source="Mizan 6xx ALACAK toplamı"
        total_exp = float(series0(df_mizan, k_borc)[codes.str.startswith("7")].sum()); exp_source="Mizan 7xx BORÇ toplamı"

expense_ratio = abs(total_exp)/abs(total_rev) if total_rev else np.nan
if total_rev and not np.isnan(expense_ratio) and expense_ratio > exp_ratio_thr:
    pts = weights["exp_ratio"] + (weights["loss_add"] if expense_ratio>1 else 0)
    add_row("Yüksek Gider/Ciro", pts,
            f"Gider/Ciro %{expense_ratio*100:.1f}",
            f"Ciro Kaynağı: {rev_source}; Gider Kaynağı: {exp_source}")

# Brüt kâr
def _find_amt_col(df: pd.DataFrame):
    return next((c for c in df.columns if ("toplam" in c.lower()) or ("tutar" in c.lower()) or ("amount" in c.lower())), None)

def calc_cogs_from_mizan(df_mizan, k_code, k_borc, k_alac) -> float:
    if df_mizan.empty or k_code is None:
        return 0.0
    mask = df_mizan[k_code].astype(str).isin(["610","620"])
    borc_sum = float(series0(df_mizan, k_borc)[mask].sum()) if k_borc else 0.0
    alac_sum = float(series0(df_mizan, k_alac)[mask].sum()) if k_alac else 0.0
    net = borc_sum - alac_sum
    return abs(net)

try:
    cost = calc_cogs_from_mizan(df_mizan, k_code, k_borc, k_alac)
    cost_source = "Mizan 610/620 net BORÇ"
    if (cost == 0.0) and not df_alis.empty:
        alis_amt_col = _find_amt_col(df_alis)
        if alis_amt_col:
            cost = float(series0(df_alis, alis_amt_col).sum()); cost_source=f"Alış faturaları '{alis_amt_col}' toplamı"
    gross_margin = (total_rev - cost)/total_rev if total_rev else np.nan
    if total_rev and not np.isnan(gross_margin) and (gross_margin<0.05 or gross_margin>0.8):
        pts = weights["gross_margin"]; risk += pts
        add_row("Aykırı Brüt Kâr Marjı", pts,
                f"Brüt kâr marjı %{gross_margin*100:.1f} (Maliyet={cost:,.0f} TL)",
                f"Ciro: {rev_source}; Maliyet: {cost_source}")
except Exception:
    pass

# Negatif stok 150-159
if not df_mizan.empty and k_code is not None:
    mask_15x = df_mizan[k_code].astype(str).str.match(r"15[0-9]")
    vals = series0(df_mizan, k_borc_bak) - series0(df_mizan, k_alac_bak)
    if (vals[mask_15x] < 0).any():
        pts = weights["neg_stock"]; risk += pts
        add_row("Negatif Stok", pts, "150-159 hesaplarında negatif bakiye tespit.",
                "Kaynak: Mizan 150-159; Net Bakiye = BORÇ Bakiye − ALACAK Bakiye")

# KDV 190/191 vs 391 (net)
vat_recv = np.nan; vat_pay=np.nan
if not df_mizan.empty and k_code is not None:
    series_any = series0(df_mizan, k_borc_bak) - series0(df_mizan, k_alac_bak)
    codes = df_mizan[k_code].astype(str).str.strip()
    vat_recv = float(series_any[codes.isin(["190","191"])].sum())
    vat_pay  = float(series_any[codes=="391"].sum())
if not np.isnan(vat_recv):
    net = vat_recv - (0 if np.isnan(vat_pay) else vat_pay)
    if net>0 and ((total_rev and net>0.2*abs(total_rev)) or net>150_000):
        pts = weights["vat"]; risk += pts
        add_row("Olağandışı KDV Alacağı", pts, f"Net iade/alış KDV {net:,.0f} TL",
                "Kaynak: Mizan 190/191 (alınan KDV) – 391 (hesaplanan KDV)")

rule_df = pd.DataFrame(rows, columns=["Risk Konusu","Skor","Açıklama","Kaynak"]) if rows else pd.DataFrame(columns=["Risk Konusu","Skor","Açıklama","Kaynak"])
st.dataframe(rule_df, height=240)
st.divider()

# ---------------------------
# Banka riskleri
# ---------------------------
st.subheader("🏦 Banka Riskleri (Tüm Hesaplar)")
bk = df_bank.copy()
if not bk.empty:
    b_date = next((c for c in bk.columns if "tarih" in c.lower()), None)
    b_amt  = next((c for c in bk.columns if "tutar" in c.lower() or "amount" in c.lower()), None)
    b_dir  = next((c for c in bk.columns if "yön" in c.lower() or "yon" in c.lower()), None)
    b_desc = next((c for c in bk.columns if "açıklama" in c.lower() or "aciklama" in c.lower()), None)
    b_iban = next((c for c in bk.columns if "iban" in c.lower()), None)
    b_vkn  = next((c for c in bk.columns if "vkn" in c.lower() or "tckn" in c.lower()), None)
    b_chan = next((c for c in bk.columns if "kanal" in c.lower() or "channel" in c.lower()), None)

    if b_amt:  bk["__amt"]=bk[b_amt].map(parse_amount)
    else:      bk["__amt"]=np.nan
    if b_date: bk["__date"]=pd.to_datetime(bk[b_date], errors="coerce", dayfirst=True)
    else:      bk["__date"]=pd.NaT

    if b_dir:
        dd = bk[b_dir].astype(str).str.lower()
        in_mask  = dd.str.contains(r"giri|alacak|pos.*sat", regex=True)
        out_mask = dd.str.contains(r"çık|cik|borç|odeme|iade|nakit çek|nakit cek", regex=True)
        bk["__in"]  = in_mask | (bk["__amt"]>0)
        bk["__out"] = out_mask | (bk["__amt"]<0)
    else:
        bk["__in"]  = bk["__amt"]>0
        bk["__out"] = bk["__amt"]<0

    bk["__abs"]=bk["__amt"].abs()
    bk["__dow"]=bk["__date"].dt.dayofweek
    bk["__hour"]=bk["__date"].dt.hour
    bk["__day"]=bk["__date"].dt.date
else:
    b_date=b_amt=b_dir=b_desc=b_iban=b_vkn=b_chan=None

bank_rows=[]; bank_pts=0
if not bk.empty:
    total_abs = bk["__abs"].sum()

    # Nakit yoğunluğu
    if b_chan:
        cash_mask = bk[b_chan].astype(str).str.upper().str.contains("NAKIT", na=False)
    else:
        cash_mask = bk[b_desc].astype(str).str.upper().str.contains("NAKIT", na=False) if b_desc else False
    cash_out = bk.loc[bk["__out"] & cash_mask, "__abs"].sum()
    total_out = bk.loc[bk["__out"], "__abs"].sum()
    cash_share = (cash_out/total_out) if total_out else 0.0
    if cash_share > cash_share_thr:
        p=weights["cash"]; bank_pts+=p; risk+=p
        bank_rows.append(("Yüksek Nakit Çıkışı", p, f"Nakit/Toplam çıkış %{cash_share*100:.1f}"))

    # Aynı gün aynı tutar giriş-çıkış (round-trip)
    pairs=0
    for _, g in bk.groupby("__day"):
        in_amts  = set(np.round(g.loc[g["__in"],"__abs"],2).tolist())
        out_amts = set(np.round(g.loc[g["__out"],"__abs"],2).tolist())
        pairs += len(in_amts.intersection(out_amts))
    if pairs>=3:
        p=weights["round_trip"]; bank_pts+=p; risk+=p
        bank_rows.append(("Aynı Gün Aynı Tutar Giriş-Çıkış", p, f"{pairs} eşleşme"))

    # POS iade oranı
    pos_ratio=None
    if b_chan:
        pos=bk[bk[b_chan].astype(str).str.upper().str.contains("POS", na=False)]
        refunds = pos.loc[pos["__out"], "__abs"].sum()
        sales   = pos.loc[pos["__in"], "__abs"].sum()
        pos_ratio = (refunds/sales) if sales else 0.0
        if pos_ratio > pos_refund_thr:
            p=weights["pos_refund"]; bank_pts+=p; risk+=p
            bank_rows.append(("Yüksek POS İade Oranı", p, f"%{pos_ratio*100:.1f}"))

    # Hafta sonu yoğunluğu
    wknd = bk[bk["__dow"].isin([5,6])]["__abs"].sum()
    wknd_share = (wknd/total_abs) if total_abs else 0.0
    if wknd_share > wknd_share_thr:
        p=weights["wknd"]; bank_pts+=p; risk+=p
        bank_rows.append(("Hafta Sonu İşlem Yoğunluğu", p, f"Toplamın %{wknd_share*100:.1f}"))

    # Parçalı ödeme (aynı gün / aynı IBAN 3+ çıkış)
    if b_iban:
        dup = bk[bk["__out"] & bk[b_iban].notna()].groupby([b_iban,"__day"]).agg(cnt=("__amt","count"), sum_amt=("__abs","sum"))
        suspicious = dup[dup["cnt"]>=3]
        if not suspicious.empty:
            p=weights["structuring"]; bank_pts+=p; risk+=p
            bank_rows.append(("Aynı Güne Parçalı Ödeme", p, f"{len(suspicious)} gün/IBAN"))

    # Büyük çıkış
    big_out = bk.loc[bk["__out"], "__abs"].max()
    if pd.notna(big_out) and big_out > max(big_txn_thr, 0.25*abs(total_rev) if total_rev else big_txn_thr):
        p=weights["big_txn"]; bank_pts+=p; risk+=p
        bank_rows.append(("Büyük Tutar Tekil Çıkış", p, f"{big_out:,.0f} TL"))

    # Konsantrasyon (HHI)
    hh=None
    if b_iban:
        s = bk.groupby(b_iban)["__abs"].sum()
        if not s.empty:
            shares=(s/s.sum()).values; hh=float(np.sum(shares**2))
            if hh>0.25:
                p=weights["concentration"]; bank_pts+=p; risk+=p
                bank_rows.append(("Karşı Taraf Yoğunlaşması", p, f"HHI={hh:.2f} (yüksek)"))

bank_df = pd.DataFrame(bank_rows, columns=["Risk Konusu","Skor","Açıklama"]) if bank_rows else pd.DataFrame(columns=["Risk Konusu","Skor","Açıklama"])
st.dataframe(bank_df, height=200)
st.divider()

# ---------------------------
# Mutabakat – Sadece TUTAR'a göre (tarih/VKN yok)
# ---------------------------
st.subheader("🔗 Mutabakat – Sadece Tutar Eşleşmesi (± tolerans)")

if not df_satis.empty:
    inv_date_s = next((c for c in df_satis.columns if "tarih" in c.lower()), None)
    inv_amt_s  = next((c for c in df_satis.columns if "toplam" in c.lower() or "tutar" in c.lower() or "amount" in c.lower()), None)
else:
    inv_date_s = inv_amt_s = None

bank_in = bk[bk["__in"]].copy() if not bk.empty else pd.DataFrame()

def recon_amount_only(df_satis, inv_date, inv_amt, bank_in, recon_tol):
    """
    Sadece tutar ile eşleştirme: tarih ve VKN tamamen yok sayılır.
    Bankadaki girişlerle fatura tutarlarını ±toleransla eşleştirir.
    """
    results = {"matches": [], "unmatched_invoices": [], "bank_without_invoice": []}
    if df_satis.empty or bank_in.empty or inv_amt is None:
        # Bankada fazla giriş varsa yaz
        if not bank_in.empty:
            for _, r in bank_in.iterrows():
                results["bank_without_invoice"].append({
                    "BankaTarih": r.get("__date"), "BankaTutar": r.get("__abs"),
                    "Hesap": r.get("Hesap", ""), "Sebep": "NO_INVOICE"
                })
        return results

    inv = df_satis.copy()
    inv["__amt"]  = inv[inv_amt].map(parse_amount)
    inv["__date"] = pd.to_datetime(inv[inv_date], errors="coerce") if inv_date else pd.NaT

    bi = bank_in.copy()
    bi["__abs"] = bank_in["__abs"]
    used_bank_idx = set()

    # Hız için bankayı tutara göre sıralayalım
    bi_sorted = bi.sort_values("__abs")

    for _, r in inv.dropna(subset=["__amt"]).iterrows():
        amt = abs(r["__amt"])
        # ±tolerans bandında en yakın tutarı bul
        candidates = bi_sorted[(bi_sorted["__abs"] >= amt - recon_tol) & (bi_sorted["__abs"] <= amt + recon_tol)]
        candidates = candidates[~candidates.index.isin(used_bank_idx)]

        if len(candidates)==0:
            results["unmatched_invoices"].append({
                "FaturaTarih": r.get("__date"), "FaturaTutar": amt, "Sebep": "NO_BANK_AMOUNT_MATCH"
            })
            continue

        # En yakın fark
        cand = candidates.assign(diff=(candidates["__abs"]-amt).abs()).sort_values("diff").iloc[0]
        used_bank_idx.add(cand.name)
        results["matches"].append({
            "FaturaTarih": r.get("__date"), "FaturaTutar": amt,
            "BankaTarih": cand.get("__date"), "BankaTutar": cand.get("__abs"),
            "Hesap": cand.get("Hesap","")
        })

    # Bankada kalan eşleşmemiş girişler
    leftover = bi[~bi.index.isin(used_bank_idx)]
    for _, r in leftover.iterrows():
        results["bank_without_invoice"].append({
            "BankaTarih": r.get("__date"), "BankaTutar": r.get("__abs"),
            "Hesap": r.get("Hesap",""), "Sebep": "NO_INVOICE"
        })
    return results

recon_res = recon_amount_only(df_satis, inv_date_s, inv_amt_s, bank_in, recon_tol) if not bank_in.empty else {"matches":[], "unmatched_invoices":[], "bank_without_invoice":[]}

col1, col2 = st.columns(2)
with col1:
    st.markdown("**Faturası olup bankada bulunamayanlar (Sadece Tutar)**")
    df_uninv = pd.DataFrame(recon_res["unmatched_invoices"])
    st.dataframe(df_uninv if not df_uninv.empty else pd.DataFrame({"Bilgi":["Yok"]}), height=240)
with col2:
    st.markdown("**Bankada tahsilat olup faturası olmayanlar (Sadece Tutar)**")
    df_unbank = pd.DataFrame(recon_res["bank_without_invoice"])
    st.dataframe(df_unbank if not df_unbank.empty else pd.DataFrame({"Bilgi":["Yok"]}), height=240)
df_matches = pd.DataFrame(recon_res.get("matches", []))
if not df_matches.empty:
    with st.expander("✅ Eşleşen kayıtlar (Sadece Tutar)"):
        st.dataframe(df_matches, height=260)

st.divider()

# ---------------------------
# ML Anomali
# ---------------------------
st.subheader("🤖 ML Anomali (IsolationForest) – Banka")
ml_pts=0; ml_df=pd.DataFrame(); ml_text=""
if IsolationForest is None:
    st.info("scikit-learn yok. `pip install scikit-learn` ile ekleyebilirsin.")
elif not bk.empty and len(bk) >= 50:
    feat = pd.DataFrame({
        "amt":  bk["__abs"],
        "dir":  bk["__in"].astype(int) - bk["__out"].astype(int),
        "dow":  bk["__dow"].fillna(-1),
        "hour": bk["__hour"].fillna(-1)
    }).fillna(0)
    iso = IsolationForest(n_estimators=200, contamination=0.03, random_state=42)
    iso.fit(feat)
    scores = -iso.decision_function(feat)
    preds = iso.predict(feat)
    bk["IF_score"]=scores; bk["IF_flag"]=(preds==-1)
    outliers=bk[bk["IF_flag"]].copy()
    if len(outliers)>0:
        ml_pts=weights["ml"]; risk+=ml_pts
        ml_text=f"{len(outliers)} işlem anomal."
        show_cols=[c for c in ["Tarih","Açıklama","Tutar","IBAN","Karşı VKN","Kanal","Hesap"] if c in bk.columns]
        ml_df = outliers[show_cols+["IF_score"]].head(50) if show_cols else outliers.head(50)
        st.warning(ml_text); st.dataframe(ml_df, height=240)
    else:
        st.success("ML: belirgin anomali yok.")
else:
    st.info("ML için >=50 satır önerilir veya banka verisi yok.")

st.divider()

# ---------------------------
# Grafikler
# ---------------------------
st.subheader("📊 Grafikler")
colA, colB = st.columns(2)
with colA:
    if not df_satis.empty and inv_date_s and inv_amt_s:
        inv_m = month_period(df_satis[inv_date_s]); inv_m.name="AyP"
        monthly = df_satis.groupby(inv_m)[inv_amt_s].sum().reset_index()
        monthly["Ay"]=monthly["AyP"].astype(str)
        if not monthly.empty:
            st.line_chart(monthly.set_index("Ay")[inv_amt_s], height=240)
    if not bk.empty:
        bmonth = bk.groupby(month_period(bk["__date"])).agg(
            Giris=("__in",  lambda x: bk.loc[x.index, "__abs"].where(x).sum()),
            Cikis=("__out", lambda x: bk.loc[x.index, "__abs"].where(x).sum())
        )
        if not bmonth.empty:
            bmonth.index=bmonth.index.astype(str)
            st.bar_chart(bmonth, height=240)
with colB:
    # Hafta içi/sonu dağılımı — eksik günleri 0'la tamamla
    days = ["Pzt","Sal","Çar","Per","Cum","Cts","Paz"]

    # __dow içinde NaN'leri gruplamaya dahil etme
    w = bk.groupby("__dow", dropna=True)["__abs"].sum()

    # 0..6 tüm günleri garanti et
    w = w.reindex(range(7), fill_value=0)

    # Etiketleri uygula (artık uzunluk 7)
    w.index = days

    st.bar_chart(w, height=240)

    # Top karşı taraflar (opsiyonel kısım aynı kalsın)
    if b_iban:
        topc = bk.groupby(b_iban)["__abs"].sum().sort_values(ascending=False).head(10)
        if not topc.empty:
            st.bar_chart(topc, height=240)


st.divider()

# ---------------------------
# Özet & Rapor
# ---------------------------
summary_df = rule_df.copy()
if not bank_df.empty: summary_df = pd.concat([summary_df, bank_df], ignore_index=True)
total_score = int(min(100, sum(summary_df["Skor"]) if not summary_df.empty else 0))
st.subheader("📝 İzaha Davet Taslakları & Rapor")
st.markdown(f"### Genel Risk Skoru: **{total_score} / 100**")

buf = BytesIO()
with pd.ExcelWriter(buf, engine="xlsxwriter") as writer:
    if not summary_df.empty: summary_df.to_excel(writer, index=False, sheet_name="RiskOzeti")
    if not df_mizan.empty:   df_mizan.to_excel(writer, index=False, sheet_name="Mizan")
    if not df_satis.empty:   df_satis.to_excel(writer, index=False, sheet_name="Satis")
    if not df_alis.empty:    df_alis.to_excel(writer, index=False, sheet_name="Alis")
    if not df_bank.empty:    df_bank.to_excel(writer, index=False, sheet_name="Banka")
    pd.DataFrame(recon_res.get("matches",[])).to_excel(writer, index=False, sheet_name="Eslesen_Tutar")
    pd.DataFrame(recon_res.get("unmatched_invoices",[])).to_excel(writer, index=False, sheet_name="Fatura_Bulunamayan")
    pd.DataFrame(recon_res.get("bank_without_invoice",[])).to_excel(writer, index=False, sheet_name="Banka_Faturasiz")
st.download_button("Excel Raporu (tümü)", data=buf.getvalue(),
                   file_name="RiskAnalizi_Mutabakat.xlsx",
                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# ---------------------------
# 🧠 LLM (Fireworks/OpenAI uyumlu) – Özet & Aksiyon Planı + Soru-Cevap
# ---------------------------
st.divider()
st.subheader("🧠 Açık Kaynak LLM Entegrasyonu (Opsiyonel)")
st.caption("Fireworks / OpenAI uyumlu endpoint ile: (1) Üstteki tespitlerden Özet + Aksiyon Planı, (2) Doğal dilde Soru-Cevap.")

# === Koda gömülü varsayılanlar ===
API_URL_DEFAULT = "https://api.fireworks.ai/inference/v1"
API_KEY_DEFAULT = "fw_3ZYqKHKRXGjAz3u6CwKAcn9U"
MODEL_DEFAULT   = "accounts/fireworks/models/llama-v3p1-8b-instruct"

# === SS yardımcıları ===
def _ss_get(k, default=None): return st.session_state.get(k, default)
def _ss_setdefault(k, v):
    if k not in st.session_state: st.session_state[k] = v

# İlk yükleme: varsayılanlarla doldur
_ss_setdefault("api_url", API_URL_DEFAULT)
_ss_setdefault("api_key", API_KEY_DEFAULT)
_ss_setdefault("model_name", MODEL_DEFAULT)
_ss_setdefault("llm_temp", 0.1)
_ss_setdefault("llm_max_tok", 900)

# Ortak giriş alanları (ikisi de aynı bilgileri kullanacak)
st.text_input("API Base URL", key="api_url")
st.text_input("API Key", type="password", key="api_key")
st.text_input("Model", key="model_name")
st.slider("Temperature", 0.0, 1.0, key="llm_temp")
st.number_input("Max tokens", value=_ss_get("llm_max_tok", 900), step=100, key="llm_max_tok")

# ---------- Güvenli JSON dönüştürücü ----------
import json as _json
from datetime import date, datetime
def _safe_json(o):
    """LLM'e giden JSON için serileştirici: Timestamp/NaN/np türleri vs."""
    try:
        import numpy as _np  # opsiyonel
        if isinstance(o, (_np.generic,)):
            return o.item()
    except Exception:
        pass
    if isinstance(o, (datetime, date, pd.Timestamp)):
        return str(o)
    if pd.isna(o):
        return None
    return str(o)

def _to_records_safe(df: pd.DataFrame):
    if df is None or df.empty: return []
    return _json.loads(_json.dumps(df.to_dict(orient="records"), default=_safe_json, ensure_ascii=False))

# ---------- KPI bağlamı ----------
kpis = {}
try:
    if 'expense_ratio' in locals() and expense_ratio == expense_ratio: kpis["expense_ratio"] = float(expense_ratio)
    if 'cash_share'   in locals():                                     kpis["cash_share"]   = float(cash_share)
    if 'wknd_share'   in locals():                                     kpis["weekend_share"]= float(wknd_share)
    if 'pos_ratio'    in locals() and pos_ratio is not None:           kpis["pos_refund_ratio"] = float(pos_ratio)
    if 'big_out'      in locals() and big_out == big_out:              kpis["max_single_out"]   = float(big_out)
    if 'hh'           in locals() and hh is not None:                  kpis["hh_index"]         = float(hh)
except Exception:
    pass

summary_df_safe = pd.DataFrame(rows, columns=["Risk Konusu","Skor","Açıklama"]) if 'rows' in locals() else pd.DataFrame(columns=["Risk Konusu","Skor","Açıklama"])
if 'bank_df' in globals() and isinstance(bank_df, pd.DataFrame) and not bank_df.empty:
    summary_df_safe = pd.concat([summary_df_safe, bank_df], ignore_index=True)

ml_sample = []
if 'ml_df' in globals() and isinstance(ml_df, pd.DataFrame) and not ml_df.empty:
    keep = [c for c in ml_df.columns if c in ("Tarih","Açıklama","Tutar","IBAN","Karşı VKN","Kanal","Hesap","IF_score")]
    ml_sample = _to_records_safe(ml_df[keep].head(20)) if keep else []

# ---------- Özet & Aksiyon Planı promptu ----------
prompt = {
    "task": "Vergi risk analizi özeti ve aksiyon planı",
    "company_metrics": {
        "revenue": float(total_rev) if 'total_rev' in locals() else None,
        "expense": float(total_exp) if 'total_exp' in locals() else None
    },
    "kpis": kpis,
    "rule_risks": _to_records_safe(summary_df_safe),
    "ml_top_anomalies": ml_sample,
    "instructions": [
        "1) En yüksek 5 riski maddelerle yaz; her biri için Kısa İzah + Olası Etki + Kontrol/Belge öner.",
        "2) Banka–fatura tutar eşleşmeyen kayıtlar ve round-trip gibi kalıplar için öncelik ver.",
        "3) Sonda 7 maddelik aksiyon planı çıkar (öncelik: yüksek→düşük).",
        "4) Kısa ve net yaz; tekrar/noise yok."
    ]
}
st.code(_json.dumps(prompt, ensure_ascii=False, indent=2, default=_safe_json), language="json")

# ---------- Özet/Aksiyon üret ----------
if st.button("Özet/Aksiyon üret", type="primary"):
    if not _ss_get("api_url") or not _ss_get("api_key") or not _ss_get("model_name"):
        st.warning("API URL / Key / Model eksik.")
    else:
        try:
            import requests
            headers = {"Authorization": f"Bearer {st.session_state.api_key}", "Content-Type":"application/json"}
            body = {
                "model": _ss_get("model_name"),
                "messages":[
                    {"role":"system","content":"Kıdemli vergi denetçisi ve mali müşavir gibi davran. Türkçe, kısa ve net yaz."},
                    {"role":"user","content":"Şu verilerle risk değerlendirmesi + aksiyon planı oluştur:\n" +
                        _json.dumps(prompt, ensure_ascii=False, default=_safe_json)}
                ],
                "temperature": float(_ss_get("llm_temp", 0.1)),
                "max_tokens": int(_ss_get("llm_max_tok", 900))
            }
            url = _ss_get("api_url").rstrip("/") + "/chat/completions"
            resp = requests.post(url, headers=headers, json=body, timeout=60)
            if resp.ok:
                out = resp.json()
                txt = out.get("choices",[{}])[0].get("message",{}).get("content","")
                st.success("LLM cevabı:")
                st.write(txt)
            else:
                st.error(f"LLM isteği başarısız: {resp.status_code} - {resp.text[:300]}")
        except Exception as e:
            st.error(f"LLM bağlantı hatası: {e}")

# ---------------------------
# 🗣️ Doğal Dil Soru–Cevap (LLM destekli)
# ---------------------------
st.subheader("🗣️ Soru Sor (LLM destekli)")

# Aylık banka özetini çıkar (LLM ve local için bağlam)
bank_monthly = pd.DataFrame()
if 'bk' in locals() and isinstance(bk, pd.DataFrame) and not bk.empty:
    tmp = bk.copy()
    tmp["__ym"] = tmp["__date"].dt.to_period("M").astype(str)
    bank_monthly = tmp.groupby("__ym").agg(
        Giris=("__in",  lambda x: tmp.loc[x.index, "__abs"].where(x).sum()),
        Cikis=("__out", lambda x: tmp.loc[x.index, "__abs"].where(x).sum()),
        Net=("__amt", "sum"),
        ToplamAbs=("__abs", "sum"),
        IslemSayisi=("__amt", "count")
    ).reset_index().rename(columns={"__ym": "Ay"})

qa_context = {
    "bank_monthly": _to_records_safe(bank_monthly),
    "notes": "Tüm tutarlar TL. 'Giris' ve 'Cikis' mutlak toplam, 'Net' yönlü toplamdır."
}

# TR ay eşleme
MONTH_TR = {"ocak":1,"şubat":2,"subat":2,"mart":3,"nisan":4,"mayıs":5,"mayis":5,"haziran":6,"temmuz":7,"ağustos":8,"agustos":8,"eylül":9,"eylul":9,"ekim":10,"kasım":11,"kasim":11,"aralık":12,"aralik":12}
def _extract_month_tr(q: str):
    ql = q.lower()
    for k, v in MONTH_TR.items():
        if k in ql: return v
    return None

def _fmt_tl(x):
    try: return f"{float(x):,.2f} TL".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception: return str(x)

# Soru girişi
qcol1, qcol2 = st.columns([4, 1])
with qcol1:
    user_q = st.text_input("Sorunu yaz (örn. 'Mart 2025'te banka giriş toplamı nedir?')", value="", key="qa_q")
with qcol2:
    ask_btn = st.button("Yanıtla", type="primary", use_container_width=True, key="qa_go")

# Yerel (LLM'siz) hızlı cevaplayıcı
def local_answer(question: str):
    if 'bk' not in locals() or bk.empty:
        return "Banka verisi yok.", None
    mnum = _extract_month_tr(question)
    if mnum:
        sel = bk[bk["__date"].dt.month == mnum]
        if sel.empty:
            return "İstenen ay için banka işlemi bulunamadı.", None
        giris = sel.loc[sel["__in"], "__abs"].sum()
        cikis = sel.loc[sel["__out"], "__abs"].sum()
        net = sel["__amt"].sum()
        abs_sum = sel["__abs"].sum()
        txt = f"Ay özet:\n- Giriş: {_fmt_tl(giris)}\n- Çıkış: {_fmt_tl(cikis)}\n- Net: {_fmt_tl(net)}\n- Toplam (abs): {_fmt_tl(abs_sum)}"
        return txt, sel[["__date","__amt","__abs"]].head(50)
    if "toplam" in question.lower() and "banka" in question.lower():
        giris = bk.loc[bk["__in"], "__abs"].sum()
        cikis = bk.loc[bk["__out"], "__abs"].sum()
        net   = bk["__amt"].sum()
        abs_sum = bk["__abs"].sum()
        txt = f"Banka geneli özet:\n- Giriş: {_fmt_tl(giris)}\n- Çıkış: {_fmt_tl(cikis)}\n- Net: {_fmt_tl(net)}\n- Toplam (abs): {_fmt_tl(abs_sum)}"
        return txt, bk[["__date","__amt","__abs"]].head(50)
    return None, None

# Çalıştır
if ask_btn and _ss_get("qa_q","").strip():
    local_txt, local_df = local_answer(st.session_state.qa_q)

    # LLM (varsa)
    llm_txt = None
    if _ss_get("api_url") and _ss_get("api_key") and _ss_get("model_name"):
        try:
            import requests
            headers = {"Authorization": f"Bearer {st.session_state.api_key}", "Content-Type":"application/json"}
            body = {
                "model": _ss_get("model_name"),
                "messages":[
                    {"role":"system","content":"Sadece verilen JSON bağlama dayanarak cevap ver. Türkçe yanıtla, TL biçimi kullan. Ay isimleri Türkçe olabilir."},
                    {"role":"user","content":"Soru:\n" + st.session_state.qa_q + "\n\nBağlam (JSON):\n" + _json.dumps(qa_context, ensure_ascii=False, default=_safe_json)}
                ],
                "temperature": 0.1
            }
            url = _ss_get("api_url").rstrip("/") + "/chat/completions"
            resp = requests.post(url, headers=headers, json=body, timeout=60)
            if resp.ok:
                out = resp.json()
                llm_txt = out.get("choices",[{}])[0].get("message",{}).get("content","")
        except Exception as e:
            st.info(f"LLM erişilemedi, yerel yanıt gösteriliyor. Hata: {e}")

    final_txt = llm_txt or local_txt or "Bu soruyu mevcut verilerle cevaplayamadım."
    st.success("Yanıt:")
    st.write(final_txt)
    if local_df is not None and isinstance(local_df, pd.DataFrame) and not local_df.empty:
        with st.expander("İlgili satırlar (ilk 50)"):
            st.dataframe(local_df, height=260)
