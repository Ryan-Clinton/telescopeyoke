#!/usr/bin/env python3
"""The project's safety hooks for Claude Code: one rule each, all here.

    python3 .claude/hooks/guard.py RULE      the tool call's JSON on stdin

Claude Code runs this before a tool call (.claude/settings.json). Exit 0
lets the call through; exit 2 refuses it, and what is printed on stderr is
the reason Claude is given. Anything this cannot read, and any failure in
it, also exits 2: every rule fails closed, and .claude/settings.json sets
onFailure "block" as well, for the failures this script cannot catch (not
starting, a timeout). The rules (docs/skills-and-agents.md):

- motion-lock: nothing removes, moves, empties or replaces MOTION_LOCKED,
  by any path or pattern that would reach it, and no edit takes the code
  that reads it out.
- no-inline-hardware: no python -c, python -, or here-document that uses
  the mount, the focuser, the camera or the serial port: hardware only
  through the project's commands. An edit of a source file that holds such
  an import as text, or printing a module's value or source, is not use.
- no-motion: a subagent runs nothing policy.py calls hardware or external.
- no-self-kill: no pkill -f or pgrep -f, which match their own command line.
- no-secrets-out: nothing prints config.toml whole, its Telegram section,
  or a token from the environment.
- tracked-jobs: a project command left running in the background (run in
  the background, nohup, setsid, a trailing &) goes through ./ty bg,
  unless policy.py calls it read-only (docs/job-reporting-spec.md).
- lab-only: the bug hunter's shell and the bug checker's: one ./ty bughunt
  lab on a folder in cache/upstream-hunt/, its script in a quoted
  here-document, or one ./ty bughunt find there, its pattern in single
  quotes, and nothing else on the line. The script runs in a sealed
  box (scripts/bughunt.py), so no-motion does not read its words as commands.
- small-focus: no focus.py sweep (--motor, --sweep, --measure-step).
  --measure-backlash is allowed from 19 November 2026, on the person's go:
  sized for the NEMA 17, 8 half-steps at a time, 512 at most, within
  [focuser] travel. The far-focus search is allowed from 18 November
  2026: on the NEMA 17 its steps are a thirty-second of a turn, at most half a
  turn each way. On 23 October 2026 two --motor runs, each stopped part way,
  left the drawtube about an inch from the Sharpie line after the person
  had said it was a touch out; focusing is ./ty focus --auto, small steps
  whichever way the stars sharpen (docs/agents/setup-routine.md, step 4).
- procedure-first: focus.py, polaralign.py or shoot.py on the hardware only
  once its procedure (.claude/skills/NAME/SKILL.md) has been read since the
  session last lost its context. 7 December 2026: in a long session with
  three summaries, plain ./ty focus was started where the focus skill says
  ./ty focus --auto, and over the 8 days before, 12 of 16 sessions that ran
  focus.py had not read the focus skill (docs/nights/2026-12-07/focus-investigation.md).
- upstream-gate: nothing goes to another project (a push to it or to our
  public fork, a request, an issue, a comment, its form in the browser) but
  through ./ty offer, which checks it first. On where cache/offers/ is
  (docs/development/offering-upstream.md, with what it can't see).
- owner-only: no subagent records the owner's go, sends an offer, says what
  became of one, or marks a finding as the owner's choice.
- preparer-places: upstream-preparer reads docs/ and cache/upstream-hunt/, writes only
  there and never in a .git folder, and its shell runs ./ty upstream and the two
  things lab-only lets through. It reads strangers' pages, so nothing else is in reach.
"""
import ast
import datetime
import fnmatch
import json
import os
import re
import shlex
import sys
from pathlib import Path

PROJECT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
sys.path.insert(0, str(PROJECT / "scripts" if (PROJECT / "scripts" / "policy.py").is_file() else PROJECT))
import policy  # noqa: E402

LOCK = "MOTION_LOCKED"
UPSTREAM, HUNTING = "cache/upstream-hunt", "docs/agents/bug-hunting.md"    # what astro-bug-hunter may read
# The lock as a file in code (a quoted name, a path, mount's LOCK_FILE), not the word in a note.
LOCK_AS_FILE = re.compile(r"""['"/\\]""" + LOCK + "|" + LOCK + r"""['"]|LOCK_FILE""")
SHELL_TOOLS = ("Bash", "PowerShell")
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
HARDWARE_MODULES = ("mount", "direct", "focuser", "camera", "indi", "altair", "serial", "simulator")
READERS = {"cat", "ls", "stat", "test", "[", "head", "tail", "grep", "rg", "file", "wc", "less", "more",
           "git", "gc", "get-content", "get-item", "test-path", "dir", "type", "echo"}
CHANGERS = {"rm", "unlink", "mv", "cp", "ln", "truncate", "shred", "install", "dd", "tee", "touch", "chmod",
            "chattr", "del", "erase", "ren", "rename", "move", "copy", "rmdir", "remove-item", "ri", "move-item",
            "mi", "rename-item", "rni", "copy-item", "cpi", "set-content", "sc", "clear-content", "clc",
            "out-file", "new-item", "ni", "add-content", "ac", "set-itemproperty", "rsync", "find"}
