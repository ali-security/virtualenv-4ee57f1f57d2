import os
import subprocess
from shutil import which

import pytest

from virtualenv.activation import FishActivator
from virtualenv.info import IS_WIN
from virtualenv.run import cli_run

FISH = which("fish")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param("plain", "'plain'", id="plain"),
        pytest.param("", "''", id="empty"),
        pytest.param("it's", "'it''\\'s'", id="apostrophe"),
        pytest.param("a\\b", "'a''\\\\b'", id="backslash"),
        pytest.param("a\\'b", "'a''\\\\''\\'b'", id="backslash-apostrophe"),
    ],
)
def test_fish_quote_separates_escapes(value, expected):
    assert FishActivator.quote(value) == expected


@pytest.mark.skipif(IS_WIN or FISH is None, reason="requires fish")
@pytest.mark.parametrize(
    "value",
    [
        pytest.param("", id="empty"),
        pytest.param("a b", id="space"),
        pytest.param("it's", id="apostrophe"),
        pytest.param("a\\b", id="backslash"),
        pytest.param("trailing\\", id="trailing-backslash"),
        pytest.param("a\\';echo PWNED;#", id="escaped-quote"),
        pytest.param("a\\'(echo PWNED)", id="escaped-quote-substitution"),
        pytest.param("$HOME(echo PWNED)\"*?{a,b}~", id="expansions"),
    ],
)
def test_fish_quote_preserves_literal(value):
    result = subprocess.run(
        [FISH, "-c", f"printf '%s' {FishActivator.quote(value)}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        encoding="utf-8",
        timeout=60,
    )

    assert result.stdout == value, result.stderr


@pytest.mark.skipif(IS_WIN or FISH is None, reason="requires fish")
def test_fish_activate_does_not_run_commands(tmp_path, current_fastest):
    dest = tmp_path / "a\\';touch PWNED_PATH;#" / "b\\';touch PWNED_NAME;#__VIRTUAL_NAME__"
    dest.parent.mkdir()
    prompt = "c\\';touch PWNED_PROMPT;#(touch PWNED_SUB)\"$HOME'"
    cmd = ["--without-pip", str(dest), "--creator", current_fastest, "--no-periodic-update"]
    cmd += ["--activators", "fish", "--prompt", prompt]
    session = cli_run(cmd)
    # source from an ASCII path so the driver's own quoting cannot stand in for the script's
    script = tmp_path / "activate.fish"
    script.write_text((session.creator.bin_dir / "activate.fish").read_text(encoding="utf-8"), encoding="utf-8")
    home = tmp_path / "home"
    (home / ".config" / "fish").mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "VIRTUAL_ENV_DISABLE_PROMPT")}
    env["HOME"] = str(home)
    env.pop("XDG_CONFIG_HOME", None)

    result = subprocess.run(
        [FISH, "-c", f"source {script}; and printf '%s\\n' \"$VIRTUAL_ENV\"; and fish_prompt"],
        env=env,
        cwd=str(tmp_path),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        encoding="utf-8",
        timeout=60,
    )

    assert sorted(i.name for i in tmp_path.iterdir() if i.name.startswith("PWNED")) == [], result.stderr
    virtual_env, _, prompt_line = result.stdout.partition("\n")
    assert virtual_env == str(session.creator.dest), result.stderr
    assert f"({prompt}) " in prompt_line, result.stderr


@pytest.mark.skipif(IS_WIN, reason="fish activation is not tested on Windows (fish has no native Windows build)")
def test_fish(activation_tester_class, activation_tester, monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    fish_conf_dir = tmp_path / ".config" / "fish"
    fish_conf_dir.mkdir(parents=True)
    (fish_conf_dir / "config.fish").write_text("")

    class Fish(activation_tester_class):
        def __init__(self, session):
            super().__init__(FishActivator, session, "fish", "activate.fish", "fish")

        def print_prompt(self):
            return "fish_prompt"

    activation_tester(Fish)
