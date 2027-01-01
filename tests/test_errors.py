import pytest

from fnox_py.errors import FnoxCommandError, FnoxError, FnoxNotFoundError, FnoxTimeoutError


def test_inheritance_hierarchy() -> None:
    assert issubclass(FnoxNotFoundError, FnoxError)
    assert issubclass(FnoxNotFoundError, FileNotFoundError)
    assert issubclass(FnoxCommandError, FnoxError)
    assert issubclass(FnoxTimeoutError, FnoxError)


def test_command_error_attributes() -> None:
    err = FnoxCommandError(1, "out", "err msg", ["fnox", "get", "KEY"])
    assert err.returncode == 1
    assert err.stdout == "out"
    assert err.stderr == "err msg"
    assert err.cmd == ["fnox", "get", "KEY"]
    assert "exit code 1" in str(err)


@pytest.mark.parametrize("stderr", ["", "sensitive-stderr"])
def test_command_error_hides_output(stderr: str) -> None:
    err = FnoxCommandError(2, "sensitive-output", stderr, ["fnox", "sensitive-arg"])
    if "sensitive" in str(err) or "sensitive" in repr(err):
        pytest.fail("command error discloses arguments or output")
