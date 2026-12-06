import random
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from enum import IntEnum
from pathlib import Path


JST = timezone(timedelta(hours=9))
PAUSE_FILE = Path(__file__).with_name("progress_paused_date.txt")
PENDING_FILE = Path(__file__).with_name("progress_pending_message.txt")
TIME_WORD = re.compile(r"(?<!\d)([01]?\d|2[0-3])時(?!間)(?:([0-5]?\d)分|(?!\d+分))")


class MessageColumn(IntEnum):
    PROMPT = 1
    ENCOURAGEMENT = 2
    ACKNOWLEDGEMENT = 3
    PAUSE = 4
    PAUSE_ERROR = 5


def choose_message(workbook, column):
    values = workbook.worksheet("progress").col_values(column)
    phrases = [value.strip() for value in values[1:] if value.strip()]
    if not phrases:
        raise ValueError(f"progress シートの第{int(column)}列に文言がありません")
    return random.choice(phrases)  # 指定された列の2行目以降から、空欄を除いて1件返す


def work_start(now):
    """直近の日本時間14時。翌日の午前中も同じ作業枠として扱う。"""
    local = now.astimezone(JST)
    start = local.replace(hour=14, minute=0, second=0, microsecond=0)
    return start if local >= start else start - timedelta(days=1)


def next_reminder(now):
    start = work_start(now)
    end = start + timedelta(hours=12)
    if now < end:
        due = now + timedelta(minutes=random.randint(30, 120))
        if due < end:
            return due
    return start + timedelta(days=1, minutes=random.randint(30, 120))


def record_prompt(message_id):
    temp = PENDING_FILE.with_suffix(".tmp")
    temp.write_text(str(message_id), encoding="ascii")
    temp.replace(PENDING_FILE)


def record_response(message_id):
    try:
        prompt_id = int(PENDING_FILE.read_text(encoding="ascii"))
    except FileNotFoundError:
        return False
    if message_id > prompt_id:
        PENDING_FILE.unlink()
        return True
    return False


def can_send(due, now):
    start = work_start(now)
    if not start <= due <= now < start + timedelta(hours=12) or PENDING_FILE.exists():
        return False
    try:
        saved = PAUSE_FILE.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return True
    if "T" in saved:
        return due >= datetime.fromisoformat(saved)
    return saved != start.date().isoformat()


def pause(now, until=None):
    temp = PAUSE_FILE.with_suffix(".tmp")
    end = until if until is not None else work_start(now).date()
    temp.write_text(end.isoformat(), encoding="utf-8")
    temp.replace(PAUSE_FILE)


def requested_time(content, now):
    match = TIME_WORD.search(unicodedata.normalize("NFKC", content))
    if match is None:
        return None
    local = now.astimezone(JST)
    until = local.replace(hour=int(match[1]), minute=int(match[2] or 0), second=0, microsecond=0)
    if until < local.replace(second=0, microsecond=0):
        until += timedelta(days=1)
    return until


def reply_column(workbook, content, until=None):
    if until is not None:
        return MessageColumn.PAUSE  # 再開時刻の指定があれば、D列（休止受付）から返す
    text = unicodedata.normalize("NFKC", content)
    columns = workbook.worksheet("progress").get("F2:G", major_dimension="COLUMNS")
    progress_words = columns[0] if columns else []
    pause_words = columns[1] if len(columns) > 1 else []
    if any(unicodedata.normalize("NFKC", word.strip()) in text for word in pause_words if word.strip()):
        return MessageColumn.PAUSE  # G列の休止語を含む場合は、D列（休止受付）から返す
    if any(word.strip() in content for word in progress_words if word.strip()):
        return MessageColumn.ENCOURAGEMENT  # F列の進捗語を含む場合は、B列（進捗報告への返信）から返す
    return MessageColumn.ACKNOWLEDGEMENT  # どちらにも当てはまらない場合は、C列（通常の返信）から返す
