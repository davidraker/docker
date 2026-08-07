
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
    if [[ -f /startup/pre-setup-hook.sh ]]; then
     echo "Running pre-setup-hook.sh before setup-platform.py"
      source /startup/pre-setup-hook.sh
      pre_setup_return=$?
      if [[ $pre_setup_return -ne 0 ]]; then
       echo "error running pre-setup-hook.sh"
       exit $pre_setup_return
     fi
    else
      echo "No pre-setup-hook.sh found, skipping."
    fi
    runuser -u "${VOLTTRON_USER}" -- python /startup/setup-platform.py || true
fi

if [[ -f /startup/pre-startup-hook.sh ]]; then
    echo "Running pre-startup-hook.sh before launching VOLTTRON"
    source /startup/pre-startup-hook.sh
    pre_startup_return=$?
    if [[ $pre_startup_return -ne 0 ]]; then
      echo "error running pre-startup-hook.sh"
      exit $pre_startup_return
    fi
else
    echo "No pre-startup-hook.sh found, skipping."
fi

if [ ! "$@" ]
then
    exec runuser -u "${VOLTTRON_USER}" -- python /startup/run_volttron.py || true
else
    exec runuser -u "${VOLTTRON_USER}" -- "$@"
fi
