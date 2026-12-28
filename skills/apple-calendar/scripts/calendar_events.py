# /// script
# requires-python = ">=3.10"
# dependencies = ["icalendar>=6", "recurring-ical-events>=3"]
# ///
"""公開カレンダーの予定を日本時間で一覧にする。読み取り専用。

URLは環境変数 CALENDAR_URL、CALENDAR_URL_2、CALENDAR_URL_3 … から読み、すべてまとめて表示する。

使い方:
  uv run scripts/calendar_events.py                    今日から28日分
  uv run scripts/calendar_events.py --from 2026-10-01 --days 31
  uv run scripts/calendar_events.py --from 2025-05-01 --days 700 --grep '会議'
"""
import argparse
import os
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from http.client import HTTPException

import icalendar
import recurring_ical_events

JST = timezone(timedelta(hours=9))


def to_jst(value):
    if not isinstance(value, datetime):
        return datetime(value.year, value.month, value.day, tzinfo=JST), True
    return (value.astimezone(JST) if value.tzinfo else value.replace(tzinfo=JST)), False


def calendar_urls():
    """設定されているカレンダーを {環境変数名: URL} で返す。"""
    names = [name for name in os.environ if re.fullmatch(r"CALENDAR_URL(_\d+)?", name)]
    names.sort(key=lambda name: int(name.removeprefix("CALENDAR_URL").lstrip("_") or 0))
    return {name: os.environ[name].strip() for name in names if os.environ[name].strip()}


def fetch(name, url):
    try:
        with urllib.request.urlopen(re.sub(r"^webcal://", "https://", url), timeout=60) as response:
            return icalendar.Calendar.from_ical(response.read())
    except (OSError, ValueError, HTTPException) as error:
        # エラーの本文にはURLが入ることがあるので、種類だけを出す
        reason = f"HTTP {error.code}" if hasattr(error, "code") else type(error).__name__
        sys.exit(f"{name} のカレンダーを取得できませんでした: {reason}")


def main():
    today = datetime.now(JST).date()
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="start", type=date.fromisoformat, default=today)
    parser.add_argument("--days", type=int, default=28)
    parser.add_argument("--grep", help="予定名を正規表現で絞り込む")
    args = parser.parse_args()

    urls = calendar_urls()
    if not urls:
        sys.exit("環境変数 CALENDAR_URL が設定されていません")

    start = datetime(args.start.year, args.start.month, args.start.day, tzinfo=JST)
    rows = []
    for name, url in urls.items():
        events = recurring_ical_events.of(fetch(name, url)).between(
            start, start + timedelta(days=args.days))
        for event in events:
            title = str(event.get("SUMMARY", ""))
            if args.grep and not re.search(args.grep, title):
                continue
            begin, all_day = to_jst(event.start)
            end, _ = to_jst(event.end)
            rows.append((begin, end, all_day, title))

    for begin, end, all_day, title in sorted(rows):
        weekday = "月火水木金土日"[begin.weekday()]
        time = "終日" if all_day else f"{begin:%H:%M}〜{end:%H:%M}"
        print(f"{begin:%Y-%m-%d}({weekday}) {time} {title}")
    print(f"{len(rows)}件（カレンダー{len(urls)}つ）", file=sys.stderr)


if __name__ == "__main__":
    main()
