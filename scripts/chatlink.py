#!/usr/bin/env python3
"""Ask about this telescope from an ordinary Claude or ChatGPT chat.

    ./ty chatlink join         give this telescope a key of its own at the public relay (or another: join URL) and stay connected
    ./ty chatlink on URL       join a relay with a key its keeper gave you (it asks for it) and stay connected, from boot
    ./ty chatlink code         a one-time code: what connects a chat to this telescope
    ./ty chatlink status       whether it is on, and which chats are connected
    ./ty chatlink log          what has been asked from outside, newest last
    ./ty chatlink revoke       end every chat's connection at once (or one: revoke ID)
    ./ty chatlink permit local the MCP server on this computer (./ty mcp) may too, for an assistant here with no shell of its own
    ./ty chatlink permit ID    that chat may also run nights and use the telescope (chattools.py), once it is armed (./ty nightorder arm)
    ./ty chatlink forbid ID    it only reads again
    ./ty chatlink off          stop, and stay off
    ./ty chatlink newkey       a new key for this telescope; the old one is no good from then on
    ./ty chatlink delete       take this telescope off the relay, with everything kept of it there and the log here

Off until someone turns it on. This computer dials out to the relay
(relay.py) and asks for questions; nothing listens here, and no port is
opened. Each question is answered by mcp_server.handle(), the same code a
program on this computer reaches.

A chat only reads until it is permitted here, at the telescope's own computer; then it may run a night (nightorder.py) and use the
telescope, while that is armed. Both are decided here, never by the chat or the relay:
READS names every tool that may be used from outside, so one added to the
MCP server later is refused until it is named; chattools.py says of each of its own how far it reaches; and in this process
Mount.may_move refuses, whatever calls it: a move is always a command of its own, with its own checks.

Nothing the telescope does waits for it. It is a process of its own, last
in line for the processor: with the internet gone it tries again, and the
night goes on.
"""
import argparse
import contextlib
import getpass
import hashlib
import json
import os
import secrets
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

import config
import host
import interface
import records

READS = {"get_agent_context", "get_capabilities", "get_status", "get_night_plan", "list_targets", "get_target",
         "get_current_session", "get_observing_state", "get_sky_now", "get_guiding", "simulate_goto"}
BEGAN = time.time()
PERMITTED = config.DATA / "cache" / "chatlink-permitted.json"
DONE = config.DATA / "cache" / "chatlink-done.json"
METHODS = {"initialize", "tools/list", "tools/call", "resources/list", "resources/read"}
KEPT = Path.home() / ".config" / "telescopeyoke" / f"chatlink{'-' + config.RIG if config.RIG else ''}.json"
LOG = config.DATA / "cache" / "chatlink.jsonl"
LOG_MOST = 2_000_000                # bytes: then the older half goes
SERVICE = f"ty-chatlink{'-' + config.RIG if config.RIG else ''}.service"
LETTERS = "ABCDEFGHJKMNPQRSTVWXYZ23456789"      # none that look alike
AGAIN_S = (2, 5, 15, 60)
PUBLIC_RELAY = "https://relay.ryanclinton.uk"
LINES = 3                           # questions answered at once: a chat asks several together
# These share the night's report, half a minute to make: one at a time, so it is made once. The rest pass them.
SLOW = {"get_agent_context", "get_night_plan", "list_targets", "get_target", "get_observing_state", "get_capabilities"}
RUN = secrets.token_hex(8)          # this process, to the relay: what an earlier one was given is asked again
_report, _log = threading.Lock(), threading.Lock()
AGAIN = ("This was asked for once already and the telescope's computer restarted part way: it may or may not have been done. It has not been done "
         "again. The telescope's state and tasks say which.")
TOO_BIG = 145_000                   # characters: Claude takes about 150,000
LONG = {"content": [{"type": "text", "text": "The answer is too long for a chat. Ask for less (a smaller limit, or no frames)."}], "isError": True}