SEPARATORS = (";", "&&", "||", "|", "&")
KEYWORDS = {"until", "while", "if", "then", "do", "else", "elif", "!", "time", "{", "("}
SETTINGS_FILE = re.compile(r"(^|[/@=])(config|rigs/[^/\s]+)\.toml$")    # an argument that is the settings file
WHOLE = {"cat", "less", "more", "bat", "head", "tail", "nl", "xxd", "od", "strings", "type", "gc", "get-content",
         "cp", "scp", "rsync", "curl", "base64", "tee", "copy", "copy-item", "vim", "vi", "nano", "view"}
SEARCHERS = {"grep", "egrep", "rg", "sed", "awk", "select-string", "sls", "findstr"}


class Refused(Exception):
    pass


def lock_path():
    return (PROJECT / LOCK).resolve()


def without_heredocs(command):
    """The line with each here-document's text taken out: what a command
    reads (a commit message, a script's source), not commands."""
    return re.sub(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?\n\s*\2\s*(\n|$)", r"<< HEREDOC\3\n", command, flags=re.S)


def tokens(command):
    """The command line's words and operators. A line the shell's rules
    cannot split (an unmatched quote) is split more loosely instead, so it
    is still checked, word by word, rather than waved through or refused
    for its quoting alone."""
    # A here-document's text is what a command reads, not commands: a commit
    # message or a script's source. Rules that care what it says (inline
    # code naming the lock, importing the mount) read the raw line instead.
    command = without_heredocs(command)
    command = command.replace("\\", "/").replace("\n", " ;\n")    # each line its own command
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|<>")
        lexer.whitespace_split = True
        return list(lexer)
    except ValueError:
        return [w.strip("'\"") for w in re.findall(r"[;&|<>]+|[^\s;&|<>]+", command)]


def parts(command):
    """The command line as a list of commands, each a list of words."""
    found, part = [], []
    for w in tokens(command):
        if w in SEPARATORS:
            found.append(part)
            part = []
        else:
            part.append(w)
    found.append(part)
    return [p for p in found if p]


def resolved(word, cwd):
    p = Path(os.path.expanduser(word))
    return (p if p.is_absolute() else Path(cwd) / p).resolve()


def reaches_lock(word, cwd, recursive=False):
    """Whether a path or pattern as written would name the lock, or hold it."""
    lock = lock_path()
    try:
        target = resolved(word, cwd)
    except (OSError, RuntimeError, ValueError):
        return True
    if target == lock:
        return True
    if any(c in word for c in "*?[") and target.parent == lock.parent and fnmatch.fnmatch(LOCK, target.name):
        return True
    return recursive and target in lock.parents    # rm -r of a folder that holds it


GIT_VALUED = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env",
              "--super-prefix", "--list-cmds", "--attr-source"}


def git_subcommand(words):
    """git's words from its subcommand on: its global options (git -C . clean
    -xfd, git -c x=y rm) come first and are skipped, so the subcommand is
    judged whatever goes before it."""
    words = list(words)
    while words and words[0].startswith("-"):
        option = words.pop(0)
        if option in GIT_VALUED and words:
            words.pop(0)
    return words


def motion_lock(payload):
    tool, data = payload.get("tool_name"), payload.get("tool_input") or {}
    cwd = payload.get("cwd") or str(PROJECT)
    if tool in EDIT_TOOLS:
        path = data.get("file_path") or data.get("notebook_path") or ""
        if path and resolved(path, cwd) == lock_path():
            raise Refused(f"{LOCK} is a person's to remove or change, never an agent's.")
        if path.endswith(".py"):
            before = Path(path).read_text(encoding="utf-8") if Path(path).exists() else ""
            if tool == "Write":
                after = data.get("content", "")
            else:
                edits = data.get("edits") or [data]
                after = before
                for e in edits:
                    after = after.replace(e.get("old_string", ""), e.get("new_string", ""), 1) \
                        if e.get("old_string") else after
            for marker in (LOCK, "LOCK_FILE"):
                if after.count(marker) < before.count(marker):
                    raise Refused(f"This edit takes {marker} out of {Path(path).name}: the motion lock's "
                                  f"checks are never removed by an agent. A person changes them by hand.")
        return
    if tool not in SHELL_TOOLS:
        return
    command = data.get("command", "")
    if GIT_CLEAN_X.search(command):
        raise Refused(f"git clean -x would delete {LOCK} with the other ignored files.")
    for words in parts(command):
        words = policy.unwrapped(words) or words     # env, nohup, timeout ... git: git decides
        name = Path(words[0]).name.lower()
        rest = words[1:]
        if name == "git":
            rest = git_subcommand(rest)
        if name == "git" and rest[:1] == ["clean"] and any("x" in w.lower() for w in rest if w.startswith("-")):
            raise Refused(f"git clean -x would delete {LOCK} with the other ignored files.")
        if name == "git" and rest[:1] in (["checkout"], ["restore"], ["stash"], ["rm"]) and \
                any(LOCK in w for w in rest):
            raise Refused(f"{LOCK} is a person's to remove, never an agent's.")
        if name in policy.LAUNCHERS or name in ("perl", "ruby", "node", "bash", "sh", "pwsh", "powershell"):
            if LOCK_AS_FILE.search(command):
                raise Refused(f"A command that runs code using {LOCK} as a file is refused: it is a person's "
                              "to change.")
        if name in CHANGERS:
            recursive = any(w.startswith("-") and ("r" in w.lower() or w in ("--recursive", "-Recurse"))
                            for w in rest)
            targets = [w for w in rest if not w.startswith("-")]
            if name in ("cp", "copy", "copy-item", "cpi", "install", "rsync") and targets:
                targets = targets[-1:]
            if name == "find":
                if any(w in ("-delete", "-exec", "-execdir", "-ok") for w in rest):
                    patterns = [rest[i + 1] for i, w in enumerate(rest[:-1]) if w in ("-name", "-iname")]
                    if any(LOCK in w for w in rest) or any(fnmatch.fnmatch(LOCK, p) for p in patterns) or \
                            (not patterns and reaches_lock(targets[0] if targets else ".", cwd, True)):
                        raise Refused(f"find with -delete or -exec here could reach {LOCK}.")
                continue
            for t in targets:
                if (t.startswith("of=") and reaches_lock(t[3:], cwd)) or reaches_lock(t, cwd, recursive):
                    raise Refused(f"{name} would remove or change {LOCK}: a person's to do, never an agent's.")
        elif name not in READERS and any(LOCK in w for w in words):
            raise Refused(f"Only reading {LOCK} is allowed to an agent.")
    # Redirection into it: > MOTION_LOCKED, >> MOTION_LOCKED
    words = tokens(command)
    for i, w in enumerate(words[:-1]):
        if set(w) <= set("<>&|0123456789") and ">" in w and reaches_lock(words[i + 1], cwd):
            raise Refused(f"Writing into {LOCK} is a person's to do, never an agent's.")


