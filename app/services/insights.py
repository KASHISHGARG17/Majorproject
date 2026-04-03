import datetime as dt
from typing import Iterable

from ..models import MoodEntry


def _avg(values: list[int]) -> float | None:
    if not values:
        return None
    return sum(values) / len(values)


def compute_insights(entries: Iterable[MoodEntry], *, now: dt.date | None = None) -> dict:
    now = now or dt.date.today()

    entries_by_date: dict[dt.date, MoodEntry] = {}
    for e in entries:
        entries_by_date[e.checkin_date] = e

    # Last 7 days (including today): now-6 ... now
    last_7_start = now - dt.timedelta(days=6)
    last_7_end = now + dt.timedelta(days=1)  # exclusive
    last_7 = [
        e for d, e in entries_by_date.items() if last_7_start <= d < last_7_end
    ]

    # Previous 7 days: now-13 ... now-6
    prev_7_start = now - dt.timedelta(days=13)
    prev_7_end = now - dt.timedelta(days=6)  # exclusive
    prev_7 = [
        e for d, e in entries_by_date.items() if prev_7_start <= d < prev_7_end
    ]

    avg_mood_last_7 = _avg([e.mood for e in last_7])
    avg_anxiety_last_7 = _avg([e.anxiety for e in last_7])
    avg_energy_last_7 = _avg([e.energy for e in last_7])

    avg_mood_prev_7 = _avg([e.mood for e in prev_7])

    trend: str | None = None
    if avg_mood_last_7 is not None and avg_mood_prev_7 is not None:
        delta = avg_mood_last_7 - avg_mood_prev_7
        if abs(delta) < 0.2:
            trend = "stable"
        elif delta > 0:
            trend = "improving"
        else:
            trend = "worsening"

    recent_entries = sorted(last_7, key=lambda x: x.checkin_date)[-5:]

    return {
        "avg_mood_last_7_days": avg_mood_last_7,
        "avg_anxiety_last_7_days": avg_anxiety_last_7,
        "avg_energy_last_7_days": avg_energy_last_7,
        "trend": trend,
        "recent_mood_entries": recent_entries,
    }

