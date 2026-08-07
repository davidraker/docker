
set -eu

if [ ! -d "$VOLTTRON_HOME" ]
then
    mkdir -p "$VOLTTRON_HOME"
fi

if [ ! -d "$VOLTTRON_VENV" ]
then
    mkdir -p "$VOLTTRON_VENV"
fi

chown -R "${VOLTTRON_USER}:${VOLTTRON_USER}" "$VOLTTRON_DATA_VOLUME"

export HOME="${VOLTTRON_USER_HOME}"
cd "${VOLTTRON_USER_HOME}"

REINITIALIZE="${REINITIALIZE:=0}"

if [ "$REINITIALIZE" != 0 ]
then
    if [ -d "${VOLTTRON_HOME}" ]
    then
        echo "Reinitializing"
        rm -rf "${VOLTTRON_HOME}"
    fi
fi


if [ ! -f "$VOLTTRON_HOME/initialized" ]
then
    #su -m volttron -c "python /startup/setup-platform.py"
    exec runuser -u volttron -- python /startup/setup-platform.py
fi


if [ ! "$@" ]
then
    exec runuser -u "${VOLTTRON_USER}" -- python /startup/run_volttron.py || true
else
    exec runuser -u "${VOLTTRON_USER}" -- "$@"
fi