def runs_inline(command):
    """Whether Python is given its program on the line or its input."""
    # Python as the command run, not a file name ending in .py (cat >> x.py <<EOF is no script)
    run = r"(?:^|[\s;&|(])(?:[\w./-]*/)?(?:python3?|py)(?:\.exe)?(?=\s|$)"
    return re.search(run + r"[^;&|\n]*(\s-c\b|\s-\s|\s-$|<<|<\s*\S+\.py)", command, re.M) or \
        re.search(r"\|\s*(?:[\w./-]*/)?(?:python3?|py)(?:\.exe)?(\s+-\w+)*\s*(-\s*)?($|[;&|])", command, re.M)


def inline_sources(command):
    """Each inline program on the line, parsed. None when any of it cannot be picked out or is not Python as it
    stands (the shell may change it first), so the words on the line decide as before."""
    python = r"(?<![\w./-])(?:[\w./-]*/)?(?:python3?|py)(?:\.exe)?(?=\s)"
    here = re.compile(python + r"[^\n;&|]*?<<-?[ \t]*(['\"])(\w+)\1[^\n]*\n(.*?)\n[ \t]*\2[ \t]*(?=\n|\)|$)", re.S)
    found = [m[3] for m in here.finditer(command)]
    rest = here.sub(" HEREDOC ", command)
    short = re.compile(python + r"(?:\s+-[A-Za-z]+)*?\s+-c\s+(?:'([^'\n]*(?:\n[^']*)*)'|\"([^\"$`\\]*)\")(?=[\s;&|)]|$)")
    found += [m[1] if m[1] is not None else m[2] for m in short.finditer(rest)]
    rest = short.sub(" PROGRAM ", rest)
    if not found or runs_inline(rest):        # one that was not picked out
        return None
    try:
        return [ast.parse(s) for s in found]
    except (SyntaxError, ValueError):
        return None


def uses_hardware(tree):
    """Whether this program does anything with a hardware module but look at it. Its name inside a string (an edit
    of a source file) is not an import, and importing one, then printing a value of it or reading its source, opens
    nothing. Anything else of it (a call, another name for it, an import by its name as text) is use."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {(a.asname or a.name).split(".")[0] for a in node.names if a.name.split(".")[0] in HARDWARE_MODULES}
        elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] in HARDWARE_MODULES:
            return True
        elif isinstance(node, (ast.Name, ast.Attribute)) and \
                (node.id if isinstance(node, ast.Name) else node.attr) in ("__import__", "import_module", "exec", "eval", "run_module", "run_path", "modules"):
            return True
    looked = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and ast.unparse(node.func) in ("print", "inspect.getsource", "inspect.signature", "inspect.getfile"):
            for given in node.args:
                while isinstance(given, ast.Attribute):
                    given = given.value
                looked.add(id(given))
    return any(isinstance(node, ast.Name) and node.id in names and id(node) not in looked for node in ast.walk(tree))


def no_inline_hardware(payload):
    if payload.get("tool_name") not in SHELL_TOOLS:
        return
    command = payload.get("tool_input", {}).get("command", "")
    inline = runs_inline(command)
    sources = inline_sources(command) if inline else None
    if sources and not any(uses_hardware(s) for s in sources):
        return
    imports = re.search(r"\b(import|from)\s+(" + "|".join(HARDWARE_MODULES) + r")\b|"
                        r"(__import__|import_module)\(\s*['\"](" + "|".join(HARDWARE_MODULES) + r")['\"]", command)
    if inline and imports:
        raise Refused("Hardware only through the project's commands (CLAUDE.md: no one-off scripts for the "
                      "mount, focuser or camera). Use or write a command, with its test.")


# One lab run and nothing round it. The word is quoted, so the shell outside
# expands nothing in the script.
LAB = re.compile(r"\./ty bughunt lab (?P<tree>" + re.escape(UPSTREAM) + r"/[\w./-]+)(?P<rest>( --[a-z-]+ ([\w.-]+|\"[\w ,.:;?()/'-]*\"))*)"
                 r" <<'(?P<word>[A-Z_]+)'\n(?P<script>.*?)\n(?P=word)\s*", re.S)


FIND = re.compile(r"\./ty bughunt find (?P<tree>" + re.escape(UPSTREAM) + r"/[\w./-]+)( --names)? '[^'\n]+'\s*")


def lab_search(command):
    """Whether the whole command is one search of a hunt's folder: in single quotes the shell reads nothing."""
    m = FIND.fullmatch(command.strip())
    return bool(m) and ".." not in m["tree"]


