from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
import time
import yaml

from configparser import ConfigParser
from dataclasses import dataclass, field
from pathlib import Path
from pprint import pprint
from typing import Any, Dict, List, Optional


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


@dataclass
class ConfigStoreEntry:
    name: str
    file: str
    type: str


@dataclass
class ServiceConfig:
    service: str
    enabled: bool
    libraries: Optional[List[str]] = field(default_factory=list)
    kwargs: Dict[str, Any] = field(default_factory=dict)

    @staticmethod
    def build(service: str, service_config: Dict) -> ServiceConfig:
        sc = ServiceConfig(service=service, **service_config)
        return sc


@dataclass
class AgentConfig:
    identity: str
    source: str
    libraries: Optional[List[str]] = field(default_factory=list)
    agent_start_time: int = 10
    config: Optional[str | Dict] = None
    config_store: Dict[str, ConfigStoreEntry] = field(default_factory=dict)
    force: bool = False
    priority: int | None = 50
    tag: Optional[str] = None


    def __post_init__(self):
        for config_name in self.config_store.keys():
            self.config_store[config_name] = ConfigStoreEntry(config_name, self.config_store[config_name]['file'],
                                                       self.config_store[config_name].get('type', self.config_store[config_name]['file'].split('.')[-1]))

    @staticmethod
    def build(identity: str, data: Dict) -> AgentConfig:
        ac = AgentConfig(identity=identity, **data)
        return ac


@dataclass
class PlatformConfig:
    address: list[str] = field(default_factory=list) # TODO: Alias vip_address (without disallowing address).
    agent_monitor_frequency: int = 30
    auth_enabled: bool = True
    enable_federation: bool = False
    enable_federation_cache:bool = True
    federation_url: str | None  = None
    federation_cache_limit_gb: float = None
    federation_cache_limit_hours: float = 24
    instance_name: str | None = None
    log_config: str | None = None
    messagebus: str = "zmq"

    verbosity: Optional[str] = None
    agents: List[AgentConfig] = field(default_factory=list)
    services: List[ServiceConfig] = field(default_factory=list)

    @staticmethod
    def normalize_dashes(data: Dict, reverse: bool = False) -> Dict:
        new_dict = {}
        for k, v in data.items():
            new_k = k.replace('_', '-') if reverse else k.replace('-', '_')
            new_dict[new_k] = v
        return new_dict

    @staticmethod
    def build(file: str) -> PlatformConfig:
        file = Path(file)
        if not file.exists():
            raise ValueError("Invalid file specified for PlatformConfig.build")

        contents = yaml.safe_load(file.open().read())
        pprint(contents)

        contents['volttron'] = PlatformConfig.normalize_dashes(data=contents.get('volttron', contents.pop('config', {})))
        pc = PlatformConfig(**contents['volttron'])  # address=vip_address, instance_name=instance_name)

        # if web_params := contents.get('web'):
        #

        for identity, agent_config in contents.get("agents", {}).items():
            print(identity)
            pc.agents.append(AgentConfig.build(identity, agent_config))

        return pc

    def save(self, volttron_config_path: Path):
        logger.debug(f'Saving volttron platform configuration to: {volttron_config_path}')
        volttron_config_parser = ConfigParser()
        volttron_config_parser.add_section('volttron')
        for k, v in self.normalize_dashes(self.__dict__, reverse=True).items():
            if k not in ['agents', 'services'] and v is not None:
                volttron_config_parser.set('volttron', k, str(v))

        if self.services:
            for s in self.services:
                volttron_config_parser.add_section(s.service)
                for k, v in s.kwargs.items():
                    volttron_config_parser.set(s.service, k, str(v))
        volttron_config_parser.write(volttron_config_path.open('w'))


class VolttronThread(threading.Thread):

    def __init__(self, venv_vctl, subprocess_env, verbosity: str = "-v", *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._venv_vctl = venv_vctl
        self._subprocess_env = subprocess_env
        self._verbosity = verbosity
        self._stop_event = threading.Event()
        self.pid_file = Path(os.environ['VOLTTRON_HOME']) / "VOLTTRON_PID"

    def run(self):
        if self.pid_file.exists():
            self.pid_file.unlink()
        start_command = (['volttron', '-L', '/startup/logging_setup.yaml']
                         if self._verbosity is None
                         else ['volttron', self._verbosity])
        self.platform = subprocess.Popen(start_command,
                                    text=True,
                                    stderr=subprocess.STDOUT,
                                    stdout=subprocess.PIPE)
        with Path(f"{os.environ['HOME']}/logs/{os.environ['HOSTNAME']}-volttron.log").open("wt") as fp:
            while self.platform.poll() is None:
                if self._stop_event.is_set():
                    subprocess.run([self._venv_vctl, "shutdown", "--platform"], env=self._subprocess_env)
                    break
                line = self.platform.stdout.readline()
                fp.write(line)
                sys.stdout.write(line)
                fp.flush()
                time.sleep(0.00001)

    def stop(self, reason: str = ''):
        logger.info(f'Stopping VOLTTRON{reason}.')
        self._stop_event.set()
        while True:
            continue_loop = True
            try:
                stdout = subprocess.check_output(
                    [str(self._venv_vctl), "peerlist"], text=True, env=self._subprocess_env, stderr=subprocess.STDOUT
                )
                for line in stdout.split():
                    if "platform.control" not in line:
                        continue_loop = False
                        break
                if not continue_loop:
                    break
                else:
                    logger.info('Waiting for VOLTTRON to shut down.')
                    time.sleep(2)
            except subprocess.CalledProcessError:
                time.sleep(2)
        self.platform.terminate()
        if self.pid_file.exists():
            self.pid_file.unlink()

def start_platform(venv_vctl, subprocess_env, verbosity: str | None = None, reason: str = '') -> VolttronThread:
    my_platform = VolttronThread(venv_vctl, subprocess_env, verbosity=verbosity, daemon=True)
    my_platform.start()

    while True:
        continue_loop = True
        try:
            stdout = subprocess.check_output(
                [str(venv_vctl), "peerlist"], text=True, env=subprocess_env, stderr=subprocess.STDOUT
            )
            for line in stdout.split():
                if "platform.control" in line:
                    continue_loop = False
                    break
            if not continue_loop:
                break
        except subprocess.CalledProcessError:
            logger.info(f'Waiting for VOLTTRON to start{reason}.')
            time.sleep(2)
    return my_platform
