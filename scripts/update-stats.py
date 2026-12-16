#!/usr/bin/env python3
import json
import os
import re
import urllib.request
from calendar import monthrange
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

API = "https://api.github.com"
ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"
ICONS = ROOT / "icons"
NON_CODE = {"HTML", "CSS", "SCSS", "Shell", "Dockerfile", "Makefile"}
SHOWN_LANGUAGES = 5
PERIOD_MONTHS = 9


def request(url, body=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode() if body else None,
        headers={
            "Authorization": f"Bearer {os.environ['GH_TOKEN']}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req) as res:
        return json.load(res), res.headers.get("Link", "")


def months_ago(moment, months):
    year, month = divmod(moment.year * 12 + moment.month - 1 - months, 12)
    month += 1
    return moment.replace(year=year, month=month, day=min(moment.day, monthrange(year, month)[1]))


def contribution_days():
    query = "query($from: DateTime!, $to: DateTime!) { viewer { contributionsCollection(from: $from, to: $to) { totalCommitContributions contributionCalendar { weeks { contributionDays { contributionCount weekday } } } } } }"
    now = datetime.now(timezone.utc)
    period = {"from": months_ago(now, PERIOD_MONTHS).isoformat(), "to": now.isoformat()}
    data, _ = request(f"{API}/graphql", {"query": query, "variables": period})
    collection = data["data"]["viewer"]["contributionsCollection"]
    days = [d for w in collection["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    return collection["totalCommitContributions"], days


def own_repos():
    repos, url = [], f"{API}/user/repos?affiliation=owner&per_page=100"
    while url:
        page, link = request(url)
        repos += [r["name"] for r in page if not r["fork"]]
        match = re.search(r'<([^>]+)>; rel="next"', link)
        url = match.group(1) if match else None
    return repos


def language_shares(repos, owner):
    totals = Counter()
    for name in repos:
        langs, _ = request(f"{API}/repos/{owner}/{name}/languages")
        totals.update(langs)
    all_bytes = sum(totals.values())
    code = [(lang, b) for lang, b in totals.most_common() if lang not in NON_CODE]
    shown = [(lang, round(b / all_bytes * 100)) for lang, b in code[:SHOWN_LANGUAGES]]
    return shown, 100 - sum(p for _, p in shown)


def longest_streak(days):
    best = current = 0
    for d in days:
        current = current + 1 if d["contributionCount"] else 0
        best = max(best, current)
    return best


def swiss(n):
    return f"{n:,}".replace(",", "'")


def legend_marker(lang):
    icon = ICONS / f"{lang.lower()}.svg"
    if not icon.exists():
        return '<span class="dot"></span>'
    return icon.read_text().strip().replace("<svg ", '<svg aria-hidden="true" ', 1)


def render(commits, days, repo_count, shown, other):
    active = [d for d in days if d["contributionCount"]]
    total = sum(d["contributionCount"] for d in days)
    weekday_share = round(sum(d["contributionCount"] for d in days if 1 <= d["weekday"] <= 5) / total * 100)
    per_day = round(commits / len(active))
    segments = shown + [("Other", other)]
    bar = "".join(f'<span class="lang-{i}" style="width: {p}%"></span>' for i, (_, p) in enumerate(segments))
    legend = "\n".join(
        f'          <li class="lang-{i}">{legend_marker(lang)}{lang} <b>{p}%</b></li>' for i, (lang, p) in enumerate(segments)
    )
    return f"""      <div class="stats">
        <div class="stat"><div class="stat-value gradient">{swiss(commits)}</div><div class="stat-label">commits in the last {PERIOD_MONTHS} months</div></div>
        <div class="stat"><div class="stat-value gradient">{per_day}</div><div class="stat-label">commits per active day</div></div>
        <div class="stat"><div class="stat-value gradient">{len(active)}</div><div class="stat-label">active days, {weekday_share}% on weekdays</div></div>
        <div class="stat"><div class="stat-value gradient">{longest_streak(days)}</div><div class="stat-label">days longest streak</div></div>
      </div>
      <div class="stack">
        <div class="stack-head"><strong>Stack</strong><span>Languages across {repo_count} repositories &middot; as of {date.today():%d.%m.%Y}</span></div>
        <div class="stack-bar" aria-hidden="true">{bar}</div>
        <ul class="stack-legend">
{legend}
        </ul>
      </div>
"""


def main():
    owner = os.environ["GITHUB_REPOSITORY_OWNER"]
    commits, days = contribution_days()
    repos = own_repos()
    shown, other = language_shares(repos, owner)
    block = render(commits, days, len(repos), shown, other)
    html = INDEX.read_text()
    html, count = re.subn(
        r"(<!-- stats:start -->\n).*?(      <!-- stats:end -->)",
        lambda m: m.group(1) + block + m.group(2),
        html,
        flags=re.S,
    )
    if count != 1:
        raise SystemExit("stats markers not found in index.html")
    INDEX.write_text(html)


if __name__ == "__main__":
    main()
