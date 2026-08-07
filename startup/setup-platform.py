from __future__ import annotations

import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import List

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
                                   stderr=subprocess.STDOUT,
                                   env=subprocess_env)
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
    sys.executable = str(venv_python)

    os.makedirs(get_path_from_home(), exist_ok=True)
    # Determine if we need to install volttron into the container.
    initialize_volttron = get_path_from_home("initialize_volttron")
    if not Path(initialize_volttron).exists():
        sys.stdout.write("Installing volttron\n")
        cmd = [str(venv_pip), "install", "volttron", "--upgrade"]
        exec(cmd)
        Path(initialize_volttron).write_text("Initialized")

    if not platform_config_file:
        platform = start_platform(venv_vctl, subprocess_env, "-v", reason=' to setup platform')

    else:
        if not Path(platform_config_file).exists():
            raise ValueError(
                f"PLATFORM_CONFIG file not found {platform_config_file} did you mount properly.")

        initialized_file = Path(get_path_from_home('initialized'))
        if initialized_file.exists() and not reinit_platform:
            sys.exit(0)
        platform_config = PlatformConfig.build(platform_config_file)
        libs_needed = set()
        # for s in platform_config.services:
        #     libs_needed.update(s.libraries)

        for a in platform_config.agents:
            libs_needed.update(a.libraries)

        # if platform_config.services:
        #     service_config_path = Path(f"{os.environ['VOLTTRON_HOME']}/service_config.yml")
        #     os.makedirs(service_config_path.parent, exist_ok=True)
        #     service_dict = {}
        #     for s in platform_config.services:
        #         service_dict[s.service] = {}
        #         service_dict[s.service]['kwargs'] = s.kwargs
        #         service_dict[s.service]['enabled'] = s.enabled
        #
        #     yaml.safe_dump(service_dict, service_config_path.open('wt'))
            
        # start the platform to install agents
        platform = start_platform(venv_vctl, subprocess_env, platform_config.verbosity)
        if libs_needed:
            sys.stdout.write("Installing Libraries\n")
            sys.stdout.write("\n".join(libs_needed))
            for lib in libs_needed:
                cmd = [str(venv_vctl), "install-lib", lib]
                exec(cmd)

        if platform_config.agents:

            print("Installing agents.")

            for agent in platform_config.agents:
                sys.stdout.write(f"Installing agent {agent.identity}\n")
                config_pth = ""
                if isinstance(agent.config, str):
                    config_pth = Path(f"{config_dir}/{agent.config}")

                install_cmd = [
                    str(venv_vctl), "install", "--vip-identity", agent.identity]
                if agent.priority and agent.priority != 'None':
                    install_cmd.extend(["--priority", str(agent.priority)])
                install_cmd.extend(["--agent-start-time", str(agent.agent_start_time)])
                if agent.tag:
                    install_cmd.extend(["--tag", agent.tag])

                if not isinstance(config_pth, str) and config_pth.exists():
                    install_cmd.extend(["--agent-config", str(config_pth)])

                if agent.force:
                    install_cmd.append("--force")

                install_cmd.append(agent.source)

                subprocess.check_call(install_cmd, env=subprocess_env)
                #exec(install_cmd)

                if agent.config_store:
                    for name, entry in agent.config_store.items():
                        file = Path(f"{config_dir}/{entry.file}")
                        if not file.exists():
                            raise ValueError(
                                f"Missing agent config_store file for {agent.identity} {file}")
                        config_store_cmd = [
                            str(venv_vctl), "config", "store", agent.identity, name,
                            str(file)
                        ]
                        if entry.type:
                            match entry.type:
                                case 'csv':
                                    entry_type = '--csv'
                                case '--csv':
                                    entry_type = '--csv'
                                case _:
                                    entry_type = '--json'
                            config_store_cmd.append(entry_type)

                        subprocess.check_call(config_store_cmd, env=subprocess_env)

    initialized_file.open("wt").write("")

    # Keep running until someone shuts it down.
    platform.stop(reason=' to finish platform setup')
