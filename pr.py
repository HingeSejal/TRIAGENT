import base64
import hashlib
import json
import os
import sys
from pathlib import Path
from urllib.parse import quote

import requests
from dotenv import load_dotenv

from guardrails import Guard

load_dotenv()
RUNS = Path("runs")


def load(name):
    path = RUNS / name
    if not path.exists():
        sys.exit(f"Missing {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def api(method, path, token, **kwargs):
    r = requests.request(
        method, f"https://api.github.com{path}",
        headers={"Authorization": f"Bearer {token}"}, timeout=30, **kwargs)
    if not r.ok:
        sys.exit(f"GitHub error {r.status_code}: {r.json().get('message')}")
    return r.json()


def main():
    fix, data, approval = load("fix.json"), load("data.json"), load("approval.json")
    repo, number = data["repo"], fix["number"]
    digest = hashlib.sha256(
        json.dumps([repo, fix], sort_keys=True).encode()).hexdigest()
    guard = Guard()

    if approval["decision"] != "approved" or approval["sha256"] != digest:
        guard.log("pr", "open_pr", "blocked", {"repo": repo}, "No valid approval")
        sys.exit("Blocked: this exact patch has not been approved.")

    read = os.environ["GITHUB_TOKEN"]
    me = api("GET", "/user", read)["login"]
    owner = repo.split("/")[0]

    if owner.lower() != me.lower():
        draft = (f"Possible fix for #{number} (AI-drafted, not tested)\n\n"
                 f"{fix['summary']}\n\n```diff\n{fix['diff']}\n```\n")
        (RUNS / "comment.md").write_text(draft, encoding="utf-8")
        guard.log("pr", "open_pr", "skipped", {"repo": repo}, "Not your repo")
        sys.exit("Not your repo. Draft saved to runs/comment.md, nothing posted.")

    token = os.environ["GITHUB_WRITE_TOKEN"]
    base = api("GET", f"/repos/{repo}", token)["default_branch"]
    head_sha = api("GET", f"/repos/{repo}/git/ref/heads/{base}", token)["object"]["sha"]

    # Check every file is unchanged BEFORE writing anything
    updates = []
    for path, new_text in fix["files"].items():
        remote = api("GET", f"/repos/{repo}/contents/{quote(path)}", token,
                     params={"ref": head_sha})
        old = base64.b64decode(remote["content"]).decode("utf-8")
        local = (Path(data["local_path"]) / path).read_text(encoding="utf-8")
        if old.replace("\r\n", "\n") != local:
            sys.exit(f"{path} changed on GitHub. Delete the local clone and rerun.")
        if "\r\n" in old:
            new_text = new_text.replace("\n", "\r\n")
        updates.append((path, new_text, remote["sha"]))

    branch = f"triagent/issue-{number}-{digest[:8]}"
    api("POST", f"/repos/{repo}/git/refs", token,
        json={"ref": f"refs/heads/{branch}", "sha": head_sha})
    for path, text, sha in updates:
        api("PUT", f"/repos/{repo}/contents/{quote(path)}", token, json={
            "message": f"Fix #{number}: update {path}",
            "content": base64.b64encode(text.encode("utf-8")).decode(),
            "sha": sha, "branch": branch})

    pr = api("POST", f"/repos/{repo}/pulls", token, json={
        "title": f"Fix #{number}", "head": branch, "base": base, "draft": True,
        "body": f"Fixes #{number}\n\n{fix['summary']}\n\nAI-drafted, not tested."})
    guard.log("pr", "open_pr", "ok", {"repo": repo}, pr["html_url"])
    print("Draft PR opened:", pr["html_url"])


if __name__ == "__main__":
    main()