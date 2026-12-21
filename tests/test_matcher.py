from robot.matcher import score, tokenize

CV = {
    "name": "Ali Veli", "title": "Yazılım Geliştirici", "email": "", "phone": "",
    "location": "İstanbul", "summary": "", "skills": ["Python", "SQL", "Flask"],
    "experience": [], "education": [], "languages": ["Türkçe"],
}
KEYWORDS = ["python", "yazılım", "developer"]


def job(title, description):
    return {"title": title, "description": description}


def test_tokenize_turkish_case():
    assert "ışık" in tokenize("IŞIK")
    assert "istanbul" in tokenize("İSTANBUL")
    assert "istanbul" in tokenize("İstanbul'da, çalışacak!")


def test_tokenize_drops_short_and_stopwords():
    tokens = tokenize("a ve the Python")
    assert tokens == {"python"}


def test_relevant_job_scores_higher():
    good = job("Python Developer", "SQL ve Flask bilen yazılım geliştirici aranıyor")
    bad = job("Muhasebe Uzmanı", "Fatura ve defter işlemleri")
    assert score(good, CV, KEYWORDS) > score(bad, CV, KEYWORDS)
    assert score(bad, CV, KEYWORDS) == 0


def test_score_range():
    full = job("Python SQL Flask yazılım developer", "python sql flask yazılım developer")
    s = score(full, CV, KEYWORDS)
    assert 0 <= s <= 100
    assert s > 90


def test_title_match_weighs_more():
    in_title = job("Python", "genel açıklama")
    in_desc = job("Genel", "python")
    assert score(in_title, CV, KEYWORDS) > score(in_desc, CV, KEYWORDS)


def test_turkish_capital_i_matches():
    j = job("YAZILIM UZMANI", "PYTHON bilgisi")
    k = job("yazılım uzmanı", "python bilgisi")
    assert score(j, CV, KEYWORDS) == score(k, CV, KEYWORDS) > 0


def test_empty_terms():
    assert score(job("x", "y"), {"skills": []}, []) == 0.0


def test_long_skill_list_does_not_crush_score():
    # 60 beceri olan bir CV'de, basligi tam uyan ilan esigi (10) gecmeli
    cv = {"skills": ["İş Analizi"] + [f"beceri{i}" for i in range(59)]}
    job = {"title": "Kıdemli İş Analizi Uzmanı", "description": ""}
    assert score(job, cv, []) >= 10
    unrelated = {"title": "Aşçı", "description": "Mutfakta yemek hazırlama"}
    assert score(unrelated, cv, []) == 0
