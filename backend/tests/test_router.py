from app.agent import router


def test_classify_itinerary():
    assert router.classify("帮我规划 10 月去成都 4 天") == router.ITINERARY


def test_classify_weather_and_budget():
    assert router.classify("成都这周末天气怎么样") == router.WEATHER
    assert router.classify("两个人去成都四天大概花多少钱") == router.BUDGET


def test_classify_adjust_needs_draft():
    text = "把 D2 换成自然"
    assert router.classify(text, has_draft=True) == router.ADJUST
    assert router.classify(text, has_draft=False) != router.ADJUST


def test_translate_intent_wins():
    assert router.classify("帮我翻译一下 不要辣 用英文怎么说") == router.TRANSLATE


def test_extract_entities_full():
    entities = router.extract_entities("帮我规划 10 月去成都 4 天，人文为主，两个人，预算 3000 以内")
    assert entities["city"] == "成都"
    assert entities["days"] == 4
    assert entities["people"] == 2
    assert entities["start_date"].endswith("-10-01")
    assert "人文" in entities["themes"]
    assert entities["budget_tier"] == "economy"


def test_extract_entities_pinyin_city():
    assert router.extract_entities("3 days in chengdu")["city"] == "成都"


def test_extract_day_and_theme():
    assert router.extract_day_index("第三天想少走一点") == 3
    assert router.extract_day_index("把 D2 换成自然") == 2
    assert router.extract_change_theme("把 D2 换成自然") == "自然"
    assert router.wants_less_walk("第三天想少走一点")


def test_extract_target_lang():
    assert router.extract_target_lang("这句用日文怎么说") == "ja"
    assert router.extract_target_lang("翻译成英文") == "en"