# İş Robotu Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Günde 4 kez ilan tarayan, CV'ye uyanları 3 sekmeli panelde gösteren, ilana özel ATS PDF CV üreten ve Telegram'a bildiren yerel robot.

**Architecture:** `robot/` paketi: kaynak tarayıcılar → eşleştirici → SQLite depo → durum (72 saat) → Telegram. Flask panel aynı depoyu okur/yazar ve PDF'i istek anında üretir. `tara.py` tek tarama, Windows Görev Zamanlayıcı 4 kez çağırır.

**Tech Stack:** Python 3.12, requests, beautifulsoup4, flask, fpdf2, pytest.

**Spec:** `docs/tasarim.md`

## Global Constraints
- Taramada en fazla 25 yeni ilan (`config.max_per_run = 25`).
- Bekleme süresi 72 saat; dolunca durum `basvurulmadi`.
- Durumlar: `bekliyor`, `basvuruldu`, `basvurulmadi`.
- Daha önce kaydedilmiş (herhangi bir durumdaki) ilan tekrar eklenmez; benzersiz anahtar = normalize URL.
- PDF Türkçe karakterleri (ğüşıöçİ) bozmadan basmalı.
- Kaynak hatası taramayı durdurmaz; Telegram raporunda listelenir.
- Otomatik başvuru yok.

## Review Focus
- Türkçe karakterli CV/ilan metni → PDF hatasız üretilir (Task 3 testi).
- Aynı ilan iki kaynaktan/iki taramada gelir → bir kez kaydedilir (Task 2 testi).
- Telegram token boş → tarama başarılı biter, sadece uyarı loglanır (Task 5 testi).
- Kaynak HTTP 403/timeout → diğer kaynaklar devam eder (Task 4 testi).
- 72 saat sınırında tam olarak 72s geçmiş ilan → `basvurulmadi` (Task 2 testi).

---

### Task 1: Eşleştirici (`robot/matcher.py`)
- Produces: `tokenize(text:str)->set[str]`, `score(job:dict, cv:dict, keywords:list[str])->float` (0–100; CV becerileri + config anahtar kelimelerinin ilan başlık/açıklamasında geçme oranı, başlık eşleşmesi ağırlıklı).
- [ ] Test: Python/SQL'li ilan, Python CV için skor > alakasız ilan skoru; Türkçe büyük/küçük harf (`İ`/`ı`) normalize.
- [ ] Uygula, testi geçir.

### Task 2: Depo + durum (`robot/store.py`)
- Produces: `Store(path)`, `.add(job)->bool`, `.list(status)->list[dict]`, `.mark_applied(id)`, `.expire(now)->int`, `.seen(url)->bool`.
- [ ] Test: tekrar ekleme False döner; `expire` 72s+ olanı taşır, 71s olanı taşımaz; `mark_applied` sonrası bekleyende yok.
- [ ] Uygula, geçir.

### Task 3: ATS CV PDF (`robot/cvpdf.py`)
- Produces: `tailor(cv, job)->dict` (beceriler ve deneyim maddeleri ilan token'larıyla eşleşmeye göre sıralı, özet başına ilan başlığı), `render_pdf(tailored)->bytes` (tek sütun, standart başlıklar, tablo/görsel yok).
- [ ] Test: eşleşen beceri ilk sırada; Türkçe metinle PDF `%PDF` ile başlar.
- [ ] Uygula, geçir.

### Task 4: Kaynaklar (`robot/sources/*.py`)
- Her biri `fetch(query, location, limit)->list[dict]` (title, company, description, url, source).
- linkedin (guest jobs API), kariyernet, indeed, linkedin_posts (config ile kapalı; yalnızca kullanıcı çerezi verilirse).
- [ ] Test: HTML örnek dosyalarından ayrıştırma; `run_sources` bir kaynak hata verince diğerlerini döndürür ve hatayı raporlar.

### Task 5: Tarama + Telegram (`tara.py`, `robot/telegram.py`)
- `run_scan(config)->dict` (yeni, süresi dolan, hatalar); `notify(config, text)->bool`.
- [ ] Test: token boşsa `notify` False, istisna yok.

### Task 6: Panel (`panel.py`, `templates/index.html`)
- `/` 3 sekme; `/api/apply/<id>` POST; `/cv/<id>.pdf`. Fütüristik dalga tasarımı.
- [ ] Test: Flask test client ile apply sonrası sekme değişimi; PDF 200.

### Task 7: Zamanlama + kurulum
- `kurulum.ps1`: pip install, Görev Zamanlayıcı 09/13/17/21; panel otomatik başlatma. README.
