import os
import subprocess
import sys
from shutil import which

import pytest

from virtualenv.activation import NushellActivator
from virtualenv.info import IS_WIN
from virtualenv.run import cli_run

NU = which("nu")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param("plain", '"plain"', id="plain"),
        pytest.param("", '""', id="empty"),
        pytest.param("it's", '"it\'s"', id="apostrophe"),
        pytest.param('a"b', '"a\\"b"', id="double-quote"),
        pytest.param("a\\b", '"a\\\\b"', id="backslash"),
        pytest.param("a#(b)$c", '"a#(b)$c"', id="specials"),
    ],
)
def test_nushell_quote(value, expected):
    assert NushellActivator.quote(value) == expected


@pytest.mark.skipif(IS_WIN or NU is None, reason="requires nushell and a file system that accepts the payload")
def test_nushell_activate_does_not_run_commands(tmp_path, current_fastest):
    dest = tmp_path / "';touch PWNED_PATH;'" / 'b\\";touch PWNED_NAME;"__VIRTUAL_NAME__'
    dest.parent.mkdir()
    prompt = "';touch PWNED_PROMPT;'\\\";touch PWNED_DQ;\\\")(touch PWNED_SUB)"
    cmd = ["--without-pip", str(dest), "--creator", current_fastest, "--no-periodic-update"]
    cmd += ["--activators", "nushell", "--prompt", prompt]
    session = cli_run(cmd)
    # source from an ASCII path so the driver's own quoting cannot stand in for the script's
    activate = tmp_path / "activate.nu"
    activate.write_text((session.creator.bin_dir / "activate.nu").read_text(encoding="utf-8"), encoding="utf-8")
    script = tmp_path / "script.nu"
    python = os.path.basename(sys.executable)
    script.write_text(
        f'source "{activate}"\n'
        f"{python} -c \"import os; print(os.environ['VIRTUAL_ENV']); print(os.environ['VIRTUAL_PROMPT'])\"\n",
        encoding="utf-8",
    )
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    env["PATH"] = os.pathsep.join([os.path.dirname(sys.executable), env.get("PATH", "")])

    result = subprocess.run(
        [NU, str(script)],
        env=env,
        cwd=str(tmp_path),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        encoding="utf-8",
        timeout=60,
    )

    assert sorted(i.name for i in tmp_path.iterdir() if i.name.startswith("PWNED")) == [], result.stderr
    assert result.stdout.splitlines() == [str(session.creator.dest), f"({prompt}) "], result.stderr


def test_nushell(activation_tester_class, activation_tester):
    class Nushell(activation_tester_class):
        def __init__(self, session):
            cmd = which("nu")
            if cmd is None and IS_WIN:
                cmd = "c:\\program files\\nu\\bin\\nu.exe"

            super().__init__(NushellActivator, session, cmd, "activate.nu", "nu")

            self.unix_line_ending = not IS_WIN

        def print_prompt(self):
            return r"$env.VIRTUAL_PROMPT"

        def quote(self, s):
            # arguments of external commands are passed on without unescaping, only the surrounding quotes are dropped
            return f"'{s}'"

        def activate_call(self, script):
            # Commands are called without quotes in Nushell, and source unescapes its argument
            cmd = self.activate_cmd
            scr = NushellActivator.quote(str(script))
            return f"{cmd} {scr}".strip()

    activation_tester(Nushell)
