from __future__ import annotations

import logging
import os
import sys

from pathlib import Path
from time import sleep

from volttron_thread import start_platform

FORMATTER = logging.Formatter(
    fmt="%(asctime)s %(levelname)s %(name)s %(funcName)s:%(lineno)d — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(FORMATTER)
logger.addHandler(console_handler)
logger.propagate = False

if __name__ == "__main__":
    platform_config_file = os.environ.get("PLATFORM_CONFIG", '/platform_config.yml')
    reinit_platform = os.environ.get("REINITIALIZE")
    volttron_version = os.environ.get("VOLTTRON_VERSION")
    pip_cache_dir = os.environ.get("PIP_CACHE_DIR")
    volttron_home = os.environ.get("VOLTTRON_HOME")
    config_dir = os.environ.get("CONFIG")

    env_dir = os.environ.get("VOLTTRON_VENV")
    if not env_dir:
        raise ValueError("Invalid $VOLTTRON_VENV directory specified")
    venv_bin_dir = Path(env_dir).joinpath("bin")
    venv_python = venv_bin_dir.joinpath("python")
    venv_pip = venv_bin_dir.joinpath("pip")
    venv_vctl = venv_bin_dir.joinpath("vctl")
    # Initialize subprocess environment early so start_platform() has access to it
    subprocess_env = os.environ.copy()
    subprocess_env["PATH"] = f"{venv_bin_dir}:{subprocess_env.get('PATH', '')}"
    subprocess_env["VIRTUAL_ENV"] = env_dir

    platform = start_platform(venv_vctl, subprocess_env, "-v")
    try:
        print("Running VOLTTRON... Press Ctrl+C to stop.")
        while True:
            sleep(0.1)
    except KeyboardInterrupt:
        platform.stop()
        print("\nProgram stopped safely by the user.")