"""The guard's inline-hardware rule tells use of the kit from an edit that only holds the words, and the sky hook a paste from a question."""
import importlib.util
import io
import json
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[1] / ".claude" / "hooks"


def load(name):
    spec = importlib.util.spec_from_file_location("hook_" + name, HOOKS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard, sky = load("guard"), load("sky")


def refused(command):
    return guard.check("no-inline-hardware", {"tool_name": "Bash", "tool_input": {"command": command}})


@pytest.mark.parametrize("command", [
    "python3 - <<'E'\np='scripts/agent.py'; s=open(p).read()\ns=s.replace('import mount\\n','import mount\\nimport records\\n')\nopen(p,'w').write(s)\nE\npython3 -m pytest -q tests/test_x.py",
    "python3 - <<'E'\ns='''\nimport mount\nmount.Mount().goto(1, 2)\n'''\nE",
    "python3 -c \"import simulator; print(simulator.__file__)\"",
    "python3 -c 'import serial; print(serial.__version__)'",
    "python3 - <<'E'\nimport inspect, mount\nprint(inspect.getsource(mount.Mount.may_move))\nE",
])
def test_an_edit_or_a_look_is_let_through(command):
    assert refused(command) is None


@pytest.mark.parametrize("command", [
    "python3 - <<'E'\nimport mount\nmount.Mount().goto(1, 2)\nE",
    "python3 - <<'E'\nfrom mount import Mount\nE",
    "python3 - <<'E'\nimport mount as m\nx = m.Mount\nE",
    "python3 -c \"import serial; print(serial.Serial('/dev/ttyUSB0').read())\"",
    "python3 -c \"import importlib; importlib.import_module('mount').main()\"",
    "python3 - <<'E'\nexec('import mount; mount.main()')\nE",
    "python3 - <<'E'\nprint(1)\nE\npython3 - <<'E'\nimport focuser; focuser.move(8)\nE",
    "python3 - <<'E'\nprint(1)\nE\necho 'import mount; mount.main()' | python3",
    "python3 - <<E\nimport mount\nprint($X)\nE",
    "python3 - <<'E'\nimport mount\nmount.main(\nE",
])
def test_use_of_the_kit_or_what_cannot_be_read_is_refused(command):
    assert refused(command)


def briefed(prompt, monkeypatch, capsys):
    for name in ("_kept", "_airports", "_camera", "_security_camera", "_disagree", "_kit"):
        monkeypatch.setattr(sky, name, lambda *a, **k: ["x"])
    import emergencypark
    monkeypatch.setattr(emergencypark, "on_their_word", lambda prompt: None)
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"prompt": prompt})))
    sky.main()
    return bool(capsys.readouterr().out)


def test_the_sky_in_a_paste_alone_brings_no_weather(monkeypatch, capsys):
    paste = '<pasted_content id="1">\nthe cloud handling code\n</pasted_content id="1">'
    assert not briefed(f'chatgpt >> "{paste}"', monkeypatch, capsys)
    assert briefed(f"{paste} is it clear tonight?", monkeypatch, capsys)
    assert briefed("what does the cloud script say?", monkeypatch, capsys)
