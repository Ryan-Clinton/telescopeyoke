#!/usr/bin/env python3
"""What another project asks for today, and who is already on a fault of theirs (docs/agents/upstream-submission.md).

    ./ty upstream projects                          the projects it knows
    ./ty upstream rules indi-3rdparty [--keep DIR]  their rules as they are now, and what changed since they were last read
    ./ty upstream search indi-3rdparty "guide pulse" "abort" [--file indi-eqmod/eqmodbase.cpp] [--keep FILE]
                                                    their requests, issues, bugs and commits, in every repository the fix could be in

Reads only. A place that could not be read, or only in part, is said, and the exit
code is then 1: nothing found there is never the same as nothing there. Another project is a row
in PROJECTS and a page beside offering-to-indi.md.
"""
import argparse
import concurrent.futures
import difflib
import hashlib
import json
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import config

KEPT = config.DATA / "cache" / "upstream-rules"
FILES = ("AGENTS.md", "CLAUDE.md", "CONTRIBUTING.md", "README.md", "SECURITY.md", ".astyle-version", ".github/PULL_REQUEST_TEMPLATE.md",
         ".github/pull_request_template.md", ".gitlab/merge_request_templates/Default.md", "Tests/README.md")
PAGE = 100      # the most either server gives at once
MOST = 300      # results read of one search; with more than that the answer is called part read
INDI = ("indilib/indi", "indilib/indi-3rdparty")
KDE_PAGES = ("https://community.kde.org/Policies/Commit_Policy",
             "https://community.kde.org/Guidelines_and_HOWTOs/Maintainers_and_Contributions")      # AI tools, and who answers for the code
# to: where it goes; search: where the same fault may be reported or mended already; forks: where its maintainers try things first
PROJECTS = {
    "indi": {"to": "indilib/indi", "search": INDI, "forks": ("knro/indi",), "pages": (), "ours": "offering-to-indi.md"},
    "indi-3rdparty": {"to": "indilib/indi-3rdparty", "search": INDI, "forks": ("knro/indi-3rdparty", "knro/indi"), "pages": (),
                      "ours": "offering-to-indi.md"},
    "drivers-docs": {"to": "indilib/drivers-docs", "search": ("indilib/drivers-docs",), "forks": (), "pages": (), "ours": "offering-to-indi.md"},
    "kstars": {"to": "education/kstars", "search": ("education/kstars", *INDI, "rlancaste/stellarsolver"), "forks": ("mutlaqja/kstars",),
               "pages": KDE_PAGES, "bugs": "kstars", "ours": "offering-to-kstars.md"},
    "kstars-docs": {"to": "documentation/kstars-docs-kde-org", "search": ("documentation/kstars-docs-kde-org",), "forks": (),
                    "pages": KDE_PAGES, "ours": "offering-to-kstars.md"},
}
KDE = ("education/", "documentation/", "mutlaqja/kstars")       # on invent.kde.org; the rest are on GitHub


class Unread(Exception):
    pass