def lab_run(command):
    """Whether the whole command is one run in the sealed lab."""
    m = LAB.fullmatch(command.strip())
    return bool(m) and ".." not in m["tree"] and m["word"] not in m["script"].split("\n")


def lab_only(payload):
    if payload.get("tool_name") not in SHELL_TOOLS:
        return
    data = payload.get("tool_input") or {}
    command = data.get("command", "")
    if data.get("run_in_background") or not (lab_run(command) or lab_search(command)):
        raise Refused(f"This agent's shell runs two things: ./ty bughunt find {UPSTREAM}/FOLDER 'PATTERN' (--names before the "
                      f"pattern for file names), and ./ty bughunt lab {UPSTREAM}/FOLDER --why \"the question\" <<'END', "
                      f"the script, END on its own line. Not in the background, nothing before or after it.")


def no_motion(payload):
    if not payload.get("agent_id") or payload.get("tool_name") not in SHELL_TOOLS:
        return
    if lab_run(payload.get("tool_input", {}).get("command", "")):
        return          # its script's words are not commands of this computer
    kind = policy.classify_text(payload.get("tool_input", {}).get("command", ""))
    if kind in ("hardware", "external"):
        raise Refused(f"A subagent never starts a physical action or reaches outside ({kind}): "
                      f"say what should be run, and the main session runs it.")


def no_self_kill(payload):
    if payload.get("tool_name") not in SHELL_TOOLS:
        return
    for words in parts(payload.get("tool_input", {}).get("command", "")):
        # where it is the command run: first, or after until, while, !, sudo...
        at = [i for i, w in enumerate(words) if Path(w).name in ("pkill", "pgrep") and
              all(v in KEYWORDS or Path(v).name in policy.LAUNCHERS or v.startswith("-") for v in words[:i])]
        if any(any(w.startswith("-") and not w.startswith("--") and "f" in w for w in words[i + 1:]) for i in at):
            raise Refused("pkill -f and pgrep -f match their own command line: wait on the PID (kill -0 PID).")


# A search of the settings file is allowed only for a setting by its name
# (^latitude, focal_length_mm\s*=): never a pattern that matches anything.
ONE_SETTING = re.compile(r"\^?[A-Za-z_]\w*(\\s\*)?=?")
# git clean -x anywhere in a line, however it is started (env, nohup, sh -c "..."):
# it deletes the ignored files, the motion lock among them.
GIT_CLEAN_X = re.compile(r"\bgit\b[^;&|\n]*\bclean\b[^;&|\n]*\s-[A-Za-z]*[xX]")


def no_secrets_out(payload):
    tool, data = payload.get("tool_name"), payload.get("tool_input") or {}
    if tool == "Read":
        if Path(data.get("file_path", "")).name == "config.toml" or \
                re.search(r"rigs/[^/]+\.toml$", data.get("file_path", "").replace("\\", "/")):
            raise Refused("config.toml holds the Telegram bot's token: read the setting you need with a command "
                          "that prints only that (config.py, ./ty doctor), never the whole file.")
        return
    if tool == "Grep":
        # A search of the settings file is a read of it: only the one setting
        # asked for, never the token, never every line.
        where = [str(data.get(k) or "") for k in ("path", "glob")]
        pattern = str(data.get("pattern", ""))
        if any(SETTINGS_FILE.search(w) or w.endswith("*.toml") for w in where) and \
                (re.search(r"telegram|token|chat|bot", pattern, re.I) or not ONE_SETTING.fullmatch(pattern)):
            raise Refused("That search would show config.toml's Telegram token or the whole file: search for the "
                          "one setting needed, e.g. ^latitude.")
        return
    if tool not in SHELL_TOOLS:
        return
    command = data.get("command", "")
    if re.search(r"TELEGRAM_TOKEN|\bprintenv\b|^\s*env\s*$|\bset\s*$|Get-ChildItem\s+env:|\bls\s+env:", command,
                 re.I):
        raise Refused("That would print the environment or the Telegram token.")
    refusal = ("That would show config.toml's Telegram token. Ask for the one setting needed, "
               "e.g. grep -n '^latitude' config.toml.")
    for words in parts(command):
        bare = policy.unwrapped(words) or words
        name = Path(bare[0]).name.lower()
        files = [w for w in bare[1:] if SETTINGS_FILE.search(w)]
        if files and name in WHOLE:
            raise Refused(refusal)
        if files and name in SEARCHERS and any(re.search(r"telegram|token|chat", w, re.I)
                                               for w in bare[1:] if w not in files):
            raise Refused(refusal)
    # Code run inline that opens the file: python3 -c "print(open('config.toml').read())"
    # An append-only open ('a'; not 'a+', which reads) writes without showing
    # anything and passes (8 December 2026, the owner: adding a key failed on it).
    for found in re.finditer(r"(open|Path|read_text|load)\s*\(\s*['\"][^'\"]*(config|rigs/[^'\"/]+)\.toml['\"]"
                             r"(\s*,\s*['\"]a['\"]\s*\))?", command):
        if not (found.group(1) == "open" and found.group(3)):
            raise Refused(refusal)


