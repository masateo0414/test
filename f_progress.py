import random
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path


JST = timezone(timedelta(hours=9))
PAUSE_FILE = Path(__file__).with_name("progress_paused_date.txt")
PENDING_FILE = Path(__file__).with_name("progress_pending_message.txt")
TIME_WORD = re.compile(r"(?<!\d)([01]?\d|2[0-3])時(?!間)(?:([0-5]?\d)分|(?!\d+分))")
PROMPTS = ("進捗どうですか", "手動いてますか", "今どこまで進みましたか","サボってない？","はたらけ","どう？","どうですか","いい感じ？","順調？","どんなですか","コラ！","どすか？","ウェイ","ヨイショ","ど～？","いかが？","hey")
PROGRESS_WORDS = ("やってる", "やってます", "順調", "いい感じ", "頑張ってる", "がんばってる", "頑張ってます", "そこそこ","まあまあ","それなり")
ENCOURAGEMENTS = ("OK", "がんばれ～", "いいじゃん", "nice", "了解", "GOOD", "おお", "わかった", "うい", "安心", "やるやん","おー","わお！","お～","いえ～","ナイス","おーっ","いいすね","cool","よしゃー")
ACKNOWLEDGEMENTS = ("わかった", "了解", "おk", "おお", "あい！", "うい","おー","わお","お～","あら～","草","なるほど","ほう","ほえー","あいよ","ま～","ﾏ","フーン","ガハハ")
REPLY = ("わかった", "了解", "おk", "sry", "すまん", "乙","ほいよ","あーい","御意")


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


def pause_reply(content, until=None):
    if until is not None:
        return random.choice(REPLY)
    text = unicodedata.normalize("NFKC", content)
    if any(word in text for word in ("寝る", "ねる", "寝ます", "おやすみ")):
        return random.choice(REPLY)
    if any(word in text for word in ("無理", "むり", "ムリ", "忙しい", "いそがしい")):
        return random.choice(REPLY)
    return None


def progress_reply(content):
    if any(word in content for word in PROGRESS_WORDS):
        return random.choice(ENCOURAGEMENTS)
    return random.choice(ACKNOWLEDGEMENTS)
