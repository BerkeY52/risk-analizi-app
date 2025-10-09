# Gelişmiş Risk Analizi ve Anomali Tespiti (Streamlit)

Mizan + Satış/Alış Faturaları + Çoklu Banka ekstreleri üzerinden **risk skoru**, **mutabakat** ve **LLM destekli** analiz üreten bir Streamlit uygulaması.  
İç denetim/uyum ekipleri için hızlı “kurgan öncesi” inceleme yapmayı hedefler.

## ✨ Özellikler

- **Mizan/Fatura Kuralları:** Gider/Ciro, Aykırı Brüt Kâr, Negatif Stok, KDV dengesi (190/191 vs 391) vb.
- **Banka Analizi:** Nakit yoğunluğu, aynı gün giriş-çıkış (round-trip), POS iade oranı, hafta sonu yoğunluğu, büyük tekil çıkış, karşı taraf yoğunlaşması (HHI).
- **Mutabakat (Tutar Temelli):** **Sadece tutar** eşleşmesine göre (± tolerans) fatura–banka eşleşmeleri.
- **ML Anomali:** IsolationForest ile banka hareketlerinde aykırı kayıt tespiti.
- **LLM Entegrasyonu:** Fireworks/OpenAI uyumlu endpoint ile özet/aksiyon planı ve doğal dil Soru–Cevap.
- **Raporlama:** Tüm çıktıların tek Excel’de derlenmesi.

> ⚠️ Bu araç iç denetim/uyum amaçlıdır. Üretilen sonuçlar **nihai karar** yerine **yol gösterici** kabul edilmelidir.

---

## 📦 Kurulum

### 1) Depoyu Klonla veya İndir
```bash
git clone https://github.com/<kullanici-adin>/risk-analiz-app.git
cd risk-analiz-app
