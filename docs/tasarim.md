# İş Robotu – Tasarım (2026-12-21)

## Amaç
CV'ye uygun ilanları kaçırmadan, her ilana özel ATS uyumlu CV ile hızlıca başvurmak.

## Kapsam
- Günde 4 tarama (09:00, 13:00, 17:00, 21:00 – Windows Görev Zamanlayıcı), her taramada en fazla 25 ilan.
- Kaynaklar: LinkedIn iş ilanları (herkese açık), Kariyer.net, Indeed, LinkedIn "hiring" gönderileri (opsiyonel, varsayılan kapalı – giriş gerektirir, hesap riski kullanıcıda).
- CV'ye uyumluluk puanı (anahtar kelime eşleşmesi); eşik altı ilanlar alınmaz; daha önce görülmüş ilan tekrar eklenmez.
- Panel (`http://localhost:8770`) üç sekme:
  1. Başvuru Bekleyenler – başlık, açıklama, site, kalan süre, CV PDF indir, "Başvurdum".
  2. Başvurulanlar – durum "Başvuruldu".
  3. Başvurulmayanlar – 72 saat içinde başvurulmayanlar otomatik buraya taşınır.
- Telegram bildirimi her tarama sonunda (yeni/süresi dolan/hata veren kaynaklar).

## Yaklaşımlar
- A) Claude API ile CV yeniden yazımı – kaliteli, ücretli.
- **B) Kural tabanlı uyarlama (SEÇİLDİ)** – ücretsiz; CV maddeleri ilan anahtar kelimelerine göre sıralanır, eşleşen beceriler öne alınır, özet ilan başlığına göre ayarlanır. Yeni cümle uydurulmaz.

## Teknik kararlar (benim kararım)
- Python + requests/BeautifulSoup, SQLite (`data/jobs.db`), Flask panel, fpdf2 ile PDF (Türkçe karakter için DejaVu/Arial TTF).
- CV `cv.json` olarak yapılandırılmış tutulur (örnek dosya verilir).
- Ayarlar `config.json` (anahtar kelimeler, konum, Telegram token/chat_id, eşik).
- Kaynak engellenirse tarama çökmez, Telegram'da raporlanır.

## Hedef dışı
- Otomatik başvuru yapılmaz.
