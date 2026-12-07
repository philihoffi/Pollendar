import logging
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import discord

logger = logging.getLogger(__name__)

TZ = ZoneInfo('Europe/Berlin')

ALLOWED_USER_IDS: set[int] = set()


def set_allowed_users(user_ids: set[int]):
    global ALLOWED_USER_IDS
    ALLOWED_USER_IDS = user_ids


def is_allowed(interaction: discord.Interaction) -> bool:
    if not ALLOWED_USER_IDS:
        return True
    return interaction.user.id in ALLOWED_USER_IDS


def parse_date(date_str: str) -> date:
    try:
        return datetime.strptime(date_str, '%d.%m.%Y').date()
    except ValueError:
        raise ValueError(
            f"Ungültiges Datum: '{date_str}'. Bitte das Format TT.MM.JJJJ verwenden, z. B. 24.12.2024"
        )


def parse_time(time_str: str) -> time:
    try:
        return datetime.strptime(time_str, '%H:%M').time()
    except ValueError:
        raise ValueError(
            f"Ungültige Uhrzeit: '{time_str}'. Bitte das Format HH:MM verwenden, z. B. 14:30"
        )


RUNOFF_MIN_HOURS = 1  # Discord-Minimum für Umfragen
RUNOFF_MAX_HOURS = 48
RUNOFF_BUFFER_HOURS = 1  # Zeit zwischen Stichwahl-Ende und frühestem Termin


def parse_option_start(label: str) -> datetime:
    """Liest den Startzeitpunkt aus einem Options-Label ('TT.MM.JJJJ HH:MM [TZ]')."""
    try:
        date_str, time_str = label.split(maxsplit=1)
    except ValueError:
        raise ValueError(f"Ungültige Option: '{label}'.")
    return datetime.combine(parse_date(date_str), parse_time(time_str.split()[0]), tzinfo=TZ)


def calc_runoff_hours(now: datetime, earliest_start: datetime) -> int | None:
    """Dauer der Stichwahl in vollen Stunden, abhängig vom frühesten Termin.

    Die Stichwahl bekommt die Hälfte der Zeit bis zum frühesten Termin
    (mindestens 1, höchstens 48 Stunden). Sie muss spätestens
    RUNOFF_BUFFER_HOURS vor dem Termin enden. Reicht die Zeit dafür nicht,
    ist keine Stichwahl möglich (None).
    """
    available = (earliest_start - now).total_seconds() / 3600 - RUNOFF_BUFFER_HOURS
    if available < RUNOFF_MIN_HOURS:
        return None
    return max(RUNOFF_MIN_HOURS, min(RUNOFF_MAX_HOURS, int(available // 2)))


def format_dt(dt: datetime) -> str:
    return dt.astimezone(TZ).strftime('%d.%m.%Y %H:%M')


def format_date(d: date) -> str:
    return d.strftime('%d.%m.%Y')
