"""Refresh the public merged-PR section of the profile README."""

import argparse
import html
import json
import os
import re
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
START = "<!-- recent-merged-prs:start -->"
END = "<!-- recent-merged-prs:end -->"
PR_URL = re.compile(r"https://github\.com/([^/]+/[^/]+)/pull/[0-9]+")


def escape_markdown(value):
    text = html.escape(" ".join(str(value).split()), quote=False)
    return re.sub(r"([\\\[\]])", r"\\\1", text)


def get_results(input_json):
    if input_json:
        return json.loads(Path(input_json).read_text(encoding="utf-8"))

    params = urlencode(
        {
            "q": "author:jamesKhor is:pr is:merged",
            "per_page": 100,
            "sort": "updated",
            "order": "desc",
        }
    )
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "jamesKhor-profile-readme",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    request = Request(f"https://api.github.com/search/issues?{params}", headers=headers)
    with urlopen(request, timeout=20) as response:
        return json.load(response)


def render(results):
    items = results.get("items")
    if not isinstance(items, list):
        raise ValueError("GitHub response has no PR list")

    rows = []
    for item in items:
        url = item.get("html_url", "")
        match = PR_URL.fullmatch(url)
        if not match or not item.get("closed_at"):
            continue
        if match.group(1).lower() == "jameskhor/jameskhor":
            continue
        rows.append((item["closed_at"], url, match.group(1), item.get("title", "")))

    if not rows:
        raise ValueError("No verified merged PRs; leaving README unchanged")
    rows.sort(reverse=True)
    return "\n".join(
        f"- [{escape_markdown(title)}]({url}) · {escape_markdown(repo)}"
        for _, url, repo, title in rows[:5]
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-json", help="Use a saved GitHub API response for local checks")
    args = parser.parse_args()

    readme = README.read_text(encoding="utf-8")
    if readme.count(START) != 1 or readme.count(END) != 1:
        raise ValueError("README must contain one pair of generated-section markers")
    before, tail = readme.split(START, 1)
    _, after = tail.split(END, 1)
    updated = before + START + "\n" + render(get_results(args.input_json)) + "\n" + END + after
    if updated != readme:
        README.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    main()