HANDS = ("You help a person run their telescope. Call get_agent_context first, then get_procedure for the job in hand and follow it. "
         "What they ask for you do at once with the tools here; a question is answered, not taken as a request. Tools that use the camera "
         "or the mount need the telescope armed at its own computer. More than one thing to do tonight is a plan (prepare_night, then "
         "start_night): it goes on, and parks, when this chat is closed or asleep, which you watching it would not. A plan tries a failed step again by itself: while it runs, "
         "read it and say how it goes, and never pause, stop or change it for a fault of its own. A paused plan does nothing until resumed: never leave one "
         "paused without telling the person so. The night's GO or NO-GO and its disk figure are for a whole long night: for something short go by the sky now, "
         "say the doubt in a line, and do what was asked. What the readiness check finds missing (the rain watch, the clock, focus not checked, where the kit is) "
         "is no reason to ask first, or to start anything they did not ask for: a tool that cannot go ahead says so itself. A long job answers with a task. One of minutes: stay with it, reading get_task until it ends, telling the person each "
         "step and figure as it comes in a short line and showing its picture at the end. One of hours: say it has started and when it should end, and let go. Record only what the person has said. If they say "
         "park it, call park_now before anything else.")
REMOTE = (" You are reached from a chat over the internet, with no shell: commands named in an answer (./ty ...) are for "
          "the person to type on the telescope's computer, never for you to offer to run. Every live reading has a state: "
          "say when one is stale or unavailable, give its age, and never tell a stale reading or a forecast as the sky now. "
          "Times ending in Z are UTC. If the telescope's computer is not connected, say so and nothing more about its state.")


def settings():
    return records.read(KEPT, None)


def joined():
    kept = settings()
    if not kept:
        raise interface.Refusal("INVALID_REQUEST", "This telescope has not joined a relay: ./ty chatlink on URL")
    return kept


def ask(kept, what, body=None, timeout=20):
    """One request to the relay with this rig's key: its answer, or None when there is nothing."""
    request = urllib.request.Request(f"{kept['url']}/rig/{what}", json.dumps(body or {}).encode(), method="POST", headers={
        "Authorization": f"Bearer {kept['key']}", "Content-Type": "application/json", "User-Agent": "telescopeyoke-chatlink"})
    with urllib.request.urlopen(request, timeout=timeout) as got:
        raw = got.read()
    return json.loads(raw) if raw else None


def told(kept, what, body=None):
    """ask() for a person's command: a failure in words."""
    try:
        return ask(kept, what, body)
    except urllib.error.HTTPError as problem:
        why = "it does not know this rig's key" if problem.code == 401 else f"it answered {problem.code}"
        raise interface.Refusal("REMOTE_FAILED", f"The relay at {kept['url']} refused: {why}.") from None
    except OSError as problem:
        raise interface.Refusal("REMOTE_FAILED", f"The relay at {kept['url']} could not be reached ({problem}).") from None


