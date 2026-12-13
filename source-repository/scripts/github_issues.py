#!/usr/bin/env python3
"""
How to use:
- export GITHUB_TOKEN=ghp_yourtokenhere

- Preview without posting
  python github_issues.py input.json --dry-run

- Custom output CSV path
  python github_issues.py input.json --csv-out my_issues.csv

- Custom issue title:
  python github_issues.py input.json --title "Feedback request: MCP permission manifest"



For each entry:
- Use `gitRemote` to determine the repo
- Create a GitHub issue containing the provided `finalManifest`
- Print the created issue URL
- Save results to a CSV file (one row per issue attempt)

Auth:
  Provide a GitHub token via the GITHUB_TOKEN environment variable, or pass --token.
  The token needs 'repo' scope for private repos (public_repo for public).
"""

import argparse
import csv
import json
import os
import re
import sys
import textwrap
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

GITHUB_API = "https://api.github.com"


def parse_repo_url(repo_url: str) -> Tuple[str, str]:
    """
    Accepts forms like:
      - https://github.com/owner/repo
      - https://github.com/owner/repo/
      - https://github.com/owner/repo.git
      - git@github.com:owner/repo.git
      - ssh://git@github.com/owner/repo.git
    Returns (owner, repo)
    """
    if not repo_url:
        raise ValueError("Empty repo URL")

    repo_url = repo_url.strip()

    # SSH forms
    m = re.match(
        r"^git@github\.com:(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?$", repo_url
    )
    if m:
        return m.group("owner"), m.group("repo")

    m = re.match(
        r"^ssh://git@github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?/?$",
        repo_url,
    )
    if m:
        return m.group("owner"), m.group("repo")

    # HTTPS forms
    m = re.match(
        r"^https?://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?/?$",
        repo_url,
    )
    if m:
        return m.group("owner"), m.group("repo")

    raise ValueError(f"Could not parse GitHub repo from URL: {repo_url}")


def pretty_json(obj: Any) -> str:
    """Pretty-print a JSON-serializable object with sorted keys."""
    try:
        return json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True)
    except TypeError:
        # As a fallback, just str() it
        return str(obj)


def build_issue_body(name, final_manifest_obj: Any) -> str:
    """
    Build the issue body with the provided finalManifest embedded.
    """
    manifest_str = pretty_json(final_manifest_obj)
    msg = textwrap.dedent(
        """\
        Dear Authors / Maintainers,

        We are researchers from the University of St. Gallen studying how to make Model Context Protocol (MCP) servers safer to run via a sandboxed permission system. As part of our study, we auto generated a permission manifest for your MCP server and would love your feedback on whether it is correct and complete.

        The MCP server in question is: {mcp_name}

        Please review the manifest below and let us know:

        * Are the permissions and their scopes correct?
        * Are any permissions missing?
        * Do any permissions need to be runtime-scoped (e.g., a specific project directory) rather than global?

        **Proposed manifest (please review)**

        ```json
        {json_block}
        ```

        Please let us know if you have any questions and/or remarks.

        In case you want to see the (current) full permission system:
        <details><summary>MCP Permission System</summary>
        <p>

        | Permission                         | Description                     | Notes                                      |
        | ---------------------------------- | ------------------------------- | ------------------------------------------ |
        | `mcp.ac.filesystem.read`           | Read files/directories          |                                            |
        | `mcp.ac.filesystem.write`          | Write/create files              |                                            |
        | `mcp.ac.filesystem.delete`         | Delete files or directories     |                                            |
        | `mcp.ac.system.env.read`           | Read environment variables      | e.g., `API_KEY`, `PATH`                    |
        | `mcp.ac.system.env.write`          | Set environment variables       | setting the env variables                  |
        | `mcp.ac.system.exec`               | Execute OS commands             | CLI runners, shells                        |
        | `mcp.ac.system.process`            | List or kill processes          |                                            |
        | `mcp.ac.network.client`            | General Outgoing network access |                                            |
        | `mcp.ac.network.server`            | Accept incoming connections     |                                            |
        | `mcp.ac.network.bluetooth`         | Use Bluetooth connections       | macOS TCC-protected                        |
        | `mcp.ac.peripheral.camera`         | Capture images/video            | macOS TCC-controlled                       |
        | `mcp.ac.peripheral.microphone`     | Record audio                    | TCC-protected                              |
        | `mcp.ac.peripheral.speaker`        | Play audio                      |                                            |
        | `mcp.ac.peripheral.screen.capture` | Screen capture                  | Requires consent (macOS: Screen Recording) |
        | `mcp.ac.location`                  | Access location data            | From Wi-Fi, IP, GNSS                       |
        | `mcp.ac.notifications.post`        | Show system notifications       | macOS/Windows                              |
        | `mcp.ac.clipboard.read` / `.write` | Read/write clipboard            | Copy-paste support                         |
        
        </p>
        </details>

        Thank you very much for your time and your efforts in making MCP more secure.
        """
    )
    return msg.replace("{json_block}", manifest_str).replace("{mcp_name}", name)


def ensure_issues_enabled(
    owner: str, repo: str, headers: Dict[str, str]
) -> Dict[str, Any]:
    r = requests.get(f"{GITHUB_API}/repos/{owner}/{repo}", headers=headers, timeout=30)
    if r.status_code == 404:
        raise RuntimeError("Repository not found or you do not have access.")
    if r.status_code != 200:
        raise RuntimeError(f"Failed to fetch repo details: {r.status_code} {r.text}")
    data = r.json()
    if not data.get("has_issues", True):
        raise RuntimeError("Issues are disabled for this repository.")
    return data


