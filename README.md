# Risk Analizi · Financial reconciliation

[English](#english) · [Türkçe](#türkçe) · [Tests](tests/test_reconciliation.py) · [MIT](LICENSE)

## English

Which sales invoices have a possible bank match, and which receipts need a second look? This Streamlit app compares Turkish accounting exports, flags unusual transactions and exports the results to Excel. The interface is in Turkish.

### Try the built-in example

Use Python 3.11 or 3.12 in a virtual environment. Run these commands from a terminal.

```sh
git clone https://github.com/BerkeY52/risk-analizi-app.git
cd risk-analizi-app
python -m venv .venv
```

Activate with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS and Linux.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

Enter `demo` under **Parola**, select **Giriş** and leave the upload fields empty. No API key is needed for reconciliation. At the default tolerance of ₺200, compare the results under **Mutabakat** with the following example.

| Excel sheet | Expected rows | What to review |
| --- | ---: | --- |
| `Eslesen_Tutar` | 1 | A ₺12,000 invoice and a ₺12,000 receipt |
| `Fatura_Bulunamayan` | 5 | Sales invoices without a matching receipt |
| `Banka_Faturasiz` | 4 | Incoming payments left over after matching |

The ₺15,000 bank entry is an **outflow**, so it cannot settle the ₺15,000 sales invoice. The matcher processes invoices in order and picks the closest unused incoming amount within tolerance. It ignores dates and tax IDs. Duplicate amounts can therefore produce ambiguous matches. Check the original documents before acting.

### Data and privacy

Use synthetic data for the demo. The built-in demo password remains available even if you set `APP_PASS`. Keep the app on localhost. Optional AI features can send financial data to a configured external provider. Leave them disabled when working with confidential records.

### Development

Run `python -m unittest discover -s tests -v` from the repository root. The tests exercise the matching functions independently of the Streamlit interface. For bug reports, include a minimal synthetic example, the tolerance and the expected result. Never attach client records.

## Türkçe

Mizanı, satış ve alış faturalarını ve birden fazla banka ekstresini aynı ekranda inceleyebilirsiniz. Uygulama hesap hareketlerindeki olağan dışı kayıtları işaretler ve sonuçları Excel’e aktarır.

**İlk deneme** için [kurulum adımlarını](#try-the-built-in-example) tamamlayın. Parola alanına `demo` yazıp **Giriş** düğmesine basın. Dosya yüklemezseniz örnek veriler açılır. 200 TL toleransla 6 satış faturasından biri eşleşir. 5 fatura ve 4 banka girişi incelemeye kalır.

| Veri | Önerilen sütunlar | Kullanım |
| --- | --- | --- |
| Mizan | `HESAP KODU`, `BORC`, `ALACAK` | Gelir, gider ve KDV kontrolleri |
| Satış ve alış faturaları | `Fatura Tarihi`, `Toplam` | Satış ve alış tutarlarının analizi |
| Banka ekstresi | `Tarih`, `Tutar`, `Açıklama` | Giriş ve çıkışların ayrılması, anomali incelemesi |

İlk denemede XLSX kullanın. **Mutabakat** bölümünde her satış faturası için tolerans içindeki en yakın kullanılmamış banka girişi seçilir. Tarih ve vergi kimlik numarası dikkate alınmadığından eşleşmeleri belge üzerinden doğrulayın. **Excel Raporu (tümü)** ile sonuçları indirin.

**Gizlilik** — Demo parolası açık kalır. Uygulamayı yalnızca yerel bilgisayarınızda çalıştırın. Yapay zekâ özellikleri verileri harici bir hizmete iletebilir. Örneklerde ve hata bildirimlerinde yalnızca kurgu veriler kullanın.
