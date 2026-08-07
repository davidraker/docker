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

ENV VOLTTRON_USER=$VOLTTRON_USER
ENV VOLTTRON_USER_HOME=$VOLTTRON_USER_HOME
ENV VOLTTRON_DATA_VOLUME=$VOLTTRON_USER_HOME/datavolume
ENV VOLTTRON_HOME="${VOLTTRON_DATA_VOLUME}/${VOLTTRON_HOME_NAME}"
ENV VOLTTRON_VENV="${VOLTTRON_DATA_VOLUME}/${VOLTTRON_VENV_NAME}"
ENV VIRTUAL_ENV="${VOLTTRON_VENV}"
ENV PIP_CACHE_DIR=${VOLTTRON_DATA_VOLUME}/cache
ENV PATH="${VOLTTRON_VENV}/bin:${PATH}"

RUN useradd -m -s /bin/bash ${VOLTTRON_USER}

USER ${VOLTTRON_USER}
WORKDIR ${VOLTTRON_USER_HOME}

VOLUME $VOLTTRON_DATA_VOLUME
RUN mkdir -p $VOLTTRON_HOME
RUN mkdir -p $VOLTTRON_VENV
RUN mkdir -p $PIP_CACHE_DIR
RUN mkdir -p "${VOLTTRON_USER_HOME}/.local"
RUN mkdir -p "${VOLTTRON_USER_HOME}/.config/pip"

RUN python3 -m venv "${VOLTTRON_VENV}"
RUN pip install --upgrade pip
RUN pip install volttron
RUN pip install volttron-platform-lookup

USER root
COPY startup /startup
RUN mv /startup/pip.conf "${VOLTTRON_USER_HOME}/.config/pip"
RUN chown -R "${VOLTTRON_USER}:${VOLTTRON_USER}" /startup
ENTRYPOINT ["/bin/bash", "/startup/entrypoint.sh"]