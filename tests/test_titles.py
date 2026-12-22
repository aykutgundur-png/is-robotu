from robot.titles import on_target, title_has, wanted

CFG = {"keywords": ["İş Analisti", "Business Analyst"], "title_terms": ["sap", "test uzmanı", "process"],
       "exclude_titles": ["stajyer", "stajyeri", "intern", "junior"], "exclude_locations": ["Ankara", "İzmir"]}


def j(title, location="İstanbul, Türkiye"):
    return {"title": title, "location": location}


def test_title_match_ignores_case_order_and_words_between():
    assert title_has("kıdemli iş analisti", "İş Analisti")
    assert title_has("SAP İŞ ANALİSTİ (Finans)", "iş analisti")
    assert title_has("Business Process & Systems Analyst", "business analyst")
    assert not title_has("Sapanca Şube Müdürü", "sap")


def test_wanted_by_title():
    assert wanted(j("Yazılım Test Uzmanı"), CFG) and wanted(j("Process Architect"), CFG)
    assert not wanted(j("Muhasebe Uzmanı"), CFG)
    assert not wanted(j("İş Analisti Stajyeri"), CFG)
    assert wanted(j("International Business Analyst"), CFG)


def test_wanted_by_location():
    assert not wanted(j("İş Analisti", "Ankara"), CFG)
    assert wanted(j("İş Analisti", "Ankara, İstanbul(Asya)"), CFG)
    assert wanted(j("İş Analisti", "Sarıyer"), CFG)


def test_without_title_terms_everything_passes():
    assert wanted(j("Muhasebe Uzmanı"), {"keywords": ["python"]})
    assert not on_target(j("Muhasebe Uzmanı"), {"keywords": ["python"]})
