import re
from datetime import datetime, timedelta

def parse_czech_datetime(text: str, now: datetime | None = None) -> datetime:
    """
    Parse Czech date/time strings into Python datetime.
    
    Examples of inputs:
      - "před 55 min."
      - "dnes v 18:43"
      - "včera v 18:43"
      - "pátek 3. října"
    """
    # Czech month names in genitive
    CZECH_MONTHS = {
        "ledna": 1,
        "února": 2,
        "března": 3,
        "dubna": 4,
        "května": 5,
        "června": 6,
        "července": 7,
        "srpna": 8,
        "září": 9,
        "října": 10,
        "listopadu": 11,
        "prosince": 12,
    }

    if now is None:
        now = datetime.now()

    text = text.strip().lower()

    # Case 1: "před X min."
    m = re.match(r"před\s+(\d+)\s*min\.?", text)
    if m:
        minutes = int(m.group(1))
        return now - timedelta(minutes=minutes)

    # Case 2: "dnes v HH:MM"
    m = re.match(r"dnes v\s+(\d{1,2}):(\d{2})", text)
    if m:
        hour, minute = map(int, m.groups())
        return now.replace(hour=hour, minute=minute, second=0, microsecond=0)

    # Case 3: "včera v HH:MM"
    m = re.match(r"včera v\s+(\d{1,2}):(\d{2})", text)
    if m:
        hour, minute = map(int, m.groups())
        dt = now - timedelta(days=1)
        return dt.replace(hour=hour, minute=minute, second=0, microsecond=0)

    # Case 4: "pátek 3. října"
    m = re.match(r"(pondělí|úterý|středa|čtvrtek|pátek|sobota|neděle)?\s*(\d{1,2})\.\s*(\w+)", text)
    if m:
        day = int(m.group(2))
        month_word = m.group(3)
        month = CZECH_MONTHS.get(month_word)
        if not month:
            raise ValueError(f"Unknown month name: {month_word}")
        year = now.year
        # Handle case when parsed month is in the future (assume previous year)
        if month > now.month or (month == now.month and day > now.day):
            year -= 1
        return datetime(year, month, day, 0, 0, 0)

    return None