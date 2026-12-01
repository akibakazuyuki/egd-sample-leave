from datetime import date

import pytest

from leave.service import LeaveError, LeaveService
from leave.store import Employee, Store


def svc(balance=5):
    s = Store()
    s.add(Employee("E", "t", balance))
    return LeaveService(s, today=date(2026, 12, 1)), s


def test_weekend_only_rejected():
    v, _ = svc()
    with pytest.raises(LeaveError, match="休日だけ"):
        v.apply("E", date(2026, 12, 5), date(2026, 12, 6))


def test_end_before_start_rejected():
    v, _ = svc()
    with pytest.raises(LeaveError, match="終了日"):
        v.apply("E", date(2026, 12, 9), date(2026, 12, 8))


def test_half_day_in_range_rejected():
    v, _ = svc()
    with pytest.raises(LeaveError, match="半日は1日だけ"):
        v.apply("E", date(2026, 12, 7), date(2026, 12, 8), amount=0.5)


def test_outside_holiday_data_rejected():
    v, _ = svc()
    with pytest.raises(LeaveError, match="祝日情報がない"):
        v.apply("E", date(2028, 1, 5))


def test_today_is_allowed():
    v, s = svc()
    v.apply("E", date(2026, 12, 1))
    assert s.get("E").balance == 4


def test_today_is_reevaluated_each_call():
    days = iter([date(2026, 12, 1), date(2026, 12, 3)])
    s = Store()
    s.add(Employee("E", "t", 5))
    v = LeaveService(s, today=lambda: next(days))
    v.apply("E", date(2026, 12, 2))                 # 12/1時点では未来
    with pytest.raises(LeaveError, match="過去"):
        v.apply("E", date(2026, 12, 2))             # 12/3時点では過去


def test_pm_then_am_same_day():
    v, s = svc()
    v.apply("E", date(2026, 12, 2), amount=0.5, half="pm")
    v.apply("E", date(2026, 12, 2), amount=0.5, half="am")
    assert s.get("E").balance == 4
    assert v.applied_slots("E") == {date(2026, 12, 2): {"am", "pm"}}


def test_full_day_blocks_both_halves():
    v, _ = svc()
    v.apply("E", date(2026, 12, 2))
    for half in ("am", "pm"):
        with pytest.raises(LeaveError, match="重なって"):
            v.apply("E", date(2026, 12, 2), amount=0.5, half=half)


def test_period_overlapping_a_half_day_rejected():
    v, s = svc()
    v.apply("E", date(2026, 12, 8), amount=0.5, half="pm")
    with pytest.raises(LeaveError, match="重なって"):
        v.apply("E", date(2026, 12, 7), date(2026, 12, 9))
    assert s.get("E").balance == 4.5


def test_unknown_half_rejected():
    v, _ = svc()
    with pytest.raises(LeaveError, match="午前か午後"):
        v.apply("E", date(2026, 12, 2), amount=0.5, half="evening")


def test_half_ignored_for_full_day():
    v, s = svc()
    v.apply("E", date(2026, 12, 2), half="am")
    assert v.applied_slots("E") == {date(2026, 12, 2): {"am", "pm"}}