def gh(where, **query):
    words = ["gh", "api", "-X", "GET", where] + [w for k, v in query.items() for w in ("-f", f"{k}={v}")]
    for wait in (20, 45, 0):        # GitHub allows 30 searches a minute, every session's together
        try:
            done = subprocess.run(words, capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as problem:
            raise Unread(str(problem)) from problem
        if not (wait and done.returncode and "rate limit" in done.stderr.lower()):
            break
        time.sleep(wait)
    if done.returncode:
        raise Unread(done.stderr.strip()[:200] or "gh failed")
    return json.loads(done.stdout)


def web(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=40) as answer:
            return answer.read()
    except (OSError, ValueError) as problem:
        raise Unread(f"{url}: {problem}") from problem


def kde(repo, path):
    try:
        return json.loads(web(f"https://invent.kde.org/api/v4/projects/{urllib.parse.quote(repo, safe='')}/{path}"))
    except ValueError as problem:
        raise Unread(f"{repo}: {problem}") from problem


def pages(ask, most=MOST):
    """(everything ask(page) gives, a page at a time; whether there was more than that)."""
    got = []
    for page in range(1, most // PAGE + 1):
        more = ask(page)
        got += more
        if len(more) < PAGE:
            return got, False
    return got, True


def gh_search(what, q):
    """(how many there are, those read, why that is not all of them or None)."""
    said = {}

    def ask(page):
        answer = gh("search/" + what, q=q, per_page=PAGE, page=page)
        said["total"] = answer["total_count"]
        said["cut"] = said.get("cut") or answer.get("incomplete_results")
        return answer["items"]
    got, _ = pages(ask)
    if said["cut"]:
        return said["total"], got, "GitHub stopped the search before it had looked everywhere: ask again"
    return said["total"], got, f"{len(got)} of {said['total']} read: use narrower words" if said["total"] > len(got) else None


# Their rules ----------------------------------------------------------------

def newest(to):
    return kde(to, "repository/commits?per_page=1")[0]["id"] if to.startswith(KDE) else gh(f"repos/{to}/commits/HEAD")["sha"]


def rule_file(to, commit, name):
    """(its text at that commit, its address), or None where they have no such file."""
    url = f"https://invent.kde.org/{to}/-/raw/{commit}/{name}" if to.startswith(KDE) else f"https://raw.githubusercontent.com/{to}/{commit}/{name}"
    try:
        return web(url).decode("utf-8", "replace"), url
    except Unread as problem:
        if "HTTP Error 404" in str(problem):
            return None
        raise


def page_text(url):
    """A policy page's words without its furniture, so that only a change in the rules shows as one."""
    html = web(url).decode("utf-8", "replace")
    m = re.search(r'<div[^>]*class="[^"]*mw-parser-output[^"]*".*?(?=<div class="printfooter"|<!--\s*NewPP)', html, re.S)
    if not m:
        raise Unread(f"{url}: its text was not found on the page")
    text = re.sub(r"<(script|style)\b.*?</\1>|<[^>]+>", "", m[0], flags=re.S)
    return "\n".join(words.strip() for words in text.splitlines() if words.strip()) + "\n", url


def rules(name, keep=None):
    project = PROJECTS[name]
    to, last = project["to"], KEPT / name
    commit = newest(to)
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        jobs = [(f, pool.submit(rule_file, to, commit, f)) for f in FILES] + \
            [(u.rsplit("/", 1)[1] + ".txt", pool.submit(page_text, u)) for u in project["pages"]]
    unread, read, gone = [], [], []
    print(f"{to} at {commit}\n")
    for f, job in jobs:
        try:
            got = job.result()
        except Unread as problem:
            unread.append(f"{f}: {problem}")
            continue
        if got is None:
            if (last / f.replace("/", "__")).is_file():
                print(f"{f}: GONE since it was last read")
                gone.append(f)
            continue
        text, url = got
        read.append((f, text))
        old = last / f.replace("/", "__")
        before = old.read_text(encoding="utf-8") if old.is_file() else None
        state = "first read" if before is None else "unchanged" if before == text else "CHANGED since it was last read"
        print(f"{f}: {state}  sha256 {hashlib.sha256(text.encode()).hexdigest()[:12]}  {url}")
        if state.startswith("CHANGED"):
            print("".join("    " + d for d in difflib.unified_diff(before.splitlines(True), text.splitlines(True), "then", "now", n=1)))
    if not read:
        unread.append(f"{to}: not one of its rule files was found")
    places = [last] + ([Path(keep).expanduser()] if keep else [])
    for place in places:
        place.mkdir(parents=True, exist_ok=True)
        for f, text in read:
            (place / f.replace("/", "__")).write_text(text, encoding="utf-8")
        now = {f for f, _ in read}
        for f, _ in jobs:       # a copy here is what was read at this commit, or it is not here
            if f not in now and (f in gone or place != last):
                (place / f.replace("/", "__")).unlink(missing_ok=True)
        old = [f for f, _ in jobs if f not in now and (place / f.replace("/", "__")).is_file()]      # kept to compare with next time
        (place / "COMMIT").write_text("\n".join([commit, *(f"NOT READ {u}" for u in unread), *(f"OLDER COPY {f}" for f in old)]) + "\n", encoding="utf-8")
    print(f"\nread them here: {places[-1]}")
    return said_unread(unread)


# Who is already on it -------------------------------------------------------

def line(at, state, title, url):
    return f"{at[:10]} {state}: {' '.join(title.split())[:140]}  {url}"


# Each gives (how many, a line for each, why that is not all of them or None).

def counted(got, more):
    return f"{len(got)}{' or more' if more else ''}", f"only the first {len(got)} read: use narrower words" if more else None


def of_requests(repo, term, until):
    if repo.startswith(KDE):
        got, more = pages(lambda page: kde(repo, f"merge_requests?state=all&per_page={PAGE}&page={page}&search={urllib.parse.quote(term)}"
                                           + (f"&created_before={until}" if until else "")))
        count, part = counted(got, more)
        return count, [line(r["updated_at"], r["state"], r["title"], r["web_url"]) for r in got], part
    count, got, part = gh_search("issues", f"{term} repo:{repo}" + (f" created:<={until}" if until else ""))
    return count, [line(r["updated_at"], ("request " if "pull_request" in r else "issue ") +
                        ("merged" if (r.get("pull_request") or {}).get("merged_at") else r["state"]), r["title"], r["html_url"]) for r in got], part


def a_commit(c):
    return line(c["commit"]["committer"]["date"], "commit " + c["sha"][:9], c["commit"]["message"].splitlines()[0], c["html_url"])


def of_commits(repo, term, until):
    count, got, part = gh_search("commits", f"{term} repo:{repo}" + (f" committer-date:<={until}" if until else ""))
    return count, [a_commit(c) for c in got], part


def of_bugs(product, term, until):
    def ask(page):
        return json.loads(web("https://bugs.kde.org/rest/bug?" + urllib.parse.urlencode(
            {"product": product, "query_format": "advanced", "short_desc": term, "short_desc_type": "allwordssubstr", "limit": PAGE,
             "offset": (page - 1) * PAGE, "order": "bug_id", "include_fields": "id,summary,status,resolution,creation_time,last_change_time"})))["bugs"]
    got, more = pages(ask)
    count, part = counted(got, more)
    return count, [line(b["last_change_time"], f"bug {b['status']} {b.get('resolution', '')}".strip(), b["summary"], f"https://bugs.kde.org/{b['id']}")
                   for b in got if not until or b["creation_time"][:10] <= until], part


def of_file(repo, path, until):
    """What was last changed in it, whatever words its authors used. The newest are what is wanted: older ones are said to be there, not missed."""
    if repo.startswith(KDE):
        got = kde(repo, f"repository/commits?per_page={PAGE}&path={urllib.parse.quote(path)}" + (f"&until={until}T23:59:59Z" if until else ""))
        found = [line(c["committed_date"], "commit " + c["id"][:9], c["title"], c["web_url"]) for c in got]
    else:
        found = [a_commit(c) for c in gh(f"repos/{repo}/commits", path=path, per_page=PAGE, **({"until": f"{until}T23:59:59Z"} if until else {}))]
    if not found:
        raise Unread(f"no commit has touched {path}: is the name right?")
    return f"the newest {PAGE}, back to {found[-1][:10]}" if len(found) == PAGE else str(len(found)), found, None


def of_fork(repo):
    """Branches a maintainer has in their own copy: work that is not a request yet."""
    got, more = pages(lambda page: kde(repo, f"repository/branches?per_page={PAGE}&page={page}") if repo.startswith(KDE)
                      else gh(f"repos/{repo}/branches", per_page=PAGE, page=page))
    count, part = counted(got, more)
    return count, [", ".join(b["name"] for b in got)], part


def search(name, terms, files=(), until=None, keep=None):
    project = PROJECTS[name]
    to, asked = project["to"], []
    for repo in project["search"]:
        for term in terms:
            asked.append((f"{repo}, requests and issues, '{term}'", of_requests, (repo, term, until)))
            if not repo.startswith(KDE):
                asked.append((f"{repo}, commits, '{term}'", of_commits, (repo, term, until)))
    if project.get("bugs"):
        asked += [(f"bugs.kde.org, {project['bugs']}, '{term}'", of_bugs, (project["bugs"], term, until)) for term in terms]
    asked += [(f"{to}, last changes to {f}", of_file, (to, f, until)) for f in files]
    if not until:
        asked += [(f"{fork}, its branches", of_fork, (fork,)) for fork in project["forks"]]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        jobs = [(what, pool.submit(how, *given)) for what, how, given in asked]
    out, unread = [f"searched for {name}" + (f", what was there by {until} (states are today's)" if until else "")], []
    for what, job in jobs:
        try:
            count, found, part = job.result()
        except (Unread, KeyError, ValueError) as problem:
            unread.append(f"{what}: {problem}")
            continue
        out += [f"\n## {what}: {count}"] + found
        if part:
            unread.append(f"{what}: PART READ, {part}")
    if to.startswith(KDE):
        out.append("\nKDE's server does not search commits without signing in: --file, and git log --grep and -S in a fresh clone, look at those.")
    print("\n".join(out))
    if keep:
        Path(keep).expanduser().write_text("\n".join(out + ["", *(f"NOT READ {u}" for u in unread)]) + "\n", encoding="utf-8")
    return said_unread(unread)


def said_unread(unread):
    for u in unread:
        print(f"NOT READ, so nothing is known of it: {u}" if "PART READ" not in u else f"NOT ALL READ, so more may be there: {u}", file=sys.stderr)
    return 1 if unread else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    sub.add_parser("projects", help="the projects it knows")
    p = sub.add_parser("rules", help="their rules as they are now, and what changed since they were last read")
    p.add_argument("project", choices=PROJECTS)
    p.add_argument("--keep", metavar="DIR", help="a copy for this submission too")
    p = sub.add_parser("search", help="requests, issues, bugs and commits about the same thing")
    p.add_argument("project", choices=PROJECTS)
    p.add_argument("terms", nargs="+", help="each a symptom or a name in the code; every word of one must be there")
    p.add_argument("--file", action="append", default=[], help="a file the fault is in: its last changes, whatever they were called")
    p.add_argument("--until", metavar="YYYY-MM-DD", help="only what had been opened by then: for trying the agent on an old case")
    p.add_argument("--keep", metavar="FILE", help="write the answer there too")
    a = ap.parse_args()
    if a.do == "projects":
        for name, project in PROJECTS.items():
            print(f"{name}: {project['to']}; also searched: {', '.join(project['search'])}; our page: docs/development/{project['ours']}")
        return 0
    try:
        return rules(a.project, a.keep) if a.do == "rules" else search(a.project, a.terms, a.file, a.until, a.keep)
    except Unread as problem:
        return said_unread([str(problem)])


if __name__ == "__main__":
    sys.exit(main())
