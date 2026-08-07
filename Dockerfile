FROM python:3.11-slim AS volttron_base

SHELL [ "bash", "-c" ]

RUN apt-get update && apt-get install -y \
    build-essential \
    openssl \
    libssl-dev \
    libevent-dev

ARG VOLTTRON_USER=volttron
ARG VOLTTRON_USER_HOME="/home/${VOLTTRON_USER}"
ARG VOLTTRON_HOME_NAME=volttron_home
ARG VOLTTRON_VENV_NAME=venv

RUN adduser --disabled-password --gecos "" volttron
ENV VOLTTRON_DATA_VOLUME=/home/volttron/datavolume
ENV VOLTTRON_HOME=${VOLTTRON_DATA_VOLUME}/volttron_home
ENV VOLTTRON_VENV=${VOLTTRON_DATA_VOLUME}/venv
ENV PIP_CACHE_DIR=${VOLTTRON_DATA_VOLUME}/cache

USER volttron
WORKDIR /home/volttron

VOLUME $VOLTTRON_DATA_VOLUME
RUN mkdir -p $VOLTTRON_HOME && \
    mkdir -p $VOLTTRON_VENV && \
    mkdir -p $PIP_CACHE_DIR && \
    mkdir -p /home/volttron/.local && \
    mkdir -p /home/volttron/.config/pip

ENV PATH="${VOLTTRON_VENV}/bin:${PATH}"
USER root
COPY startup /startup
RUN mv /startup/pip.conf /home/volttron/.config/pip
RUN chown volttron:volttron /startup
ENTRYPOINT ["/bin/bash", "/startup/entrypoint.sh"]