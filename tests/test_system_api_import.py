"""Regression test for the system router's standalone import contract."""
import subprocess
import sys


def test_system_api_router_imports_without_loading_main():
    code = (
        "from app.constants import APP_VERSION; "
        "from app.system_api import status; "
        "assert status()['app_version'] == APP_VERSION; "
        "print('system-router-import-ok')"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "system-router-import-ok" in result.stdout
