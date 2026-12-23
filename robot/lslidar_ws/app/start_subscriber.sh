#!/bin/bash
set -eo pipefail
export ROS_DOMAIN_ID=99
source /opt/ros/humble/setup.bash
exec python3 /home/jetson/lslidar_ws/app/lidar_subscriber.py "$@"
