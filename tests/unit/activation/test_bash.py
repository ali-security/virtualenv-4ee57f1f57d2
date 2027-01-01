import os
import shutil
import subprocess
import sys

import pytest

from virtualenv.activation import BashActivator
from virtualenv.info import IS_WIN
from virtualenv.run import cli_run

_POSIX_SHELLS = [
    pytest.param(
        ["bash", "--norc", "--noprofile"],
        marks=pytest.mark.skipif(shutil.which("bash") is None, reason="bash is unavailable"),
        id="bash",
    ),
    pytest.param(
        ["dash"],
        marks=pytest.mark.skipif(shutil.which("dash") is None, reason="dash is unavailable"),
        id="dash",
    ),
    pytest.param(
        ["zsh", "-f"],
        marks=pytest.mark.skipif(shutil.which("zsh") is None, reason="zsh is unavailable"),
        id="zsh",
    ),
]


def _create_bash_env(dest, current_fastest, prompt=None):
    cmd = ["--without-pip", str(dest), "--creator", current_fastest, "--no-periodic-update", "--activators", "bash"]
    if prompt is not None:
        cmd += ["--prompt", prompt]
    return cli_run(cmd)


def _source(shell, script, command, cwd=None):
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "VIRTUAL_ENV_DISABLE_PROMPT", "PS1")}
    env["LC_ALL"] = "en_US.UTF-8" if sys.platform == "darwin" else "C.UTF-8"  # macOS ships no C.UTF-8 locale
    return subprocess.run(
        [*shell, "-c", f'. "$1" && {command}', shell[0], str(script)],
        env=env,
        cwd=None if cwd is None else str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=60,
    )


@pytest.mark.parametrize("shell", _POSIX_SHELLS)
@pytest.mark.skipif(IS_WIN, reason="Windows shell paths differ from the host paths")
def test_bash_activate_does_not_run_commands(tmp_path, current_fastest, shell):
    dest = tmp_path / "';touch PWNED_PATH;'" / "a;touch PWNED_NAME;b__VIRTUAL_NAME__"
    dest.parent.mkdir()
    prompt = "$(touch PWNED_PROMPT)`touch PWNED_TICK`\"';touch PWNED_QUOTE;'"
    session = _create_bash_env(dest, current_fastest, prompt)

    result = _source(shell, session.creator.bin_dir / "activate", 'printf "%s\\n%s" "$VIRTUAL_ENV" "$PS1"', tmp_path)

    assert sorted(i.name for i in tmp_path.iterdir() if i.name.startswith("PWNED")) == [], result.stderr
    assert result.returncode == 0, result.stderr
    virtual_env, ps1 = result.stdout.decode("utf-8").split("\n", 1)
    assert virtual_env == str(session.creator.dest)
    assert ps1.startswith(f"({prompt}) ")


@pytest.mark.parametrize("shell", _POSIX_SHELLS)
@pytest.mark.parametrize(
    "prompt",
    [
        pytest.param("a你0", id="unicode"),
        pytest.param("=zsh", id="leading-equals"),
        pytest.param("=virtualenv-prompt", id="leading-equals-missing"),
        pytest.param("a:=zsh", id="colon-equals"),
        pytest.param("=zsh你", id="leading-equals-unicode"),
        pytest.param("你:=zsh", id="unicode-colon-equals"),
        pytest.param("=a'b", id="equals-with-quote"),
    ],
)
@pytest.mark.skipif(IS_WIN, reason="Windows shell paths differ from the host paths")
def test_bash_prompt_survives_posix_shells(tmp_path, current_fastest, shell, prompt):
    session = _create_bash_env(tmp_path / "env", current_fastest, prompt)

    result = _source(shell, session.creator.bin_dir / "activate", 'printf %s "$PS1"')

    assert (result.returncode, result.stderr) == (0, b"")
    assert result.stdout.startswith(f"({prompt}) ".encode())


@pytest.mark.skipif(IS_WIN or shutil.which("zsh") is None, reason="requires POSIX zsh")
def test_zsh_magic_equal_subst_preserves_destination(tmp_path, current_fastest):
    dest = tmp_path / "a==zsh"
    session = _create_bash_env(dest, current_fastest)
    result = subprocess.run(
        [
            "zsh",
            "-f",
            "-c",
            'setopt MAGIC_EQUAL_SUBST; . "$1" && print -rn -- "$VIRTUAL_ENV"',
            "zsh",
            str(session.creator.bin_dir / "activate"),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        encoding="utf-8",
        timeout=60,
    )

    assert (result.returncode, result.stdout, result.stderr) == (0, str(session.creator.dest), "")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param("plain", "plain", id="plain"),
        pytest.param("", "''", id="empty"),
        pytest.param("it's", "'it'\"'\"'s'", id="apostrophe"),
        pytest.param("=zsh", "'=zsh'", id="leading-equals"),
        pytest.param("a:=zsh", "'a:=zsh'", id="colon-equals"),
        pytest.param("=a b", "'=a b'", id="equals-with-space"),
    ],
)
def test_bash_quote(value, expected):
    assert BashActivator.quote(value) == expected


@pytest.mark.skipif(IS_WIN, reason="Github Actions ships with WSL bash")
def test_bash(raise_on_non_source_class, activation_tester):
    class Bash(raise_on_non_source_class):
        def __init__(self, session):
            super().__init__(
                BashActivator,
                session,
                "bash",
                "activate",
                "sh",
                "You must source this script: $ source ",
            )

        def print_prompt(self):
            return self.print_os_env_var("PS1")

    activation_tester(Bash)
