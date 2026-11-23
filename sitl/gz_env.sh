# Source in every terminal used for Gazebo or SITL (MoP 11.2, decision C4). GZ_IP and GZ_PARTITION must match everywhere.
export GZ_VERSION=jetty
export GZ_PARTITION=vnav_gz
export GZ_IP=127.0.0.1
export GZ_SIM_SYSTEM_PLUGIN_PATH=$HOME/ardupilot_gazebo/build:${GZ_SIM_SYSTEM_PLUGIN_PATH:-}
export GZ_SIM_RESOURCE_PATH=$HOME/ardupilot_gazebo/models:$HOME/ardupilot_gazebo/worlds:${GZ_SIM_RESOURCE_PATH:-}