# argparse takes any unambiguous start of an option: --mot is --motor, --fin is --find.
FOCUS_SWEEP = re.compile(r"(?<![\w-])--(mo|sw|measure-s)[\w-]*")


def small_focus(payload):
    """Read as text, a piece at a time between ; & | and line ends, so the
    command is caught however it is started: inside bash -c '...', after if,
    do or {, behind X=1 or ty --rig NAME. Small moves added up in a loop are
    not caught: the hard limit for that is focus.py's own."""
    if payload.get("tool_name") not in SHELL_TOOLS:
        return
    command = payload.get("tool_input", {}).get("command", "").replace("\\", "/")
    command = re.sub(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\s*\2\s*(\n|$)", "\n", command, flags=re.S)
    for piece in re.split(r"[;&|\n]", command):
        if "--dry-run" in piece:
            continue
        if re.search(r"(^|[\s/'\"(])(focus\.py|-m\s+focus|ty(\.cmd)?\s(.*\s)?focus)(?![\w.-])", piece):
            sweep = FOCUS_SWEEP.search(piece)
            if sweep:
                raise Refused(f"focus.py {sweep.group(0)} is refused: on 23 October 2026 the sweep moved the "
                              "drawtube about an inch from the Sharpie line. Focus with ./ty focus --auto: "
                              "small steps whichever way the stars sharpen.")


# The two below are for agents only, set in their own frontmatter
# (.claude/agents/), and are allowlists: what is not named is refused.
LOOKERS = {"ls", "cat", "head", "tail", "wc", "grep", "rg", "stat", "file", "pwd", "echo", "sort", "uniq", "cut",
           "jq", "find", "diff", "tr", "column", "nl"}
GIT_LOOKS = {"log", "diff", "show", "status", "blame", "ls-files", "rev-parse", "describe"}


def inside_project(word, cwd):
    try:
        target = resolved(word, cwd)
    except (OSError, RuntimeError, ValueError):
        return False
    return target == PROJECT.resolve() or PROJECT.resolve() in target.parents


def read_only_bash(payload):
    """An agent's shell: project commands policy.py calls read_only, and a
    short list of ways to look at files inside the checkout. Nothing else."""
    if payload.get("tool_name") not in SHELL_TOOLS:
        return
    cwd = payload.get("cwd") or str(PROJECT)
    command = payload.get("tool_input", {}).get("command", "")
    if any(m in command for m in ("$(", "`", "<(", ">(")):
        raise Refused("An agent's shell runs no command inside another.")
    words = tokens(command)
    if any(">" in w and set(w) <= set("<>&|0123456789") for w in words):
        raise Refused("An agent's shell writes no file.")
    for part in parts(command):
        name = Path(part[0]).name.lower()
        if policy.script_of(part[0]) or name in ("ty", "ty.cmd") or Path(part[0]).name in policy.LAUNCHERS:
            if policy.classify(part) != "read_only":
                raise Refused(f"{' '.join(part[:3])} is {policy.classify(part)}: an agent only looks.")
            continue
        if name == "git":
            if len(part) < 2 or part[1] not in GIT_LOOKS:
                raise Refused(f"git {part[1] if len(part) > 1 else ''} changes things: an agent only looks.")
            continue
        if name not in LOOKERS:
            raise Refused(f"{name} is not on an agent's list of ways to look.")
        if name == "find" and any(w in ("-delete", "-exec", "-execdir", "-ok", "-fprint") for w in part):
            raise Refused("find here may only look.")
        for w in part[1:]:
            if not w.startswith("-") and ("/" in w or Path(cwd, w).exists()) and not inside_project(w, cwd):
                raise Refused(f"{w} is outside the checkout.")
            if SETTINGS_FILE.search(w):
                raise Refused("config.toml holds the Telegram token: not for an agent to read.")


BACKGROUND = re.compile(r"(^|[^&>|])&\s*($|[;\n)])|\b(nohup|setsid|disown)\b")


def tracked_jobs(payload):
    """A project command left running in the background goes through
    ./ty bg, so its output is written as it comes, its progress and ending
    are kept, and what follows it can be queued (docs/job-reporting-spec.md).
    24 November 2026: a dark test started with its log redirected held its
    output back for 30 minutes, and its end was noticed four hours late."""
    if payload.get("tool_name") not in SHELL_TOOLS:
        return
    data = payload.get("tool_input") or {}
    command = without_heredocs(data.get("command", ""))
    if not (data.get("run_in_background") or BACKGROUND.search(command)):
        return
    try:
        commands = policy.parts_of(command)
    except ValueError:
        if any(name in command for name in [*policy.COMMANDS, "ty "]):
            raise Refused("A background line that cannot be read, naming a project command: "
                          "start it with ./ty bg NAME -- COMMAND.")
        return
    for words in commands:
        bare = policy.unwrapped(words)
        script = policy.script_of(bare[0]) if bare else None
        if script not in policy.COMMANDS and script != "ty":
            continue
        rest = bare[1:]
        if (script == "ty" and rest[:1] in (["bg"], ["jobs"])) or script == "jobs.py":
            continue
        if script in ("mount.py", "ty") and "stop" in rest[:2]:
            continue
        if policy.classify(words) == "read_only":
            continue
        raise Refused(f"{' '.join(bare[:3])} in the background: start it with ./ty bg NAME -- COMMAND "
                      f"(--after JOB to queue it), so its progress is kept and ./ty jobs can say how it goes.")


def unfiltered_hardware_output(payload):
    """A command that drives the hardware (or dry-runs a move) shows its
    output whole and as it comes: never piped into grep, head, tail, sed,
    awk or anything else but tee (and nothing after the tee), never sent to
    a file or /dev/null, and a dry run never piped at all, so its failure
    stops what follows it. Inside bash -c, after VAR=value, in ( ) or { }.
    3 December 2026: `./ty mount goto M31 2>&1 | grep -v ... | tail -2`
    held every line back while the owner stood outside waiting, after being
    told not to several times. ./ty bg keeps its own log and is exempt."""
    if payload.get("tool_name") not in SHELL_TOOLS:
        return
    check_output_line(payload.get("tool_input", {}).get("command", ""))


def hardware_words(words):
    """The command's name if these words run a project command classed
    hardware (a move's dry run counts), else None."""
    words = [w for w in words if w and not re.fullmatch(r"\w+=.*", w)]   # VAR=value before it
    bare = policy.unwrapped([w for w in words if w != "--dry-run"])
    script = policy.script_of(bare[0]) if bare else None
    if script not in policy.COMMANDS and script != "ty":
        return None
    if script in ("ty", "jobs.py") and bare[1:2] in (["bg"], ["jobs"]):
        return None
    if policy.classify(bare) != "hardware":
        return None
    return " ".join(bare[:2]) + (" --dry-run" if "--dry-run" in words else "")


def check_output_line(command):
    raw = tokens(command)
    depth, inside = 0, []     # how deep in ( ) or { } each word is: a group's output is piped as one
    for w in raw:
        depth += w.count("(") + w.count("{") - w.count(")") - w.count("}")
        inside.append(depth)
    words = ["|" if w == "|&" else w.strip("(){}") for w in raw]
    for k, w in enumerate(words[:-2]):
        if w in ("bash", "sh") and words[k + 1] == "-c":
            check_output_line(words[k + 2])
    held = None          # the hardware command whose output this statement carries
    part = []
    for i, w in enumerate(words + [";"]):
        if w not in SEPARATORS:
            part.append(w)
            continue
        name = hardware_words(part)
        if name:
            held = name
        if held:      # the hardware command, the tee after it, or the group round it
            for k, x in enumerate(part):
                target = part[k + 1] if k + 1 < len(part) else ""
                if ">" in x and not (x == ">&" and target in ("1", "2")):
                    raise Refused(f"{held}'s output redirected ({x} {target}): a hardware command's "
                                  f"output is shown whole and live; ./ty bg NAME -- COMMAND keeps a log.")
        if w == "|" and held:
            after = words[i + 1] if i + 1 < len(words) else ""
            if held.endswith("--dry-run") or after.rsplit("/", 1)[-1] != "tee" or \
                    not name and part[:1] == ["tee"]:
                raise Refused(f"{held}'s output piped into {after or 'something'}: a hardware command's "
                              f"output is shown whole and live, and a dry run is never piped (its failure "
                              f"must stop what follows). Run it unpiped; 2>&1 is fine, | tee FILE last.")
        elif w in (";", "&&", "||", "&") and (inside[i] if i < len(inside) else 0) == 0:
            held = None
        part = []

def docs_only(payload):
    """docs-keeper's pen: docs/, README.md and CHANGELOG.md, nothing else."""
    if payload.get("tool_name") not in EDIT_TOOLS:
        return
    data = payload.get("tool_input") or {}
    target = resolved(data.get("file_path") or data.get("notebook_path") or "", payload.get("cwd") or str(PROJECT))
    root = PROJECT.resolve()
    if not (root / "docs" in target.parents or target in (root / "README.md", root / "CHANGELOG.md")):
        raise Refused(f"docs-keeper edits docs/, README.md and CHANGELOG.md only, not {target.name}.")


def upstream_only(payload):
    """astro-bug-hunter's eyes: the upstream source under cache/upstream-hunt/
    and its own reference page. It reads strangers' code, and its report may
    be published, so config.toml, logs and other projects are out of reach."""
    tool = payload.get("tool_name")
    if tool not in ("Read", "Grep", "Glob"):
        return
    target, root = looked_at(payload), PROJECT.resolve()
    if not (target == root / UPSTREAM or root / UPSTREAM in target.parents or target == root / HUNTING):
        raise Refused(f"this agent reads {UPSTREAM}/ and {HUNTING} only: name a path inside them.")


def looked_at(payload):
    """Where a Read, Grep or Glob would look."""
    tool, data = payload.get("tool_name"), payload.get("tool_input") or {}
    cwd = payload.get("cwd") or str(PROJECT)
    asked = data.get("file_path") if tool == "Read" else data.get("path") or cwd
    if tool == "Glob":      # its pattern may itself be a path
        pattern = data.get("pattern") or ""
        if ".." in pattern or "{" in pattern.split("/")[0]:
            raise Refused("a Glob pattern here has no .. and does not start with a { }.")
        if pattern.startswith(("/", "~")):
            asked = re.split(r"[*?\[{]", pattern)[0]
    return resolved(asked or "", cwd)


# The command, and the procedure that says how to run it. Not for a dry
# run, --help, or polaralign's --where, which only say.
RUN = r"(^|[\s'\"(])(\./(\S*/)?|python3?\s+(\S*/)?)"   # ./x.py, ./scripts/x.py, python3 dir/x.py
PROCEDURES = (("focus", re.compile(RUN + r"focus\.py(?![\w.-])|(^|[\s/])ty(\.cmd)?\s(.*\s)?focus(?![\w.-])")),
              ("polar-align", re.compile(RUN + r"polaralign\.py(?![\w.-])|(^|[\s/])ty(\.cmd)?\s(.*\s)?polaralign(?![\w.-])|ekosmount(\.py)?\s+bolts(?!.*--sim)")),
              ("imaging-run", re.compile(RUN + r"shoot\.py(?![\w.-])|(^|[\s/])ty(\.cmd)?\s(.*\s)?shoot(?![\w.-])")),
              # settime is the outdoor setup's first command to the mount: the
              # setup procedure (rain watch first) is read before it (17
              # December 2026: setup was run from memory in 18 of 22 nights).
              ("nightly-setup", re.compile(RUN + r"mount\.py\s+settime\b|(^|[\s/])ty(\.cmd)?\s(.*\s)?mount\s+settime\b")))
ONLY_SAYS = re.compile(r"--(dry-run|help|where)\b|(^|\s)-h(\s|$)|TY_DEMO=1|--demo\b|schedule\.py")


def procedure_read(transcript, skill):
    """Whether this session has read SKILL's procedure since its last
    summary (a summary drops what was read before it). True when there is
    no transcript to look in: another agent, or a test."""
    try:
        text = Path(transcript).read_text(encoding="utf-8", errors="replace")
    except (OSError, TypeError):
        return True
    since = text[text.rfind('"subtype":"compact_boundary"') + 1:]
    # Read, not mentioned: the Skill tool, the Read tool on the file, or the
    # shell printing it whole; never a path in a message (this rule's own
    # refusal names it).
    path = re.escape(f"skills/{skill}/SKILL.md")
    return bool(re.search(rf'"skill":"{re.escape(skill)}"|<command-name>/{re.escape(skill)}</command-name>'
                          rf'|"file_path":"[^"]*{path}"|"command":"(?:[^"\\]|\\.)*?\b(cat|less|sed -n \S+) \S*{path}', since))


# `ty onboard` and `ty jobs` drive nothing, and carry the person's own words ("the wire to the focus knob", 31 December 2026).
KEEPS_WORDS = re.compile(r"""(?:^|[\s/"'(])ty(?:\.cmd)?\s+(?:onboard|jobs)\b(?:[^;&|\n"'`$()]|"[^"$`\\]*"|'[^']*')*""")
A_COMMAND = re.compile(r"\bty(\.cmd)?\s|\.py\b")


def without_kept_words(command):
    """The line with the words those two are given to keep taken out. Only whole quoted text of theirs, never text that
    names a command itself or that the shell would run something in: that is judged as before."""
    def blank(quoted):
        return quoted[0] if A_COMMAND.search(quoted[0]) else quoted[0][0] * 2
    return KEEPS_WORDS.sub(lambda m: re.sub(r"\"[^\"]*\"|'[^']*'", blank, m[0]), command)


def procedure_first(payload):
    if payload.get("tool_name") not in SHELL_TOOLS:
        return
    command = without_kept_words(without_heredocs(payload.get("tool_input", {}).get("command", "")))
    for piece in re.split(r"[;&|\n]", command):
        if ONLY_SAYS.search(piece):
            continue
        for skill, runs in PROCEDURES:
            if runs.search(piece) and not procedure_read(payload.get("transcript_path"), skill):
                raise Refused(f"read .claude/skills/{skill}/SKILL.md first (the Skill tool, {skill}): it says "
                              f"which command and which checks, and this session has not read it since it last "
                              f"lost its context. Then run this again.")


CHROME = "mcp__claude-in-chrome__"


def upstream_gate(payload):
    tool, data = payload.get("tool_name") or "", payload.get("tool_input") or {}
    book = PROJECT / "cache" / "offers"
    if not (book.is_symlink() or book.exists()):
        return
    if tool in SHELL_TOOLS:
        command = data.get("command", "")
        if not re.search(r"\bgh\b|\bpush\b|\b(curl|wget)\b", command):
            return
        mine = json.loads((book / "owner.json").read_text(encoding="utf-8"))["mine"]
        for what, to in policy.abroad(command, payload.get("cwd") or str(PROJECT), mine):
            raise Refused(f"{what} reaches {to}, another project (or our public fork of one): it goes through "
                          f"./ty offer send NAME -- COMMAND, which checks the evidence and the owner's go first "
                          f"(docs/development/offering-upstream.md).")
    elif tool.startswith(CHROME):
        pages = policy.COMPOSER.findall(json.dumps(data))
        if not pages:
            return
        mine = [m.lower() for m in json.loads((book / "owner.json").read_text(encoding="utf-8"))["mine"]]
        now = datetime.datetime.now(datetime.timezone.utc)
        offers = [json.loads(p.read_text(encoding="utf-8")) for p in book.glob("*.json") if p.name != "owner.json"]
        opened = {o["to"].split("/")[-1].lower() for o in offers if o.get("open") and datetime.datetime.fromisoformat(o["open"]) > now}
        for host, who, name in pages:
            if not (host == "github.com" and who.lower() in mine) and name.lower() not in opened:
                raise Refused(f"that is {who}/{name}'s form for sending something: ./ty offer send NAME --browser first, "
                              f"which checks the evidence and the owner's go (docs/development/offering-upstream.md).")


def owner_only(payload):
    if not payload.get("agent_id") or payload.get("tool_name") not in SHELL_TOOLS:
        return
    for words in parts(without_heredocs((payload.get("tool_input") or {}).get("command", ""))):
        names = [Path(w).name.removesuffix(".py") for w in words]
        for i, name in enumerate(names):
            after = words[i + 1:]
            if name == "offer" and after[:1] and after[0] in ("go", "send", "outcome") or \
                    name == "bughunt" and "mark" in after and ("owner" in after or "--by=owner" in after):
                raise Refused("the owner's go, the sending and the owner's choices are never a subagent's to record: "
                              "say in the report what is ready, and the main session asks them.")


def in_a_submission(path, cwd):
    """Whether the preparer may write there: inside cache/upstream-hunt/, and never in a .git folder."""
    target, root = resolved(path or "", cwd), PROJECT.resolve()
    return root / UPSTREAM in target.parents and ".git" not in target.relative_to(root).parts


def upstream_look(command, cwd):
    """One ./ty upstream with plain words, and what it keeps kept in the submission's folder."""
    if re.search(r"[;&|<>$`\n\\]", command):
        return False
    try:
        words = shlex.split(command)
    except ValueError:
        return False
    if words[:2] != ["./ty", "upstream"] or words[2:3] not in (["projects"], ["rules"], ["search"]):
        return False
    for i, w in enumerate(words[3:], 3):
        if w.startswith("-") and w not in ("--keep", "--file", "--until"):
            return False
        if w == "--keep" and not in_a_submission((words[i + 1:] or [""])[0], cwd):
            return False
    return True


def preparer_places(payload):
    tool, data = payload.get("tool_name"), payload.get("tool_input") or {}
    cwd, root = payload.get("cwd") or str(PROJECT), PROJECT.resolve()
    if tool in EDIT_TOOLS:
        if not in_a_submission(data.get("file_path") or data.get("notebook_path"), cwd):
            raise Refused(f"upstream-preparer writes in {UPSTREAM}/ only, and not in a .git folder. A change to this project goes in its report.")
    elif tool in ("Read", "Grep", "Glob"):
        target = looked_at(payload)
        if not any(target == place or place in target.parents for place in (root / UPSTREAM, root / "docs")):
            raise Refused(f"upstream-preparer reads {UPSTREAM}/ and docs/ only: name a path inside them. What else it needs, the main session puts in its folder.")
    elif tool in SHELL_TOOLS:
        command = data.get("command", "").strip()
        if data.get("run_in_background") or not (lab_run(command) or lab_search(command) or upstream_look(command, cwd)):
            raise Refused(f"upstream-preparer's shell runs three things, each alone on its line: ./ty upstream projects|rules|search (--keep inside {UPSTREAM}/, not in a .git folder), "
                          f"./ty bughunt find {UPSTREAM}/FOLDER 'PATTERN', and ./ty bughunt lab {UPSTREAM}/FOLDER --why \"the question\" <<'END', the script, END. "
                          f"Anything else goes in the report for the main session.")


RULES = {"motion-lock": motion_lock, "no-inline-hardware": no_inline_hardware, "no-motion": no_motion,
         "no-self-kill": no_self_kill, "no-secrets-out": no_secrets_out, "small-focus": small_focus,
         "read-only-bash": read_only_bash, "docs-only": docs_only, "upstream-only": upstream_only, "lab-only": lab_only,
         "tracked-jobs": tracked_jobs,
         "unfiltered-hardware-output": unfiltered_hardware_output, "procedure-first": procedure_first,
         "upstream-gate": upstream_gate, "owner-only": owner_only, "preparer-places": preparer_places}
AGENT_RULES = {"preparer-places", "read-only-bash", "docs-only", "upstream-only", "lab-only"}


EVERY_SESSION = ("motion-lock", "no-inline-hardware", "no-motion", "no-self-kill", "no-secrets-out", "small-focus",
                 "tracked-jobs", "unfiltered-hardware-output", "procedure-first", "upstream-gate", "owner-only")


def check(rule, payload):
    """None if the call may go ahead, else the reason it may not. "all" is
    every rule for every session in one hook, so one quiet check runs before
    each tool call rather than five."""
    try:
        for name in (EVERY_SESSION if rule == "all" else (rule,)):
            RULES[name](payload)
    except Refused as refusal:
        return str(refusal)
    return None


def main():
    try:
        rule = sys.argv[1]
        if rule not in RULES and rule != "all":
            raise KeyError(rule)
        payload = json.loads(sys.stdin.read())
        reason = check(rule, payload)
    except Exception as problem:   # fail closed: anything not understood is refused
        print(f"telescopeyoke's {(sys.argv[1:2] or ['guard'])[0]} hook could not check this "
              f"({type(problem).__name__}: {problem}), so it is refused.", file=sys.stderr)
        return 2
    if reason:
        print(f"telescopeyoke ({rule}): {reason}", file=sys.stderr)
        try:   # into the decision record; the refusal stands whether or not it is written
            import agentlog
            if not os.environ.get("PYTEST_CURRENT_TEST"):
                agentlog.write(agentlog.refusal(rule, payload, reason))
        except Exception:
            pass
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
