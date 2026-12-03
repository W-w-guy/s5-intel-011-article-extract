# -*- coding: utf-8 -*-
"""夹具与期望的一致性：期望正文由 spec 直出（gen_fixtures.py），不调用被测提取器。"""
import json, os, sys
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from intel_extract.extractor import extract_article

IDX = json.load(open(os.path.join(ROOT, "fixtures_index.json"), encoding="utf-8"))


def load_html(fid):
    return open(os.path.join(ROOT, "fixtures_html", fid + ".html"), encoding="utf-8").read()


def load_exp(fid):
    return json.load(open(os.path.join(ROOT, "fixtures_expected", fid + ".json"), encoding="utf-8"))


@pytest.mark.parametrize("item", IDX["normal"], ids=[i["id"] for i in IDX["normal"]])
def test_body_text_exact(item):
    art = extract_article(load_html(item["id"]), {})
    exp = load_exp(item["id"])
    assert art.body_text == exp["body_text"]
    assert art.extraction_failed is False


@pytest.mark.parametrize("item", IDX["normal"], ids=[i["id"] for i in IDX["normal"]])
def test_fields(item):
    art = extract_article(load_html(item["id"]), {})
    exp = load_exp(item["id"])
    assert art.title == exp["title"]
    assert art.publisher_raw == exp["publisher_raw"]
    assert art.published_raw == exp["published_raw"]
    assert art.attachments == exp["attachments"]
