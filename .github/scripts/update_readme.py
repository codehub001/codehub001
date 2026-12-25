import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

USERNAME = os.environ.get("GITHUB_ACTOR", "codehub001")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
README_PATH = "README.md"


def fetch_json(url: str):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-profile-updater",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def replace_block(content: str, tag: str, new_body: str) -> str:
    pattern = re.compile(
        rf"(<!-- {tag}:START -->)(.*?)(<!-- {tag}:END -->)",
        re.DOTALL,
    )
    return pattern.sub(rf"\1\n{new_body}\n\3", content)


def update_projects_and_stats(content: str) -> str:
    repos = fetch_json(
        f"https://api.github.com/users/{USERNAME}/repos?sort=pushed&per_page=100&type=owner"
    )
    public_repos = [
        r for r in repos
        if not r.get("private") and r.get("name", "").lower() != USERNAME.lower()
    ]
    total_stars = sum(r.get("stargazers_count", 0) for r in public_repos)
    latest = public_repos[:6]

    if not latest:
        return content

    top = latest[0]
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    stats_md = "\n".join([
        f"- **Currently Working On (Latest Push):** [{top['name']}]({top['html_url']})",
        f"- **Public Repositories:** `{len(public_repos)}` · **Total Stars:** `{total_stars}`",
        f"- **Last Auto-Synced:** `{now_utc}`",
    ])
    content = replace_block(content, "PROFILE-STATS", stats_md)

    rows = [
        "| Repository | Description | Language | Last Pushed |",
        "| :--- | :--- | :---: | :---: |",
    ]
    for r in latest:
        name = r["name"]
        url = r["html_url"]
        desc = (r.get("description") or "Research & engineering repository").replace("|", "\\|")
        if len(desc) > 110:
            desc = desc[:107] + "..."
        lang = r.get("language") or "Research"
        pushed = (r.get("pushed_at") or "")[:10]
        rows.append(f"| [{name}]({url}) | {desc} | `{lang}` | `{pushed}` |")

    return replace_block(content, "LATEST-PROJECTS", "\n".join(rows))


def update_hashnode(content: str) -> str:
    rss_url = "https://hashnode.com/@codehub01/rss.xml"
    try:
        req = urllib.request.Request(rss_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        items = root.findall("./channel/item")[:5]
        if items:
            lines = []
            for item in items:
                title = (item.findtext("title") or "Untitled").strip()
                link = (item.findtext("link") or "").strip()
                lines.append(f"- [{title}]({link})")
            return replace_block(content, "BLOG-POST-LIST", "\n".join(lines))
    except Exception:
        pass
    return content


def main():
    with open(README_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    updated = update_projects_and_stats(content)
    updated = update_hashnode(updated)

    if updated != content:
        with open(README_PATH, "w", encoding="utf-8") as f:
            f.write(updated)
        print("README.md updated successfully.")
    else:
        print("No changes detected.")


if __name__ == "__main__":
    main()
