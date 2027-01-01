import os

import pytest

from virtualenv.info import fs_supports_symlink
from virtualenv.util.path import copy, symlink
from virtualenv.util.subprocess import run_cmd


def test_run_fail(tmp_path):
    code, out, err = run_cmd([str(tmp_path)])
    assert err
    assert not out
    assert code


@pytest.mark.skipif(not fs_supports_symlink(), reason="symlink is not supported")
@pytest.mark.parametrize("operation", [pytest.param(copy, id="copy"), pytest.param(symlink, id="symlink")])
@pytest.mark.parametrize("directory", [pytest.param(False, id="file"), pytest.param(True, id="directory")])
@pytest.mark.parametrize("loop", [pytest.param(False, id="missing-target"), pytest.param(True, id="self-loop")])
def test_replace_dangling_symlink(tmp_path, operation, directory, loop):
    source = tmp_path / "source"
    if directory:
        source.mkdir()
    (source / "file.txt" if directory else source).write_text("new", encoding="utf-8")
    destination = tmp_path / "destination"
    outside = tmp_path / "outside"
    destination.symlink_to(destination if loop else outside, target_is_directory=directory)

    operation(source, destination)

    assert (
        destination.is_symlink(),
        (destination / "file.txt" if directory else destination).read_text(encoding="utf-8"),
        destination.resolve(),
        outside.exists(),
    ) == (operation is symlink, "new", source.resolve() if operation is symlink else destination, False)


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission bits")
@pytest.mark.parametrize("directory", [pytest.param(False, id="file"), pytest.param(True, id="tree")])
@pytest.mark.parametrize(
    ("source_mode", "mask", "expected"),
    [
        pytest.param(0o666, 0o022, 0o644, id="normal"),
        pytest.param(0o666, 0o077, 0o600, id="private"),
        pytest.param(0o444, 0o022, 0o644, id="read-only-source"),
        pytest.param(0o600, 0o022, 0o644, id="private-source"),
        pytest.param(0o777, 0o022, 0o755, id="executable"),
        pytest.param(0o777, 0o077, 0o700, id="private-executable"),
        pytest.param(0o666, 0o000, 0o644, id="permissive-umask"),
        pytest.param(0o777, 0o000, 0o755, id="permissive-executable"),
        pytest.param(0o666, 0o002, 0o644, id="group-umask"),
        pytest.param(0o777, 0o002, 0o755, id="group-executable"),
    ],
)
def test_copy_uses_current_umask(tmp_path, directory, source_mode, mask, expected):
    source = tmp_path / "source"
    source.mkdir()
    payload = source / "entry"
    payload.write_bytes(b"copied bytes")
    payload.chmod(source_mode)
    destination = tmp_path / "destination"
    previous = os.umask(mask)
    try:
        copy(source if directory else payload, destination)
    finally:
        os.umask(previous)
    result = destination / "entry" if directory else destination
    assert (result.read_bytes(), result.stat().st_mode & 0o777) == (b"copied bytes", expected)


@pytest.mark.parametrize("directory", [pytest.param(False, id="file"), pytest.param(True, id="tree")])
def test_copy_replaces_contents(tmp_path, directory):
    source = tmp_path / "source"
    source.mkdir()
    (source / "entry").write_bytes(b"new")
    destination = tmp_path / "destination"
    destination.write_bytes(b"old")
    copy(source if directory else source / "entry", destination)
    assert (destination / "entry" if directory else destination).read_bytes() == b"new"
