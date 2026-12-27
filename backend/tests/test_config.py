import os
import subprocess
import sys

import pytest

from app.core.config import BACKEND, ConfigError, load


def test_nothing_secret_has_a_default():
    settings = load({})
    assert settings.admin_key is None and settings.files_root is None
    assert settings.port == 3050


def test_empty_values_count_as_not_set():
    assert load({"ADMIN_API_KEY": " ", "ALLOWED_ROOT_PATH": "", "PORT": ""}) == load({})


@pytest.mark.parametrize("env, says", [
    ({"ADMIN_API_KEY": "short"}, "at least 16"),
    ({"ADMIN_API_KEY": "schlüssel-schlüssel"}, "without accents"),
    ({"PORT": "http"}, "PORT"),
    ({"PORT": "70000"}, "PORT"),
    ({"ALLOWED_ROOT_PATH": "/does/not/exist"}, "ALLOWED_ROOT_PATH"),
])
def test_wrong_values_are_explained(env, says):
    with pytest.raises(ConfigError, match=says):
        load(env)


@pytest.mark.skipif(sys.platform == "win32" or os.environ.get("USER") == "root", reason="needs an account that may not read everything")
def test_a_folder_of_somebody_else(tmp_path):
    (tmp_path / "home/share").mkdir(parents=True)
    (tmp_path / "home").chmod(0)
    try:
        with pytest.raises(ConfigError, match="can open"):
            load({"ALLOWED_ROOT_PATH": str(tmp_path / "home/share")})
    finally:
        (tmp_path / "home").chmod(0o700)


def test_the_program_says_what_is_wrong_and_stops():
    done = subprocess.run([sys.executable, "-m", "app"], cwd=BACKEND, env={**os.environ, "ADMIN_API_KEY": "short"}, capture_output=True, text=True, timeout=30)
    assert done.returncode == 78
    assert "at least 16 characters" in done.stderr and "Traceback" not in done.stderr


def test_all_values(tmp_path):
    settings = load({"HOMELAB_HOSTNAME": "attic", "HOST": "127.0.0.1", "PORT": "8080", "ADMIN_API_KEY": "x" * 16, "ALLOWED_ROOT_PATH": str(tmp_path),
                     "DATA_DIR": str(tmp_path / "d"), "DOCKER_HOST": "tcp://10.0.0.2:2375", "HOST_ROOT": "/host"})
    assert (settings.name, settings.host, settings.port, settings.admin_key) == ("attic", "127.0.0.1", 8080, "x" * 16)
    assert settings.files_root == type(tmp_path)(os.path.realpath(tmp_path))
    assert settings.docker_host == "tcp://10.0.0.2:2375" and settings.host_root.as_posix() == "/host"
