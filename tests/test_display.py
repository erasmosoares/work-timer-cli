from work_timer.display import fmt_hms, fmt_hm, fmt_signed_hm


def test_fmt_hms_zero():
    assert fmt_hms(0) == "00:00:00"


def test_fmt_hms_one_hour():
    assert fmt_hms(3600) == "01:00:00"


def test_fmt_hms_mixed():
    assert fmt_hms(3661) == "01:01:01"


def test_fmt_hms_negative_clamps_to_zero():
    assert fmt_hms(-10) == "00:00:00"


def test_fmt_hm_zero():
    assert fmt_hm(0) == "0h 00m"


def test_fmt_hm_one_hour():
    assert fmt_hm(3600) == "1h 00m"


def test_fmt_hm_one_hour_thirty():
    assert fmt_hm(5400) == "1h 30m"


def test_fmt_hm_negative_clamps_to_zero():
    assert fmt_hm(-100) == "0h 00m"


def test_fmt_signed_hm_positive():
    assert fmt_signed_hm(3600) == "+1h 00m"


def test_fmt_signed_hm_negative():
    assert fmt_signed_hm(-3600) == "-1h 00m"


def test_fmt_signed_hm_zero():
    assert fmt_signed_hm(0) == "+0h 00m"
