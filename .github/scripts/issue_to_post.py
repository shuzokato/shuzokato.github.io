"""Make the blog match a GitHub issue (JSON from the GitHub API).

Usage: issue_to_post.py sync ISSUE_JSON LABELED_TIMES
       issue_to_post.py delete ISSUE_JSON

"sync" writes the post if the issue has the "publish" label and removes it if
not. LABELED_TIMES is a text file listing each time that label was added, one
per line. The earliest is when the post was first published, which sets its URL,
so taking a post down and publishing it again keeps its URL. A post that already
exists always keeps its URL.

The post shows its first-published date unless the issue title starts with
another one, such as "2026-11-20 My title". That date is left out of the post's
title. It changes the date shown and the order of posts, but never the URL.

Posts are named after the issue number, such as _posts/2026-11-28-2.md. Posts
written by hand need a name that isn't just a number, or they could be replaced.

An issue that also has the "journal" label goes to the Journal Club page
instead of the blog: it is written to _journal/ with a /journal-club/ URL.
Adding or removing that label later moves the post (its URL changes too).
"""

import json
import re
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

LABEL = "publish"
JOURNAL_LABEL = "journal"
POSTS = Path("_posts")
JOURNAL = Path("_journal")  # the "journal" collection in _config.yml
TIMEZONE = ZoneInfo("Europe/Berlin")  # keep in sync with _config.yml


def has_label(issue, wanted):
    return any(label["name"].lower() == wanted for label in issue["labels"])


def is_published(issue):
    return has_label(issue, LABEL)


def find_posts(issue):
    """The issue's post in either the blog or the journal club, if any."""
    name = re.compile(rf"\d{{4}}-\d\d-\d\d-{int(issue['number'])}\.md")
    return sorted(
        p for folder in (POSTS, JOURNAL) for p in folder.glob("*.md")
        if name.fullmatch(p.name)
    )


def existing_first_published(path):
    front_matter = path.read_text(encoding="utf-8").split("---\n")[1]
    fields = dict(line.split(": ", 1) for line in front_matter.splitlines())
    # Posts made before custom dates existed only have "date".
    value = fields.get("first_published", fields["date"])
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S %z")


def first_published(labeled_times):
    times = [
        datetime.fromisoformat(t.replace("Z", "+00:00")) for t in labeled_times.split()
    ]
    # Fall back to now in case GitHub has not recorded the label event yet.
    return min(times, default=datetime.now(timezone.utc)).astimezone(TIMEZONE)


def split_custom_date(title, first):
    """Return (date, title), taking the date from a title like "2026-11-20 Trip".

    If the title doesn't start with a real date and a space, it is left unchanged,
    so a typo shows up in the post's title instead of being silently dropped.
    """
    start, _, rest = title.partition(" ")
    # NFKC turns full-width characters from Japanese keyboards into plain ones.
    start = unicodedata.normalize("NFKC", start)
    match = re.fullmatch(r"(\d{4})([-/.])(\d{1,2})\2(\d{1,2})", start)
    if not match:
        return first, title
    try:
        # Keep the time, so posts with the same date stay in publishing order.
        date = datetime(
            int(match[1]), int(match[3]), int(match[4]),
            first.hour, first.minute, first.second, tzinfo=TIMEZONE,
        )
    except ValueError:
        return first, title
    # If the title is only a date, keep it so the post still has a title.
    return date, rest or title


def render(issue, first, url_prefix):
    # split() also treats the full-width space from Japanese keyboards as a space.
    date, title = split_custom_date(" ".join(issue["title"].split()), first)
    title = json.dumps(title, ensure_ascii=False)
    body = (issue["body"] or "").replace("\r\n", "\n").strip()
    # The body is wrapped in a raw block so that Jekyll shows text such as
    # {{ x }} as written. Don't let the body close that block early.
    body = re.sub(r"\{%(?=-?\s*endraw)", "&#123;%", body)
    # An excerpt would cut the raw block in half, so excerpts are turned off.
    return (
        "---\n"
        "layout: post\n"
        f"title: {title}\n"
        f"date: {date:%Y-%m-%d %H:%M:%S %z}\n"
        f"first_published: {first:%Y-%m-%d %H:%M:%S %z}\n"
        f"permalink: /{url_prefix}/{first:%Y-%m-%d}-{int(issue['number'])}/\n"
        'excerpt_separator: ""\n'
        "---\n"
        "{% raw %}\n"
        f"{body}\n"
        "{% endraw %}\n"
    )


def main():
    action, json_file, *rest = sys.argv[1:]
    if action not in ("sync", "delete"):
        sys.exit(f"Unknown action: {action}")
    issue = json.loads(Path(json_file).read_text(encoding="utf-8"))
    posts = find_posts(issue)

    if action == "delete" or not is_published(issue):
        for path in posts:
            path.unlink()
            print(f"Removed {path}")
        return

    if has_label(issue, JOURNAL_LABEL):
        folder, url_prefix = JOURNAL, "journal-club"
    else:
        folder, url_prefix = POSTS, "blog"

    if posts:
        first = existing_first_published(posts[0])
    else:
        first = first_published(Path(rest[0]).read_text(encoding="utf-8"))
    path = folder / f"{first:%Y-%m-%d}-{int(issue['number'])}.md"
    # If the "journal" label was added or removed, drop the post from the other place.
    for old in posts:
        if old != path:
            old.unlink()
            print(f"Removed {old}")
    folder.mkdir(exist_ok=True)
    path.write_text(render(issue, first, url_prefix), encoding="utf-8")
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()
