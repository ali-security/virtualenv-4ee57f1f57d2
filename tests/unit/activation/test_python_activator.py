import ast
import os
import sys
from argparse import Namespace
from ast import literal_eval
from pathlib import Path
from textwrap import dedent

import pytest

from virtualenv.activation import PythonActivator
from virtualenv.info import IS_WIN

_VALUES = [
    pytest.param("bin", id="plain"),
    pytest.param("", id="empty"),
    pytest.param("a'b\"c", id="quotes"),
    pytest.param("..\\Lib\\site-packages", id="backslash"),
    pytest.param("a\nb\\", id="newline-trailing-backslash"),
    pytest.param("e-$ èрт🚒♞中片-j", id="unicode"),
]


def _fake_creator(major):
    return Namespace(interpreter=Namespace(version_info=Namespace(major=major)))


def _is_ascii(text):
    return all(ord(char) < 128 for char in text)


def _string_constants(tree):
    if sys.version_info >= (3, 8):
        return [node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)]
    return [node.s for node in ast.walk(tree) if isinstance(node, ast.Str)]


@pytest.mark.parametrize("value", _VALUES)
def test_python_quote_python3_literal(value):
    quoted = PythonActivator.quote(PythonActivator._repr_unicode(_fake_creator(3), value))

    assert _is_ascii(quoted)
    assert literal_eval(quoted) == value


@pytest.mark.parametrize("value", _VALUES)
def test_python_quote_python2_literal(value):
    quoted = PythonActivator.quote(PythonActivator._repr_unicode(_fake_creator(2), value))

    assert _is_ascii(quoted)
    # a plain string literal on Python 2 is a byte string, which here must hold the UTF-8 encoded value
    assert literal_eval(f"b{quoted}") == value.encode("utf-8")


def test_python_activate_this_does_not_run_code(tmp_path):
    activator = PythonActivator(Namespace(prompt=None))
    payload = "bin\"); open('PWNED', 'w'); (\"'); open('PWNED', 'w'); ('\\"
    replacements = {
        "__BIN_NAME__": payload,
        "__LIB_FOLDERS__": f"__BIN_NAME__{payload}",
        "__DECODE_PATH__": "",
    }

    text = activator.instantiate_template(replacements, Path("activate_this.py"), _fake_creator(3))

    tree = ast.parse(text)
    constants = _string_constants(tree)
    assert payload in constants
    assert f"__BIN_NAME__{payload}" in constants
    assert not [node for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id == "open"]


def test_python(raise_on_non_source_class, activation_tester):
    class Python(raise_on_non_source_class):
        def __init__(self, session):
            super().__init__(
                PythonActivator,
                session,
                sys.executable,
                activate_script="activate_this.py",
                extension="py",
                non_source_fail_message="You must use exec(open(this_file).read(), {'__file__': this_file}))",
            )
            self.unix_line_ending = not IS_WIN

        def env(self, tmp_path):
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            for key in {"VIRTUAL_ENV", "PYTHONPATH"}:
                env.pop(str(key), None)
            env["PATH"] = os.pathsep.join([str(tmp_path), str(tmp_path / "other")])
            return env

        @staticmethod
        def _get_test_lines(activate_script):
            raw = f"""
            import os
            import sys
            import platform

            def print_r(value):
                print(repr(value))

            print_r(os.environ.get("VIRTUAL_ENV"))
            print_r(os.environ.get("PATH").split(os.pathsep))
            print_r(sys.path)

            file_at = {str(activate_script)!r}
            # CPython 2 requires non-ascii path open to be unicode
            with open(file_at, "r") as file_handler:
                content = file_handler.read()
            exec(content, {{"__file__": file_at}})

            print_r(os.environ.get("VIRTUAL_ENV"))
            print_r(os.environ.get("PATH").split(os.pathsep))
            print_r(sys.path)

            import pydoc_test
            print_r(pydoc_test.__file__)
            """
            result = dedent(raw).splitlines()
            return result

        def assert_output(self, out, raw, tmp_path):
            out = [literal_eval(i) for i in out]
            assert out[0] is None  # start with VIRTUAL_ENV None

            prev_path = out[1]
            prev_sys_path = out[2]
            assert out[3] == str(self._creator.dest)  # VIRTUAL_ENV now points to the virtual env folder

            new_path = out[4]  # PATH now starts with bin path of current
            assert ([str(self._creator.bin_dir)] + prev_path) == new_path

            # sys path contains the site package at its start
            new_sys_path = out[5]

            new_lib_paths = {j for j in {str(i) for i in self._creator.libs}}
            assert prev_sys_path == new_sys_path[len(new_lib_paths) :]
            assert new_lib_paths == set(new_sys_path[: len(new_lib_paths)])

            # manage to import from activate site package
            dest = self.norm_path(self._creator.purelib / "pydoc_test.py")
            found = self.norm_path(out[6])
            assert found.startswith(dest)

        def non_source_activate(self, activate_script):
            act = str(activate_script)
            cmd = self._invoke_script + ["-c", f"exec(open({act!r}).read())"]
            return cmd

    activation_tester(Python)
