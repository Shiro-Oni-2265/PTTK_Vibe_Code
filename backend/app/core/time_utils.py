from datetime import date, datetime, time, timezone, timedelta
from typing import Annotated
from pydantic import AfterValidator


VN_TZ = timezone(timedelta(hours=7))


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _require_utc(dt: datetime) -> datetime:
    res = ensure_utc(dt)
    assert res is not None
    return res


UtcDateTime = Annotated[datetime, AfterValidator(_require_utc)]
UtcDateTimeOpt = Annotated[datetime | None, AfterValidator(ensure_utc)]


def parse_vn_date_bounds(
    date_from: str | datetime | None,
    date_to: str | datetime | None,
) -> tuple[datetime | None, datetime | None]:
    """Convert date/datetime filter bounds into half-open UTC [start_utc, end_exclusive_utc) in Asia/Ho_Chi_Minh."""
    start_utc: datetime | None = None
    end_excl_utc: datetime | None = None

    if isinstance(date_from, datetime):
        if (
            date_from.tzinfo is None
            and date_from.hour == 0
            and date_from.minute == 0
            and date_from.second == 0
            and date_from.microsecond == 0
        ):
            start_utc = datetime.combine(date_from.date(), time.min, tzinfo=VN_TZ).astimezone(timezone.utc)
        else:
            start_utc = ensure_utc(date_from)
    elif isinstance(date_from, str) and date_from.strip():
        raw = date_from.strip()
        if len(raw) == 10:
            d = date.fromisoformat(raw)
            start_utc = datetime.combine(d, time.min, tzinfo=VN_TZ).astimezone(timezone.utc)
        else:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is None and raw.endswith("T00:00:00"):
                start_utc = dt.replace(tzinfo=VN_TZ).astimezone(timezone.utc)
            else:
                start_utc = ensure_utc(dt)

    if isinstance(date_to, datetime):
        if (
            date_to.tzinfo is None
            and (
                (date_to.hour == 23 and date_to.minute == 59 and date_to.second == 59)
                or (date_to.hour == 0 and date_to.minute == 0 and date_to.second == 0)
            )
        ):
            next_d = date_to.date() + timedelta(days=1)
            end_excl_utc = datetime.combine(next_d, time.min, tzinfo=VN_TZ).astimezone(timezone.utc)
        else:
            end_excl_utc = ensure_utc(date_to)
    elif isinstance(date_to, str) and date_to.strip():
        raw = date_to.strip()
        if len(raw) == 10:
            next_d = date.fromisoformat(raw) + timedelta(days=1)
            end_excl_utc = datetime.combine(next_d, time.min, tzinfo=VN_TZ).astimezone(timezone.utc)
        else:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is None and raw.endswith("T23:59:59"):
                next_d = dt.date() + timedelta(days=1)
                end_excl_utc = datetime.combine(next_d, time.min, tzinfo=VN_TZ).astimezone(timezone.utc)
            else:
                end_excl_utc = ensure_utc(dt)

    return start_utc, end_excl_utc
