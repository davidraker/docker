from __future__ import annotations

import logging
import os
import subprocess
import shutil
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from pprint import pprint
from shutil import copy
from time import sleep
from typing import Any, Callable, Dict, Iterable, List, Optional

import yaml


from volttron_thread import PlatformConfig, start_platform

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

    platform_config_file = os.environ.get("PLATFORM_CONFIG")
    reinit_platform = os.environ.get("REINITIALIZE")
    volttron_version = os.environ.get("VOLTTRON_VERSION")
    pip_cache_dir = os.environ.get("PIP_CACHE_DIR")
    volttron_home = os.environ.get("VOLTTRON_HOME")

    env_dir = os.environ.get("VOLTTRON_VENV")
    if not env_dir:
        raise ValueError("Invalid $VOLTTRON_VENV directory specified")

    def get_path_from_home(path: str = ""):
        """Return a subpath from VOLTTRON_HOME"""
        if not path:
            return f"{volttron_home}"
        return f"{volttron_home}/{path}"

    def exec(cmd: List[str]):
        """Execute a command using Popen and write out stdout and stderr to sys.stdout"""

        process = subprocess.Popen(cmd,
                                   text=True,
                                   stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT)
        while process.poll() is None:
            line = process.stdout.readline()
            sys.stdout.write(line)
            time.sleep(0.1)
        if process.returncode != 0:
            sys.exit(process.returncode)

    # Only create a new virtual env if we need it.
    if not venv_python.exists():
        logger.info('Building virtual environment')
        sys.stdout.write("Building virtual environment\n")
        cmd = ["python", "-m", "venv", env_dir]
        exec(cmd)

    # Make sure our executable is the one in the virtual environment.
    sys.executable = Path(env_dir).joinpath("bin/python")

    os.makedirs(get_path_from_home(), exist_ok=True)

    # Determine if we need to install volttron into the container.
    initialize_volttron = get_path_from_home("initialize_volttron")
        
    if not Path(initialize_volttron).exists():
        sys.stdout.write("Installing volttron\n")
        cmd = ["pip", "install", "volttron", "--upgrade"]
        exec(cmd)
        Path(initialize_volttron).write_text("Initialized")

    if not platform_config_file:
        platform = start_platform("-v")

    else:

        if not Path(platform_config_file).exists():
            raise ValueError(
                f"PLATFORM_CONFIG file not found {platform_config_file} did you mount properly.")

        initialized_file = Path(get_path_from_home('initialized'))
        if initialized_file.exists() and not reinit_platform:
            sys.exit(0)

        platform_config = PlatformConfig.build(platform_config_file)
        libs_needed = set()
        for s in platform_config.services:
            libs_needed.update(s.libraries)

        for a in platform_config.agents:
            libs_needed.update(a.libraries)

        if libs_needed:
            sys.stdout.write("Installing Libraries\n")
            sys.stdout.write("\n".join(libs_needed))
            cmd = ["pip", "install"]
            cmd.extend(libs_needed)
            exec(cmd)

        if platform_config.services:
            service_config_path = Path(f"{os.environ['VOLTTRON_HOME']}/service_config.yml")
            os.makedirs(service_config_path.parent, exist_ok=True)
            service_dict = {}
            for s in platform_config.services:
                service_dict[s.service] = {}
                service_dict[s.service]['kwargs'] = s.kwargs
                service_dict[s.service]['enabled'] = s.enabled

            yaml.safe_dump(service_dict, service_config_path.open('wt'))
            
        # start the platform to install agents
        platform = start_platform(platform_config.verbosity)

        if platform_config.agents:

            print("Installing agents.")

            for agent in platform_config.agents:
                sys.stdout.write(f"Installing agent {agent.identity}\n")
                config_pth = ""
                if isinstance(agent.config, str):
                    config_pth = Path(f"/config/{agent.config}")

                install_cmd = [
                    "vctl", "install", "--vip-identity", agent.identity, "--force", "--enable",
                    "--start"
                ]

                if not isinstance(config_pth, str) and config_pth.exists():
                    install_cmd.extend(["--agent-config", str(config_pth)])

                install_cmd.append(agent.source)

                subprocess.check_call(install_cmd)
                #exec(install_cmd)

                if agent.config_store:
                    for name, entry in agent.config_store.items():
                        file = Path(f"/config/{entry.file}")
                        if not file.exists():
                            raise ValueError(
                                f"Missing agent config_store file for {agent.identity} {file}")
                        config_store_cmd = [
                            "vctl", "config", "store", agent.identity, name,
                            str(file)
                        ]
                        if entry.type:
                            config_store_cmd.append(entry.type)

                        subprocess.check_call(config_store_cmd)

            initialized_file.open("wt").write("")

    # Keep running until someone shuts it down.
    platform.join()