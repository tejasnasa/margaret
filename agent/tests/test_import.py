from margaret_agent import __version__
from margaret_agent.__main__ import main


def test_package_exports_version() -> None:
    assert __version__ == "0.1.0"


def test_check_command_loads_configuration() -> None:
    assert main(["--check"]) == 0
