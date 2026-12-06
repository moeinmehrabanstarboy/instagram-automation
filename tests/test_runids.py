from datetime import date

from instagram_automation.runids import daily_run_id


def test_daily_run_id_is_stable_and_uuid_formatted():
    first = daily_run_id(date(2026, 12, 5))
    second = daily_run_id(date(2026, 12, 5))
    other = daily_run_id(date(2026, 12, 6))
    assert first == second
    assert first != other
    assert len(first) == 36
    assert first[14] == "5"
