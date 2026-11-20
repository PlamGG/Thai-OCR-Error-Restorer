"""
Unit tests for Risk Proxy Router
"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from risk_router import RiskProxyRouter


def test_clean_text_routes_to_zone1():
    router = RiskProxyRouter()
    clean_text = "บริษัท เจริญโภคภัณฑ์อาหาร จำกัด มหาชน ยอดเงินรวม"
    res = router.compute_risk_score(clean_text)
    assert res.zone == "ZONE_1"
    assert res.action == "BYPASS_CLEAN"
    assert res.risk_score < 0.15


def test_moderate_noise_routes_to_zone2():
    router = RiskProxyRouter()
    # Contains loopless font 'u' instead of 'น' and decomposed sara-e 'เเ'
    corrupted_text = "บริษัท เจริญโภคภัณฑ'อาหาร เเละ จำก้ด ยอดเงิuรวม"
    res = router.compute_risk_score(corrupted_text)
    assert res.zone in ["ZONE_2", "ZONE_3"]
    assert res.action in ["PROCESS_MODEL", "PROCESS_GUARDED"]


def test_extreme_noise_routes_to_zone4():
    router = RiskProxyRouter()
    # High artifact, space, and broken characters
    extreme_text = "บ .ริ..ษ.ั.ท _-~ เ.ล.ะ.เ.ท.ะ ร.า.ย.ก.า.ร เ.ข.ี้.ย.ว"
    res = router.compute_risk_score(extreme_text)
    assert res.zone == "ZONE_4"
    assert res.action == "BYPASS_DEAD"
    assert res.risk_score >= 0.45


def test_ocr_confidence_penalty_impact():
    router = RiskProxyRouter()
    text = "ยอดเงินคงเหลือ"
    high_conf = router.compute_risk_score(text, ocr_confidence=0.99)
    low_conf = router.compute_risk_score(text, ocr_confidence=0.10)
    assert low_conf.risk_score > high_conf.risk_score
