# İş Robotu

CV'nize uygun iş ilanlarını günde 4 kez (09:00, 13:00, 17:00, 21:00) tarayan, 4 sekmeli yerel bir panelde listeleyen, her ilan için ATS uyumlu PDF CV üreten ve her taramadan sonra Telegram'dan bildirim gönderen yerel robottur. **Otomatik başvuru yapmaz**: başvuruyu siz yaparsınız, panelde "Başvurdum" ile işaretlersiniz.

## Kurulum

Python 3.12 gerekir. PowerShell'de proje klasöründe:

```
powershell -ExecutionPolicy Bypass -File kurulum.ps1
```

Betik şunları yapar: paketleri kurar, `config.json` ve `cv.json` yoksa örneklerden oluşturur, Görev Zamanlayıcı'ya `IsRobotu-Tarama` (günde 4 kez) ve `IsRobotu-Panel` (oturum açılışında) görevlerini kaydeder ve paneli hemen başlatır. Yönetici yetkisi gerekmez.

Kaldırmak için: `powershell -ExecutionPolicy Bypass -File kaldir.ps1` (görevler silinir, verileriniz kalır).

## cv.json

Kendi bilgilerinizle doldurun (örnek: `cv.ornek.json`). Alanlar:

- `name`, `title`, `email`, `phone`, `location`: kimlik ve iletişim bilgileri.
- `summary`: kısa özet.
- `skills`: beceri listesi (eşleştirme bu alana dayanır).
- `experience`: `title`, `company`, `start`, `end`, `bullets` (madde listesi) içeren iş deneyimleri.
- `education`: `school`, `degree`, `year`.
- `languages`: bilinen diller.

`cv.json` kişisel veri içerir; `.gitignore` ile git dışında tutulur.

## config.json

- `keywords`: aranacak sorgular; her biri her kaynakta ayrı aranır. Önemlileri başa yazın.
- `title_terms`: başlığında `keywords` ya da bu ifadelerden biri geçmeyen ilanlar elenir; geçenler düşük puan alsa da listelenir. Boşsa başlık süzgeci kapalıdır.
- `exclude_titles`: başlığında bu kelimeler birebir geçen ilanlar elenir (örn. `stajyer`, `stajyeri`, `junior`).
- `exclude_locations`: bu şehirlerdeki ilanlar elenir (İstanbul da yazıyorsa ya da uzaktansa elenmez).
- `location`: arama konumu. Konum için LinkedIn'in tanıdığı biçimi kullanın, örn. 'Istanbul, Türkiye' veya 'Türkiye'.
- `min_score`: bu puanın altındaki ilanlar listelenmez (örnek yapılandırmada 10; açıklaması olmayan ilanlar yalnızca başlıktan puanlandığı için düşük çıkar).
- `max_per_run`: tarama başına en fazla yeni ilan (25).
- `sources`: `linkedin`, `kariyernet`, `indeed`, `linkedin_posts` için açma/kapama.
- `hours_to_expire`: bekleme süresi (72 saat).
- `linkedin_cookie`: isteğe bağlı.
- `telegram`: `token` ve `chat_id`.
- `panel_url`: Telegram mesajındaki panel bağlantısı.

## Telegram kurulumu

1. Telegram'da **@BotFather**'ı açın, `/newbot` yazın, adımları izleyin ve verilen **token**'ı kopyalayın.
2. Oluşturduğunuz bota Telegram'dan herhangi bir mesaj gönderin.
3. Tarayıcıda `https://api.telegram.org/bot<TOKEN>/getUpdates` adresini açın (`<TOKEN>` yerine kendi token'ınız).
4. Yanıttaki `chat` içindeki `id` değeri sizin `chat_id`'nizdir.
5. `config.json` içinde `telegram.token` ve `telegram.chat_id` alanlarına yazın.

Token boşsa tarama yine çalışır, sadece uyarı loglanır.

## Panel

Adres: http://localhost:8770 (yalnızca bu bilgisayardan erişilir).

- **Başvuru Bekleyenler**: yeni ilanlar. Her ilan için başlık, açıklama, kaynak site ve **CV İndir** düğmesi (ilana göre uyarlanmış ATS uyumlu PDF) bulunur.
- **Başvurulanlar**: **Başvurdum** düğmesine bastığınız ilanlar buraya geçer ve "başvuruldu" durumunda tutulur.
- **Başvurmadıklarım**: bekleyen ilanda "Başvurmayacağım" butonuna bastığınız ilanlar; bekleyenlerden kalkar ve 72 saat kuralından etkilenmez.
- **Başvurulmayanlar**: **72 saat kuralı**: bekleyen ilana 72 saat içinde başvurmazsanız otomatik olarak bu sekmeye taşınır ve bekleyenlerden kalkar.

Daha önce görülen ilan (hangi durumda olursa olsun) tekrar eklenmez.

## Bilinen sınırlar

- **Indeed** otomatik isteklere Cloudflare ile izin vermiyor, **Kariyer.net** de zaman zaman captcha ile engelliyor; bu durumda kaynak Telegram raporunda "erişim engellendi" olarak görünür. Diğer kaynaklar çalışmaya devam eder.
- **LinkedIn "hiring" gönderileri** ayrı çalışır: Claude uygulamasındaki "İş Robotu – LinkedIn gönderi taraması" zamanlanmış görevi her gün 09:15, 13:15, 17:15 ve 21:15'te Chrome'unuzda (Claude in Chrome) `config.json` içindeki `post_queries` aramalarını açar, `robot/sources/linkedin_posts.js` ile gönderileri okur (sadece okur) ve `gonderi_ekle.py` ile panele ekler. Yalnızca işe alım gönderileri alınır: iş arayanların paylaşımları, 7 günden eski gönderiler, aynı ilanın tekrar paylaşımları ve panelde iş ilanı olarak zaten bulunanlar elenir; Telegram'a ayrı özet gelir. O saatlerde Claude uygulaması ve Chrome açık, LinkedIn oturumu açık olmalıdır. Gönderinin kendi bağlantısı sayfada bulunmadığından "İlana Git" paylaşan kişinin profilini açar.
- LinkedIn zaman zaman istekleri sınırlar (HTTP 429). Robot bekleyip yeniden dener, olmazsa sonraki sorguya geçer; eksik kalan sorgular Telegram raporunda yazar.
- Taramalar için bilgisayarın açık olması gerekir. Kapalıysa görev, bilgisayar açılınca bir kez telafi edilir (`StartWhenAvailable`).
- Zamanlanmış görevler yalnızca Windows'ta oturum açıkken çalışır; kaçırılan taramalar bir sonraki oturum açılışında telafi edilir (`StartWhenAvailable`).
- LinkedIn'de her sorgu iki kez aranır: son 24 saatin en yenileri ve son 7 günün en alakalıları. Daha önce görülen ve başlığı uymayan ilanların ayrıntısı çekilmez.

## Elle deneme

```
python tara.py
```