def note(row):
    """What was asked from outside, kept on this computer. Failing to keep it never loses the answer."""
    try:
        with _log:
            LOG.parent.mkdir(parents=True, exist_ok=True)
            if LOG.exists() and LOG.stat().st_size > LOG_MOST:
                lines = LOG.read_text(encoding="utf-8").splitlines(keepends=True)
                LOG.write_text("".join(lines[len(lines) // 2:]), encoding="utf-8")
            with LOG.open("a", encoding="utf-8") as log:
                log.write(json.dumps(row) + "\n")
    except OSError as problem:
        print(f"chatlink: the request was not logged ({problem})", file=sys.stderr, flush=True)


def hands_off():
    """In this process nothing may move the mount, whatever a tool comes to call."""
    import mount

    def refuse(self):
        raise interface.Refusal("MOTION_LOCKED", "Nothing asked from outside may move the mount.")
    mount.Mount.may_move = refuse


def runs_a_night(link):
    """Whether this connection has been permitted, at this computer, to do more than read."""
    import nightorder
    return bool(link) and (link in (records.read(PERMITTED, empty=None) or []) or nightorder.open_demo())


def acts(tool):
    """Whether a tool does something, so that doing it twice is not the same as once."""
    import chattools
    import mcp_server
    return tool in mcp_server.NIGHT_TOOLS and tool != "get_night_state" or tool in chattools.TOOLS and chattools.TOOLS[tool][0] not in ("read", "look")


def once(asked):
    """False for a request that was given to this telescope before: the relay gives an unanswered one again when this process has
    restarted, and a move or a message would then be made twice. Kept before it is done, so a fault loses a request and never repeats one."""
    if not asked:
        return True
    with records.locked(DONE):
        kept = records.read(DONE, empty=None) or []
        if asked in kept:
            return False
        records.write(DONE, [*kept, asked][-200:])
    return True


def offers():
    """A digest of who may do what here. The relay forgets what it told this telescope's chats they had when it changes."""
    return hashlib.sha256(json.dumps([config.DEMO, sorted(records.read(PERMITTED, empty=None) or [])]).encode()).hexdigest()


def permit(link, on):
    with records.locked(PERMITTED):
        kept = [k for k in records.read(PERMITTED, empty=None) or [] if k != link] + ([link] if on else [])
        records.write(PERMITTED, kept)
    got = {"permitted": kept, "relay_told": False}
    if settings():
        with contextlib.suppress(OSError, ValueError):      # not reached: it hears when this telescope next asks it for work
            got["relay_told"] = bool(ask(settings(), "offers", {"offers": offers()}))
    return got


def public_answer(message, tool, params, client, link, permitted):
    """Through the relay's public door: relay.PUBLIC's tools for any chat, publicview.ACTS for one permitted here, and nothing else."""
    import publicview
    import relay
    ident = message.get("id")
    if message.get("method") != "tools/call" or not isinstance(tool, str) or tool not in relay.PUBLIC and tool not in publicview.ACTS:
        return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": "Not offered here."}}
    if tool in publicview.ACTS:
        got = publicview.act(tool, params.get("arguments"), client) if permitted else {
            "content": [{"type": "text", "text": publicview.NOT_PERMITTED.format(link=link)}], "isError": True}
        return {"jsonrpc": "2.0", "id": ident, "result": got}
    with _report if tool in SLOW else contextlib.nullcontext():
        return {"jsonrpc": "2.0", "id": ident, "result": publicview.call(tool, params.get("arguments"), permitted)}


def answer(message, client="?", link=None, door="mcp", asked=None):
    """The answer to one MCP message from outside, by mcp_server.handle(); by publicview.py for the public connector."""
    import chattools
    import mcp_server
    began = time.time()
    message = message if isinstance(message, dict) else {}
    method, params = message.get("method"), message.get("params")
    params = params if isinstance(params, dict) else {}
    tool = params.get("name") if method == "tools/call" else params.get("uri")
    night = runs_a_night(link)
    if method == "tools/call" and isinstance(tool, str) and night and acts(tool) and not once(asked):
        got = {"jsonrpc": "2.0", "id": message.get("id"), "result": {"content": [{"type": "text", "text": AGAIN}], "isError": True}}
    elif door != "mcp":
        got = public_answer(message, tool, params, str(client)[:60], link, night)
    elif night and method == "tools/call" and isinstance(tool, str) and tool in mcp_server.NIGHT_TOOLS:
        got = {"jsonrpc": "2.0", "id": message.get("id"), "result": mcp_server.call_night_tool(tool, params.get("arguments"), str(client)[:60])}
    elif method == "tools/call" and isinstance(tool, str) and tool in chattools.TOOLS and (night or chattools.TOOLS[tool][0] == "read"):
        got = {"jsonrpc": "2.0", "id": message.get("id"), "result": chattools.call(tool, params.get("arguments"), str(client)[:60])}
        if len(got["result"]["content"][0]["text"]) > TOO_BIG:
            got["result"] = LONG
    elif method not in METHODS or (method == "tools/call" and not (isinstance(tool, str) and tool in READS)):
        got = {"jsonrpc": "2.0", "id": message.get("id"),
               "error": {"code": -32601, "message": "Not offered from outside: only what reads the telescope is."}}
    else:
        with _report if tool in SLOW or method == "resources/read" else contextlib.nullcontext():
            got = mcp_server.handle(dict(message, id=message.get("id", 0)))
        result = got.get("result", {})
        if method == "initialize":
            result["instructions"] = (HANDS if night else result.get("instructions", "")) + REMOTE
        elif method == "tools/list":
            # No outputSchema: it promises structuredContent, which is left out below.
            result["tools"] = [{k: v for k, v in t.items() if k != "outputSchema"} for t in result["tools"] if t["name"] in READS]
            result["tools"] += chattools.listing(night) + (mcp_server.night_tool_list() if night else [])
        elif method == "tools/call" and "structuredContent" in result:
            del result["structuredContent"]         # the same again as the text: twice the size, for nothing a chat reads
            if len(result["content"][0]["text"]) > TOO_BIG:
                result = got["result"] = LONG
    failed = "error" in got or got.get("result", {}).get("isError", False)
    note({"t": round(began, 1), "client": str(client)[:120], "method": str(method)[:40], "what": str(tool)[:80] if tool else None,
          "arguments": json.dumps(params.get("arguments"))[:300] if params.get("arguments") else None,
          "ok": not failed, "seconds": round(time.time() - began, 1)})
    return got


def moved_on():
    """When this checkout last took a commit: work half written beside it is no reason to start again."""
    with contextlib.suppress(OSError):
        return (config.ROOT / ".git" / "logs" / "HEAD").stat().st_mtime
    return 0


def outdated(since):
    """Whether a script this process has loaded was changed since, and a commit taken: it would run old code beside new (1 January 2027)."""
    if moved_on() <= since:
        return False
    for module in list(sys.modules.values()):
        path = getattr(module, "__file__", None)
        if path and Path(path).parent == config.SRC:
            with contextlib.suppress(OSError):
                if Path(path).stat().st_mtime > since:
                    return True
    return False


def serve(kept, say=print, sleep=time.sleep, once=False):
    """Ask the relay for questions and answer them, until the scripts are newer than this process: between questions, never in one."""
    failed, up = 0, False
    while True:
        if outdated(BEGAN):
            return
        try:
            work = ask(kept, "next", {"run": RUN, "offers": offers()}, timeout=60)
            if not up:
                say(f"connected to {kept['url']}", flush=True)
            failed, up = 0, True
            if work:
                got = answer(work.get("message"), work.get("client"), work.get("link"), work.get("door") or "mcp", work.get("id"))
                try:
                    ask(kept, "answer", {"id": work["id"], "answer": json.loads(json.dumps(got, default=interface.jsonable))})
                except urllib.error.HTTPError as problem:
                    if problem.code != 410:             # 410: whoever asked has stopped waiting
                        raise
        except urllib.error.HTTPError as problem:
            if problem.code == 401:
                say("the relay does not know this rig's key: ./ty chatlink on URL to join again", flush=True)
                failed = len(AGAIN_S)                   # slowly, never in a tight loop
            failed, up = failed + 1, False
            say(f"the relay answered {problem.code}", flush=True)
        except (OSError, ValueError) as problem:
            if up or not failed:
                say(f"lost the relay ({problem}); trying again", flush=True)
            failed, up = failed + 1, False
        if once:
            return
        if failed:
            sleep(AGAIN_S[min(failed, len(AGAIN_S)) - 1])


def stay():
    """The service: LINES of serve() together. One that ends in a fault ends them all, and systemd starts them again. When
    they have all ended because the scripts are newer, it starts again by itself."""
    import mcp_server  # noqa: F401  (once, before the lines share it)
    kept = joined()
    hands_off()

    def line(say):
        try:
            serve(kept, say)
        except BaseException:
            traceback.print_exc()
            os._exit(1)
    lines = [threading.Thread(target=line, args=(lambda *_, **__: None,), daemon=True) for _ in range(1, LINES)]
    for one in lines:
        one.start()
    line(print)
    for one in lines:       # a question another is still answering is answered first
        one.join()
    print("the scripts here are newer: starting again with them", flush=True)
    if sys.platform != "win32":     # in this same process, so it is so however it was started; on Windows its keeper does it
        os.execv(sys.executable, [sys.executable, "-u", str(config.SRC / "chatlink.py"), "serve"])


def unit():
    env = "".join(f"Environment={k}={os.environ[k]}\n" for k in ("TY_DATA", "TY_RIG") if os.environ.get(k))
    src = config.SRC
    return (f"[Unit]\nDescription=telescopeyoke: answers an AI chat about the telescope\n"
            f"After=network-online.target\n\n[Service]\nWorkingDirectory={config.ROOT}\n{env}"
            f"ExecStart={sys.executable} -u {src / 'chatlink.py'} serve\n"
            # Last in line, and capped: a question from outside never costs the night a frame.
            f"Nice=15\nCPUWeight=20\nIOSchedulingClass=idle\nMemoryMax=2G\nNoNewPrivileges=yes\n"
            f"Restart=always\nRestartSec=10\n\n[Install]\nWantedBy=default.target\n")


def systemctl(*words):
    return subprocess.run(["systemctl", "--user", *words], capture_output=True, text=True)


# Windows has no systemd: this user's own start-up list starts keep(), which runs the service and starts it again if it ends. No administrator is needed.
KEEPER = config.DATA / "cache" / "chatlink-keeper"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = f"TelescopeYoke chat link{' ' + config.RIG if config.RIG else ''}"


def supported():
    return sys.platform in ("linux", "win32")


def hold_keeper():
    """The keeper's lock, held for as long as its process lives: the open file, or None where another has it."""
    KEEPER.parent.mkdir(parents=True, exist_ok=True)
    file = open(KEEPER.with_suffix(".lock"), "a+b")
    try:
        if sys.platform == "win32":
            import msvcrt
            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        file.close()
        return None
    return file


def keep_running(child=None, again=10):
    """Run the service, and start it again when it ends: the one thing systemd does for it on Linux."""
    lock = hold_keeper()
    if lock is None:
        return
    KEEPER.with_suffix(".pid").write_text(str(os.getpid()), encoding="utf-8")
    log = KEEPER.with_suffix(".log")
    python = Path(sys.executable).with_name("python.exe") if sys.platform == "win32" else Path(sys.executable)
    quiet = subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0
    while True:
        with open(log, "ab" if log.exists() and log.stat().st_size < LOG_MOST else "wb") as said:
            subprocess.run(child or [str(python), "-u", str(config.SRC / "chatlink.py"), "serve"], cwd=config.ROOT, stdin=subprocess.DEVNULL, stdout=said, stderr=said,
                           creationflags=quiet)
        time.sleep(again)


def windows_start():
    """Started now, and at each sign-in."""
    import winreg
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    words = [str(pythonw), str(config.SRC / "chatlink.py"), "keep", *(f"{k}={os.environ[k]}" for k in ("TY_DATA", "TY_RIG") if os.environ.get(k))]
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        winreg.SetValueEx(key, RUN_NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(words))
    host.left_running(words, cwd=config.ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(20):
        if running():
            return ""
        time.sleep(0.5)
    return "it did not start in ten seconds"


def windows_stop(for_good):
    import winreg
    if for_good:
        with contextlib.suppress(OSError), winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, RUN_NAME)
    if running():               # only while the lock is held is the number there the keeper's
        subprocess.run(["taskkill", "/T", "/F", "/PID", KEEPER.with_suffix(".pid").read_text(encoding="utf-8").strip()], capture_output=True)
        for _ in range(20):
            if not running():
                break
            time.sleep(0.25)


def running():
    if sys.platform != "win32":
        return systemctl("is-active", SERVICE).stdout.strip() == "active"
    lock = hold_keeper()
    if lock:
        lock.close()
    return lock is None


def service(does):
    """start (now and at each sign-in), stop (and stay off), or again (only where it runs). What went wrong, or nothing."""
    if sys.platform == "win32":
        on = running()
        if does == "stop" or on:
            windows_stop(does == "stop")
        return windows_start() if does == "start" or does == "again" and on else ""
    if does == "stop":
        systemctl("disable", "--now", SERVICE)
    elif does == "again":
        systemctl("try-restart", SERVICE)
    else:
        place = Path.home() / ".config" / "systemd" / "user" / SERVICE
        place.parent.mkdir(parents=True, exist_ok=True)
        place.write_text(unit(), encoding="utf-8")
        systemctl("daemon-reload")
        systemctl("enable", SERVICE)
        done = systemctl("restart", SERVICE)
        return done.stderr.strip() or "systemd refused it" if done.returncode else ""
    return ""


def address(url):
    url = url.rstrip("/").removesuffix("/mcp").removesuffix("/telescope")
    if not url.startswith("https://"):
        raise interface.Refusal("INVALID_REQUEST", "The relay's address starts with https://: the key is sent to it.")
    return url


def join(url, name):
    """This telescope's own key, from a relay that is open to anyone."""
    if settings():
        raise interface.Refusal("INVALID_REQUEST", f"This telescope is at {settings()['url']} already: ./ty chatlink status, or delete to leave it.")
    url = address(url)
    try:
        key = ask({"url": url, "key": ""}, "register", {"name": name or "My telescope"})["key"]
    except urllib.error.HTTPError as problem:
        raise interface.Refusal("REMOTE_FAILED", {403: "That relay is not open to new telescopes yet.", 429: "That relay is taking no more today: try tomorrow."}
                                .get(problem.code, f"The relay answered {problem.code}.")) from None
    except OSError as problem:
        raise interface.Refusal("REMOTE_FAILED", f"The relay at {url} could not be reached ({problem}).") from None
    return dict(turn_on(url, key), url=url + "/telescope")


def keep(kept):
    KEPT.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(KEPT.with_suffix(".new"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(kept, f)
    os.replace(KEPT.with_suffix(".new"), KEPT)


def new_key():
    kept = joined()
    keep(dict(kept, key=told(kept, "rekey")["key"]))
    service("again")
    return {"changed": True}


def delete():
    """Off the relay for good: its records of this telescope, the key here, the permissions and the log."""
    told(joined(), "delete")
    service("stop")
    for path in (KEPT, LOG, PERMITTED, DONE):
        path.unlink(missing_ok=True)
    return {"deleted": True}


def turn_on(url, key):
    kept = {"url": address(url), "key": key.strip()}
    url = kept["url"]
    name = told(kept, "links")["name"]              # before anything is kept: the key is good
    keep(kept)
    if why := service("start"):
        raise interface.Refusal("REMOTE_FAILED", f"The service did not start: {why}")
    return {"rig": name, "url": url + "/mcp"}


def described():
    """For the window's Welcome screen: whether this telescope is linked, its chats, and what each may do. Never the key."""
    import nightorder
    kept = settings()
    if not supported():
        return {"joined": False, "chats": [], "not_here": "Linking a chat works on Linux and Windows only."}
    armed = nightorder.state()
    got = {"joined": bool(kept), "running": bool(kept) and running(), "chats": [],
           "armed": {k: armed.get(k) for k in ("armed", "armed_for_a_trial", "camera_armed", "armed_until", "why_not")}}
    if kept:
        links = told(kept, "links")
        allowed = set(records.read(PERMITTED, empty=None) or [])
        got |= {"name": links["name"], "url": kept["url"] + "/telescope" if kept["url"] == PUBLIC_RELAY else links["url"], "chats": [{**{k: one.get(k) for k in ("id", "client", "host", "made", "used")}, "permitted": one["id"] in allowed} for one in links["links"]]}
    return got


def new_code(kept):
    """A one-time code. The relay is given only its digest: it cannot be read there."""
    code = "".join(secrets.choice(LETTERS) for _ in range(12))
    got = told(kept, "code", {"code": hashlib.sha256(code.encode()).hexdigest()})
    return {"code": "-".join(code[i:i + 4] for i in (0, 4, 8)), "minutes": got["minutes"], "url": got["url"]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("do", choices=("on", "off", "code", "status", "log", "revoke", "permit", "forbid", "serve", "keep", "join", "newkey", "delete"))
    ap.add_argument("what", nargs="?", help="on, join: the relay's address; revoke, permit, forbid: one connection's ID")
    ap.add_argument("more", nargs="*", help=argparse.SUPPRESS)
    ap.add_argument("--name", help="join: what to call this telescope, as its own chats' list shows it")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.do == "serve":
        return stay()
    if args.do == "keep":           # Windows' start-up list cannot hold an environment: it comes as words, and config.py reads it as it is imported
        words = dict(w.split("=", 1) for w in (args.what, *args.more) if w and w.startswith(("TY_DATA=", "TY_RIG=")))
        if any(os.environ.get(k) != v for k, v in words.items()):
            subprocess.Popen([sys.executable, str(config.SRC / "chatlink.py"), "keep"], cwd=config.ROOT, env={**os.environ, **words})
            return
        return keep_running()
    if args.more:
        ap.error(f"what is {args.more[0]!r}?")

    def work():
        say = (lambda *_: None) if args.json else print
        if args.do == "on":
            if not args.what:
                raise interface.Refusal("INVALID_REQUEST", "Say which relay: ./ty chatlink on https://...")
            key = getpass.getpass("This rig's key (it is not shown): ") if sys.stdin.isatty() else sys.stdin.readline()
            got = turn_on(args.what, key)
            say(f"On, as {got['rig']}. In your chat, add a custom connector at {got['url']}, then ./ty chatlink code")
        elif args.do == "join":
            got = join(args.what or PUBLIC_RELAY, args.name)
            say(f"Joined, as {got['rig']}. In Claude or ChatGPT add TelescopeYoke (or a custom connector at {got['url']}), then ./ty chatlink code")
        elif args.do == "newkey":
            got = new_key()
            say("This telescope has a new key. Its chats stay connected.")
        elif args.do == "delete":
            got = delete()
            say("Gone from the relay, with its chats' connections. The key and the log here are deleted too.")
        elif args.do == "off":
            service("stop")
            got = {"on": running()}
            say("STILL RUNNING" + ("" if sys.platform == "win32" else ": systemctl --user status " + SERVICE) if got["on"] else
                "Off: no chat can reach this telescope. (./ty chatlink revoke also ends their connections.)")
        elif args.do == "code":
            got = new_code(joined())
            say(f"{got['code']}\nGood once, for {got['minutes']} minutes. Type it only on the page your own chat opened.")
        elif args.do == "revoke":
            got = told(joined(), "revoke", {"link": args.what} if args.what else {})
            say(f"Ended {got['ended']} connection(s).")
        elif args.do in ("permit", "forbid"):
            if not args.what:
                raise interface.Refusal("INVALID_REQUEST", "Which chat? Its ID is in ./ty chatlink status.")
            got = permit(args.what, args.do == "permit")
            say(f"{args.what} {'may use the telescope and run nights, once armed: ./ty nightorder arm' if args.do == 'permit' else 'only reads'}."
                + (" In ChatGPT: Plugins, TelescopeYoke, Settings, Refresh tools, then a new chat. In Claude: a new chat." if args.do == "permit" else "")
                + ("" if got["relay_told"] else " The relay was not reached: the chat's list of tools is put right when this telescope next connects."))
        elif args.do == "status":
            kept = settings()
            got = {"joined": bool(kept), "running": running()}
            if kept:
                got |= told(kept, "links")
            say("Not joined to a relay." if not kept else
                f"{'On' if got['running'] else 'Off'}, as {got['name']}, at {got['url']}. {len(got['links'])} chat(s) connected.")
            for one in got.get("links", []):
                used = time.strftime("%d %b %H:%M", time.localtime(one["used"])) if one["used"] else "never"
                say(f"  {one['id']}  {one['client']} at {one['host']}, last used {used}")
        else:
            got = {"asked": records.lines(LOG, 30) if LOG.exists() else []}
            for r in got["asked"]:
                say(f"{time.strftime('%d %b %H:%M:%S', time.localtime(r['t']))}  {r['client']}: {r['method']} {r['what'] or ''} "
                    f"{r['arguments'] or ''} {'' if r['ok'] else 'REFUSED OR FAILED '}({r['seconds']:g} s)")
        return got

    interface.main(f"chatlink {args.do}", work, args.json)


if __name__ == "__main__":
    main()
