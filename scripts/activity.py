"""Render the profile calendar, optionally refreshing recent days via GitHub Actions."""
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
from time import time
from urllib.request import Request, urlopen

URL = "https://github.com/users/nehnamehranmk638-dev/contributions"
OUTPUT = Path(__file__).resolve().parents[1] / "art" / "calendar.svg"
README = OUTPUT.parents[1] / "README.md"
PROFILE_TIME = timezone(timedelta(hours=5, minutes=30), "IST")
# GitHub's relative raw-file redirect drops query parameters.
CARD_URL = "https://raw.githubusercontent.com/nehnamehranmk638-dev/nehnamehranmk638-dev/main/art/calendar.svg"


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.dates = {}
        self.days = {}
        self.total = None
        self.field = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and "data-date" in attrs:
            self.dates[attrs["id"]] = date.fromisoformat(attrs["data-date"])
        if tag == "tool-tip" and attrs.get("for") in self.dates:
            self.field = self.dates[attrs["for"]]
        if attrs.get("id") == "js-contribution-activity-description":
            self.field = "total"

    def handle_data(self, data):
        if self.field is None or not data.strip():
            return
        number = data.split()[0].replace(",", "")
        value = 0 if number == "No" else int(number)
        if self.field == "total":
            self.total = value
        else:
            self.days[self.field] = value
        self.field = None

    def validated(self):
        dates = sorted(self.days)
        if not 365 <= len(dates) <= 371 or (dates[-1] - dates[0]).days + 1 != len(dates):
            raise ValueError("Incomplete GitHub contribution calendar")
        if len(dates) != len(self.dates) or self.total != sum(self.days.values()):
            raise ValueError("Daily counts disagree with GitHub's total")
        return [self.days[d] for d in dates], dates[-1]


def streaks(values):
    longest = run = 0
    for n in values:
        run = run + 1 if n else 0
        longest = max(longest, run)
    # Today is still in progress. An active streak may end yesterday.
    current = 0
    for n in reversed(values if values[-1] else values[:-1]):
        if not n:
            break
        current += 1
    return current, longest


def render(values, today):
    current, best = streaks(values)
    recent = values[-30:]
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="840" height="314" viewBox="0 0 840 314" role="img">',
           f'<title>{sum(values)} public contributions in the last year. Current streak {current} days. Longest streak {best} days.</title>',
           '<rect width="840" height="314" rx="20" fill="#211935"/>',
           '<path stroke="#504064" d="M280 22v81M560 22v81M26 124h788M26 260h788"/>',
           '<g font-family="Segoe UI,Arial,sans-serif" fill="#eee6ff">']

    def text(x, y, words, size=16, color="#e5d7ff", anchor="middle", weight=500):
        svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" font-weight="{weight}" fill="{color}">{words}</text>')

    for x, n, label, color in [(140, sum(values), "Contributions", "#f9a7ce"),
                                (420, current, "Current streak", "#ffcf98"),
                                (700, best, "Longest streak", "#c7adff")]:
        text(x, 56, f"{n:,}", 40, color, weight=700)
        text(x, 83, label, 19, weight=600)
        text(x, 104, "Last year" if x == 140 else ("day" if n == 1 else "days"), 15, "#c7b5d9")
    text(28, 154, "Last 30 days", 18, "#fff2fa", "start", 600)
    text(812, 154, f"{sum(recent):,} contributions", 16, "#f9a7ce", "end")
    for i, n in enumerate(recent):
        x = 31 + 26 * i
        height = round(70 * n / max(1, max(recent))) if n else 3
        color = "#f9a7ce" if n else "#57436e"
        d = today - timedelta(days=29-i)
        svg.append(f'<rect x="{x}" y="{252-height}" width="18" height="{height}" rx="2" fill="{color}"><title>{d.isoformat()} · {n}</title></rect>')
        if n:
            text(x+9, 245-height, str(n), 14, "#ffdbb6")
    text(28, 290, f"{today - timedelta(days=29):%b %d}", 15, anchor="start")
    text(420, 290, "Public GitHub calendar", 15, "#c7b5d9")
    text(812, 290, f"{today:%b %d, %Y}", 15, anchor="end")
    return "\n".join(svg + ["</g></svg>", ""])


def recent_counts(today, token):
    # The logged-out HTML calendar can lag behind the profile. Query only daily
    # counts, using the dates of the same 30 bars shown in the README.
    start = today - timedelta(days=29)
    query = """
      query($from: DateTime!, $to: DateTime!) {
        user(login: "nehnamehranmk638-dev") {
          contributionsCollection(from: $from, to: $to) {
            contributionCalendar {
              weeks { contributionDays { date contributionCount } }
            }
          }
        }
      }
    """
    variables = {"from": f"{start}T00:00:00Z", "to": f"{today}T23:59:59Z"}
    request = Request("https://api.github.com/graphql",
                      data=json.dumps({"query": query, "variables": variables}).encode(),
                      headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    with urlopen(request, timeout=20) as response:
        result = json.load(response)
    if result.get("errors"):
        raise ValueError("GitHub calendar query failed")
    weeks = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = {date.fromisoformat(day["date"]): day["contributionCount"]
            for week in weeks for day in week["contributionDays"]}
    counts = [days[start + timedelta(days=i)] for i in range(30)]
    if any(type(n) is not int or n < 0 for n in counts):
        raise ValueError("Invalid daily count")
    return counts


def publish(svg):
    # Change the URL only when the card changes, so old browser caches expire.
    data = svg.encode("utf-8")
    version = sha256(data).hexdigest()[:16]
    source = README.read_text(encoding="utf-8")
    updated, count = re.subn(
        re.escape(f'src="{CARD_URL}') + r'\?v=[0-9a-f]+"',
        f'src="{CARD_URL}?v={version}"', source)
    if count != 1:
        raise ValueError("Expected one profile calendar image")
    OUTPUT.write_bytes(data)
    README.write_bytes(updated.encode("utf-8"))


def fetch_calendar(params=""):
    calendar = Calendar()
    request = Request(f"{URL}?{params}v={int(time())}",
                      headers={"Accept-Language": "en", "Cache-Control": "no-cache"})
    with urlopen(request, timeout=30) as response:
        calendar.feed(response.read().decode("utf-8"))
    return calendar


def align_profile_day(values, today, local_day):
    if today == local_day:
        return values, today
    if local_day != today + timedelta(days=1):
        raise ValueError("Unexpected GitHub calendar date")
    # Until midnight UTC, GitHub exposes today's IST count in its year view.
    year = local_day.year
    annual = fetch_calendar(f"from={year}-01-01&to={year}-12-31&")
    annual.validated()
    values = values + [annual.days[local_day]]
    # GitHub shows 53 columns starting Sunday. Drop a week on rollover.
    if len(values) > 371:
        values = values[7:]
    return values, local_day


if __name__ == "__main__":
    values, today = fetch_calendar().validated()
    if token := os.getenv("GH_TOKEN"):
        try:
            values[-30:] = recent_counts(today, token)
            print(f"Updated recent days via GitHub API. Rolling total: {sum(values)}")
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f"::warning::Using the public calendar ({type(error).__name__})")
    values, today = align_profile_day(values, today, datetime.now(PROFILE_TIME).date())
    print(f"Profile through {today}: {sum(values)} contributions")
    publish(render(values, today))