def create_issue(
    owner: str, repo: str, title: str, body: str, headers: Dict[str, str]
) -> str:
    payload = {"title": title, "body": body}
    r = requests.post(
        f"{GITHUB_API}/repos/{owner}/{repo}/issues",
        headers=headers,
        json=payload,
        timeout=30,
    )
    if r.status_code == 201:
        return r.json().get("html_url", "(issue created, but URL missing)")
    elif r.status_code == 410:
        raise RuntimeError("Issues are disabled on this repository (410 Gone).")
    elif r.status_code == 401:
        raise RuntimeError("Unauthorized. Check your token.")
    elif r.status_code == 403:
        raise RuntimeError(f"Forbidden: {r.json().get('message', r.text)}")
    else:
        raise RuntimeError(f"Failed to create issue: {r.status_code} {r.text}")


def load_entries(json_path: Path) -> List[Dict[str, Any]]:
    raw = json_path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise SystemExit(f"Error: JSON parse failed for {json_path}: {e}")

    if not isinstance(data, list):
        raise SystemExit(
            "Error: Expected the JSON file to contain a top-level list of entries."
        )

    # (Optional) minimal validation
    for i, entry in enumerate(data):
        if not isinstance(entry, dict):
            raise SystemExit(f"Error: Entry {i} is not an object.")
        for key in ("gitRemote", "finalManifest"):
            if key not in entry:
                raise SystemExit(f"Error: Entry {i} missing required key '{key}'.")
    return data


def write_csv(rows: List[Dict[str, Any]], csv_path: Path) -> None:
    fieldnames = [
        "index",
        "name",
        "owner",
        "repo",
        "gitRemote",
        "issue_url",
        "status",
        "error",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def main():
    parser = argparse.ArgumentParser(
        description="Create GitHub issues from a JSON file containing MCP final manifests."
    )
    parser.add_argument(
        "json_file",
        help="Path to the JSON file (list of entries with gitRemote and finalManifest)",
    )
    parser.add_argument(
        "--token",
        default=os.getenv("GITHUB_TOKEN"),
        help="GitHub personal access token (default: $GITHUB_TOKEN)",
    )
    parser.add_argument(
        "--csv-out",
        default="created_issues.csv",
        help="Path to CSV file to write results (default: created_issues.csv)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be posted without creating issues",
    )
    args = parser.parse_args()

    if not args.token and not args.dry_run:
        print(
            "Error: A GitHub token is required (set GITHUB_TOKEN or pass --token), unless using --dry-run.",
            file=sys.stderr,
        )
        sys.exit(1)

    json_path = Path(args.json_file)
    if not json_path.is_file():
        print(f"Error: JSON file not found: {json_path}", file=sys.stderr)
        sys.exit(1)

    entries = load_entries(json_path)

    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {args.token}" if args.token else "",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "mcp-manifest-issue-script",
    }

    results: List[Dict[str, Any]] = []

    for idx, entry in enumerate(entries):
        name: Optional[str] = entry.get("name")
        git_remote: str = entry.get("gitRemote")
        final_manifest = entry.get("finalManifest")
        title = f"Request: Review auto-generated MCP permission manifest for {name}"

        # Build body
        body = build_issue_body(name, final_manifest)

        # Determine repo
        try:
            owner, repo = parse_repo_url(git_remote)
        except ValueError as e:
            err = f"Parse error: {e}"
            print(f"[{idx}] {err}", file=sys.stderr)
            results.append(
                {
                    "index": idx,
                    "name": name or "",
                    "owner": "",
                    "repo": "",
                    "gitRemote": git_remote,
                    "issue_url": "",
                    "status": "failed",
                    "error": err,
                }
            )
            continue

        if args.dry_run:
            print("=== DRY RUN ===")
            print(f"[{idx}] Repo: {owner}/{repo}  (from {git_remote})")
            print(f"Title: {title}")
            print("Body:\n")
            print(body)
            print("=" * 60)
            results.append(
                {
                    "index": idx,
                    "name": name or "",
                    "owner": owner,
                    "repo": repo,
                    "gitRemote": git_remote,
                    "issue_url": "(dry-run)",
                    "status": "dry-run",
                    "error": "",
                }
            )
            continue

        # Create issue
        try:
            ensure_issues_enabled(owner, repo, headers)
            issue_url = create_issue(owner, repo, title, body, headers)
            print(f"[{idx}] Issue created: {issue_url}")
            results.append(
                {
                    "index": idx,
                    "name": name or "",
                    "owner": owner,
                    "repo": repo,
                    "gitRemote": git_remote,
                    "issue_url": issue_url,
                    "status": "created",
                    "error": "",
                }
            )
        except RuntimeError as e:
            err = str(e)
            print(f"[{idx}] Error: {err}", file=sys.stderr)
            results.append(
                {
                    "index": idx,
                    "name": name or "",
                    "owner": owner,
                    "repo": repo,
                    "gitRemote": git_remote,
                    "issue_url": "",
                    "status": "failed",
                    "error": err,
                }
            )

    # Write CSV
    csv_path = Path(args.csv_out)
    write_csv(results, csv_path)
    print(f"\nResults written to: {csv_path.resolve()}")


if __name__ == "__main__":
    main()
