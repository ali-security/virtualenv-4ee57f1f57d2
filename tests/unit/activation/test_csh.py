import subprocess
from shutil import which

import pytest

from virtualenv.activation import CShellActivator
from virtualenv.info import IS_WIN
from virtualenv.run import cli_run

TCSH = which("tcsh")
CSH = which("csh")

_CSH_SHELLS = [
    pytest.param(TCSH, marks=pytest.mark.skipif(TCSH is None, reason="tcsh is not installed"), id="tcsh"),
    pytest.param(CSH, marks=pytest.mark.skipif(CSH is None, reason="csh is not installed"), id="csh"),
]


@pytest.fixture
def csh_venv(tmp_path, current_fastest):
    def create(name, prompt=None, leaf="venv"):
        dest = tmp_path / name / leaf
        dest.parent.mkdir(parents=True)
        cmd = ["--without-pip", str(dest), "--creator", current_fastest, "--no-periodic-update"]
        cmd += ["--activators", "cshell"]
        if prompt is not None:
            cmd += ["--prompt", prompt]
        session = cli_run(cmd)
        return session.creator.dest, (session.creator.bin_dir / "activate.csh").read_text(encoding="utf-8")

    return create


def _run_csh(shell, commands, cwd=None, interactive=False):
    return subprocess.run(
        [shell, "-f", "-i"] if interactive else [shell, "-f"],
        input=commands,
        cwd=None if cwd is None else str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        encoding="utf-8",
        timeout=90,
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param("plain", "'plain'", id="plain"),
        pytest.param("", "''", id="empty"),
        pytest.param("has%pct", "'has%pct'", id="percent"),
        pytest.param("has!bang", "'has'\\!'bang'", id="bang"),
        pytest.param("a\\b", "'a'\\\\'b'", id="backslash"),
        pytest.param("it's", "'it'\"'\"'s'", id="apostrophe"),
    ],
)
def test_cshell_quote(value, expected):
    assert CShellActivator.quote(value) == expected


@pytest.mark.skipif(IS_WIN, reason="csh is not supported on Windows")
def test_cshell_escapes_history_character(csh_venv):
    dest, content = csh_venv("has!bang")

    assert f"setenv VIRTUAL_ENV '{dest}'\n".replace("!", "'\\!'") in content


@pytest.mark.skipif(IS_WIN, reason="csh is not supported on Windows")
@pytest.mark.parametrize("shell", _CSH_SHELLS)
@pytest.mark.parametrize(
    "name",
    [
        pytest.param("plain", id="plain"),
        pytest.param("has!bang", id="bang"),
        pytest.param("has!!doublebang", id="double-bang"),
        pytest.param("has'quote!bang", id="quote-and-bang"),
        pytest.param("has\\backslash", id="backslash"),
    ],
)
def test_cshell_activates_path_with_history_character(csh_venv, tmp_path, shell, name):
    dest, content = csh_venv(name)
    # source from an ASCII path so the driver's own quoting cannot stand in for the script's
    script = tmp_path / "activate.csh"
    script.write_text(content, encoding="utf-8")

    result = subprocess.run(
        [shell, "-f", "-c", f'source {script} && printf "%s" "$VIRTUAL_ENV"'],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        encoding="utf-8",
        timeout=90,
    )

    assert result.stdout == str(dest), result.stderr


@pytest.mark.skipif(IS_WIN, reason="csh is not supported on Windows")
@pytest.mark.parametrize("shell", _CSH_SHELLS)
@pytest.mark.parametrize(
    "option", [pytest.param("", id="default"), pytest.param("set backslash_quote\n", id="backslash-quote")]
)
@pytest.mark.parametrize(
    "value",
    [
        pytest.param("a\\b", id="backslash"),
        pytest.param("a\\\\b\\", id="trailing-backslash"),
        pytest.param("it's mine", id="apostrophe"),
        pytest.param("a\\!b", id="history-character"),
        pytest.param("%", id="percent"),
        pytest.param("has^caret", id="caret"),
    ],
)
def test_cshell_prompt_preserves_quoting_mode(csh_venv, tmp_path, shell, option, value):
    dest, content = csh_venv("ordinary", prompt=value)
    script = tmp_path / "activate.csh"
    script.write_text(content, encoding="utf-8")

    result = _run_csh(shell, f'{option}set prompt = "> "\nsource {script}\nprintf "%s\\n" "$VIRTUAL_ENV:q" "$prompt:q"\n')

    assert (result.returncode, result.stdout) == (0, f"{dest}\n({value}) > \n"), result.stderr


@pytest.mark.skipif(IS_WIN, reason="csh is not supported on Windows")
@pytest.mark.parametrize("shell", _CSH_SHELLS)
@pytest.mark.parametrize(
    "option", [pytest.param("", id="default"), pytest.param("set backslash_quote\n", id="backslash-quote")]
)
def test_cshell_activate_does_not_run_commands(csh_venv, tmp_path, shell, option):
    prompt = "`touch PWNED_TICK`\"';touch PWNED_QUOTE;'\\';touch PWNED_SLASH;'!"
    dest, content = csh_venv("';touch PWNED_PATH;'", prompt=prompt, leaf="a;touch PWNED_NAME;b__VIRTUAL_NAME__")
    script = tmp_path / "activate.csh"
    script.write_text(content, encoding="utf-8")

    result = _run_csh(
        shell,
        f'{option}set prompt = "> "\nsource {script}\nprintf "%s\\n" "$VIRTUAL_ENV:q" "$prompt:q"\n',
        cwd=tmp_path,
    )

    assert sorted(i.name for i in tmp_path.iterdir() if i.name.startswith("PWNED")) == [], result.stderr
    assert (result.returncode, result.stdout) == (0, f"{dest}\n({prompt}) > \n"), result.stderr


@pytest.mark.skipif(IS_WIN or CSH is None, reason="requires csh")
def test_cshell_disabled_prompt_preserves_existing_value(csh_venv):
    dest, _ = csh_venv("plain", prompt="owner's prompt")
    result = _run_csh(
        CSH,
        f"set prompt = original\nsetenv VIRTUAL_ENV_DISABLE_PROMPT 1\nsource {dest / 'bin' / 'activate.csh'}\n"
        "echo $prompt\n",
    )
    assert result.stdout == "original\n", result.stderr


@pytest.mark.skipif(IS_WIN or CSH is None, reason="requires csh")
def test_bsd_cshell_displays_one_backslash(csh_venv):
    shell = which("bsd-csh") or CSH
    if subprocess.run([shell, "-fc", "if ($?tcsh) exit 77"]).returncode == 77:
        pytest.skip("requires bsd-csh")
    dest, _ = csh_venv("plain", prompt="a\\b")
    result = _run_csh(shell, f"source {dest / 'bin' / 'activate.csh'}\nexit\n", interactive=True)
    assert "(a\\b) " in result.stdout + result.stderr


def test_csh(activation_tester_class, activation_tester):
    class Csh(activation_tester_class):
        def __init__(self, session):
            super().__init__(CShellActivator, session, "csh", "activate.csh", "csh")

        def activate_call(self, script):
            return f"source {self.quote(str(script))}"

        def print_prompt(self):
            return "echo 'source \"$VIRTUAL_ENV/bin/activate.csh\"; echo $prompt' | csh -i"

    activation_tester(Csh)
