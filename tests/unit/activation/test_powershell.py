import shutil
import subprocess
import sys

import pytest

from virtualenv.activation import PowerShellActivator
from virtualenv.run import cli_run


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="requires PowerShell Core")
@pytest.mark.parametrize(
    "delimiter",
    [
        pytest.param(chr(0x27), id="apostrophe"),
        pytest.param(chr(0x2018), id="left-single"),
        pytest.param(chr(0x2019), id="right-single"),
        pytest.param(chr(0x201A), id="low-9"),
        pytest.param(chr(0x201B), id="high-reversed-9"),
    ],
)
def test_powershell_quote_neutralizes_single_quote_delimiters(tmp_path, delimiter):
    marker = tmp_path / "PWNED"
    payload = f"x{delimiter}+$(New-Item -ItemType File -Path '{marker}')+{delimiter}y"
    literal = PowerShellActivator.quote(payload)
    result = subprocess.run(
        ["pwsh", "-NoProfile", "-NonInteractive", "-Command", f"Write-Output {literal}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        encoding="utf-8",
    )

    assert (marker.exists(), result.stdout.strip()) == (False, payload), result.stderr


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="requires PowerShell Core")
def test_powershell_activate_prompt_does_not_run_commands(tmp_path, current_fastest):
    marker = tmp_path / "PWNED"
    prompt = f"\"+$(New-Item -ItemType File -Path '{marker}')+\" '"
    dest = tmp_path / "venv"
    cmd = ["--without-pip", str(dest), "--creator", current_fastest, "--no-periodic-update"]
    cmd += ["--activators", "powershell", "--prompt", prompt]
    session = cli_run(cmd)
    activate = PowerShellActivator.quote(str(session.creator.bin_dir / "activate.ps1"))

    result = subprocess.run(
        ["pwsh", "-NoProfile", "-NonInteractive", "-Command", f". {activate}; prompt"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        encoding="utf-8",
    )

    assert not marker.exists(), result.stderr
    assert f"({prompt}) " in result.stdout, result.stderr


@pytest.mark.slow
def test_powershell(activation_tester_class, activation_tester, monkeypatch):
    monkeypatch.setenv("TERM", "xterm")

    class PowerShell(activation_tester_class):
        def __init__(self, session):
            cmd = "powershell.exe" if sys.platform == "win32" else "pwsh"
            super().__init__(PowerShellActivator, session, cmd, "activate.ps1", "ps1")
            self._version_cmd = [cmd, "-c", "$PSVersionTable"]
            self._invoke_script = [cmd, "-ExecutionPolicy", "ByPass", "-File"]
            self.activate_cmd = "."
            self.script_encoding = "utf-16"

        def _get_test_lines(self, activate_script):
            # for BATCH utf-8 support need change the character code page to 650001
            return super()._get_test_lines(activate_script)

        def invoke_script(self):
            return [self.cmd, "-File"]

        def print_prompt(self):
            return "prompt"

        def quote(self, s):
            """
            Tester will pass strings to native commands, where the legacy native argument passing of the tested
            PowerShell versions applies extra parsing rules. Check `PowerShellActivator.quote` for more details.
            """
            return PowerShellActivator.quote(s).replace('"', '""')

        def activate_call(self, script):
            # Commands are called without quotes in PowerShell, and the script is not passed to a native command
            cmd = self.activate_cmd
            scr = PowerShellActivator.quote(str(script))
            return f"{cmd} {scr}".strip()

    activation_tester(PowerShell)
