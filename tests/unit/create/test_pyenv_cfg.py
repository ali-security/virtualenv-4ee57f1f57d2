"""Tests for the pyvenv.cfg reader and writer.

pyvenv.cfg is a line-based format with no escape syntax, so the invariant that matters is that a value can never be read
back as extra configuration: a prompt containing a line boundary used to inject arbitrary keys, overriding any key
written before it, including ``home``.
"""
from collections import OrderedDict

import pytest

from virtualenv.create.pyenv_cfg import PyEnvCfg

# Anything str.splitlines() treats as a boundary is what makes a value escape its own line.
LINE_BOUNDARIES = "\n\r\v\f\x1c\x1d\x1e\x85" + chr(0x2028) + chr(0x2029)


def _round_trip(content, tmp_path):
    path = tmp_path / "pyvenv.cfg"
    PyEnvCfg(OrderedDict(content), path).write()
    return dict(PyEnvCfg.from_file(path).content)


INJECTIONS = [
    {"prompt": 'x"\nhome = /attacker\nprompt = "z'},
    {"prompt": "a" + chr(0x2028) + "home = /attacker"},
    {"home": "a\r\nevil = 1"},
] + [{"home": "/real", "prompt": f"p{boundary}home = /attacker"} for boundary in LINE_BOUNDARIES]


@pytest.mark.parametrize("content", INJECTIONS)
def test_writing_then_reading_never_invents_keys(content, tmp_path):
    """A value must never be read back as a new configuration key."""
    read_back = _round_trip(content, tmp_path)

    assert set(read_back) <= set(content)
    if content.get("home") == "/real":
        assert read_back["home"] == "/real"


@pytest.mark.parametrize("content", INJECTIONS)
def test_written_file_has_one_line_per_key(content, tmp_path):
    """However exotic the values, the file keeps its line-per-key shape."""
    path = tmp_path / "pyvenv.cfg"
    PyEnvCfg(OrderedDict(content), path).write()

    lines = path.read_text(encoding="utf-8").splitlines()

    assert len(lines) == len(content)
    assert all(" = " in line for line in lines)


@pytest.mark.parametrize(
    "content",
    [
        {"home": "/usr/bin", "prompt": "my env", "version": "3.9.1"},
        {"prompt": "caf\u00e9 \u2603 = tab\there"},
        {"include-system-site-packages": "false"},
    ],
)
def test_plain_values_round_trip_unchanged(content, tmp_path):
    """A value that the format can represent comes back exactly as written."""
    assert _round_trip(content, tmp_path) == content
