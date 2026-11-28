"""Turn a GitHub issue (JSON from the GitHub API) into a Jekyll post.

Usage: issue_to_post.py write|delete ISSUE_JSON

The file name depends only on the issue's number and creation date, so editing
an issue always updates the same post and never changes its URL.
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

POSTS = Path("_posts")
TIMEZONE = ZoneInfo("Europe/Berlin")  # keep in sync with _config.yml


def created_at(issue):
    utc = datetime.fromisoformat(issue["created_at"].replace("Z", "+00:00"))
    return utc.astimezone(TIMEZONE)


def post_path(issue):
    return POSTS / f"{created_at(issue):%Y-%m-%d}-issue-{int(issue['number'])}.md"


def render(issue):
    title = json.dumps(" ".join(issue["title"].split()), ensure_ascii=False)
    body = (issue["body"] or "").replace("\r\n", "\n").strip()
    # The body is wrapped in a raw block so that Jekyll shows text such as
    # {{ x }} as written. Don't let the body close that block early.
    body = re.sub(r"\{%(?=-?\s*endraw)", "&#123;%", body)
    # An excerpt would cut the raw block in half, so excerpts are turned off.
    return (
        "---\n"
        "layout: post\n"
        f"title: {title}\n"
        f"date: {created_at(issue):%Y-%m-%d %H:%M:%S %z}\n"
        'excerpt_separator: ""\n'
        "---\n"
        "{% raw %}\n"
        f"{body}\n"
        "{% endraw %}\n"
    )


def main():
    action, json_file = sys.argv[1:]
    issue = json.loads(Path(json_file).read_text(encoding="utf-8"))
    path = post_path(issue)
    if action == "write":
        POSTS.mkdir(exist_ok=True)
        path.write_text(render(issue), encoding="utf-8")
    elif action == "delete":
        path.unlink(missing_ok=True)
    else:
        sys.exit(f"Unknown action: {action}")
    print(f"{action}: {path}")


if __name__ == "__main__":
    main()
