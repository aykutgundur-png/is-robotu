from datetime import datetime, timezone

from robot.posts import import_posts, post_to_job, similar
from robot.store import Store, normalize_url

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
CV = {"name": "Test", "skills": ["İş Analizi", "SQL", "UAT", "ERP"]}
CFG = {"keywords": ["İş Analisti"], "min_score": 10, "hours_to_expire": 72}

VEN = ("🚀 Kıdemli İş Analisti ve Test Uzmanı Arıyoruz! Ankara’da büyük ölçekli yazılım "
       "projelerinde görev alacak Kıdemli İş Analisti arayışımız bulunmaktadır. SQL bilgisi, "
       "UAT ve iş analizi deneyimi aranıyor.")


def post(text, name="Deniz Yılmaz", profile="https://www.linkedin.com/in/deniz-yilmaz/",
         days=2, emails=("deniz@ornek.com",)):
    return {"name": name, "profile": profile, "days": days, "emails": list(emails), "text": text}


def test_post_to_job_fields():
    job = post_to_job(post("IT Recruitment Web sitemi ziyaret et " + VEN))
    assert job["source"] == "linkedin_posts"
    assert job["title"].startswith("Kıdemli İş Analisti ve Test Uzmanı")
    assert len(job["title"]) <= 90
    assert job["company"] == "Deniz Yılmaz"
    assert "deniz@ornek.com" in job["description"]
    assert job["url"].startswith("https://www.linkedin.com/in/deniz-yilmaz?postKey=") or \
        job["url"].startswith("https://www.linkedin.com/in/deniz-yilmaz/?postKey=")


def test_post_key_survives_url_normalization():
    a = post_to_job(post(VEN))
    b = post_to_job(post(VEN + " Başvuru için DM."))
    assert normalize_url(a["url"]) != normalize_url(b["url"])


def test_reposts_by_other_recruiters_are_similar():
    a = "IT Recruitment Web sitemi ziyaret et " + VEN
    b = "Senior Talent Acquisition | Tech Recruitment Merhaba, " + VEN
    assert similar(a, b)
    assert not similar(VEN, "Satış temsilcisi arıyoruz, saha satış deneyimi ve ehliyet şart.")


def test_import_adds_scored_posts_once_and_skips_reposts(tmp_path):
    store = Store(tmp_path / "jobs.db")
    posts = [post("IT Recruitment " + VEN),
             post("Tech Recruitment Merhaba, " + VEN, name="Ece", profile="https://www.linkedin.com/in/ece/"),
             post("Aşçı arıyoruz, mutfak deneyimi şart.", name="Lokanta",
                  profile="https://www.linkedin.com/company/lokanta/")]
    s = import_posts(posts, CFG, CV, store, NOW)
    assert s["new"] == 1          # repost birlesti, alakasiz (puan 0) elendi
    assert s["top"][0]["source"] == "linkedin_posts"
    again = import_posts(posts, CFG, CV, store, NOW)
    assert again["new"] == 0      # ikinci calismada ayni gonderi tekrar eklenmez


def test_import_skips_old_posts(tmp_path):
    store = Store(tmp_path / "jobs.db")
    s = import_posts([post(VEN, days=9)], CFG, CV, store, NOW)
    assert s["new"] == 0


def test_title_prefers_hiring_sentence_over_recruiter_headline():
    text = ("Bilgi Teknolojileri İşe Alım Uzmanı şirketindeORNEKSOFT | İşe Alma, Raporlama "
            "🚀 Kıdemli İş Analisti ve Test Uzmanı Arıyoruz! Ankara’da projeler.")
    assert post_to_job(post(text))["title"].startswith("Kıdemli İş Analisti ve Test Uzmanı Arıyoruz")
    text2 = "Human Resources | Talent Acquisition | Recruitment Krediler Kıdemli İş Analisti Arıyoruz! İstanbul"
    assert post_to_job(post(text2))["title"] == "Krediler Kıdemli İş Analisti Arıyoruz"


def test_same_title_from_different_recruiters_is_duplicate(tmp_path):
    store = Store(tmp_path / "jobs.db")
    a = post("HR | 🚀 Kıdemli İş Analisti ve Test Uzmanı Arıyoruz! Ankara’da yazılım projeleri, SQL, UAT, iş analizi.")
    b = post("Tech Recruitment 🚀 Kıdemli İş Analisti ve Test Uzmanı Arıyoruz! Mezuniyet sonrası 3 yıl, ofisten çalışma, "
             "iş analizi ve yazılım test süreçlerinde deneyimli adaylar.", name="Selin",
             profile="https://www.linkedin.com/in/selin/")
    assert import_posts([a, b], CFG, CV, store, NOW)["new"] == 1


def test_repost_of_declined_post_is_not_added_again(tmp_path):
    store = Store(tmp_path / "jobs.db")
    import_posts([post(VEN)], CFG, CV, store, NOW)
    store.mark_declined(store.list("bekliyor")[0]["id"])
    again = post("Merhaba, " + VEN, name="Ece", profile="https://www.linkedin.com/in/ece/")
    assert import_posts([again], CFG, CV, store, NOW)["new"] == 0


def test_company_page_header_gives_age_and_is_stripped(tmp_path):
    head = "Faaliyet akışı gönderisi ÖRNEK A.Ş. · ÖRNEK A.Ş. adlı sayfayı takip edin Takip Et {} "
    store = Store(tmp_path / "jobs.db")
    assert import_posts([post(head.format("3 hafta") + VEN, days=-1)], CFG, CV, store, NOW)["new"] == 0
    assert import_posts([post(head.format("2 gün") + VEN, days=-1)], CFG, CV, store, NOW)["new"] == 1
    assert store.list("bekliyor")[0]["title"].startswith("Kıdemli İş Analisti")


def test_excluded_title_is_skipped(tmp_path):
    store = Store(tmp_path / "jobs.db")
    cfg = {**CFG, "exclude_titles": ["stajyeri"]}
    assert import_posts([post("İş Analisti Stajyeri arıyoruz! SQL, UAT")], cfg, CV, store, NOW)["new"] == 0
