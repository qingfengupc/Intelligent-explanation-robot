#!/bin/bash
set -eo pipefail
export ROS_DOMAIN_ID=99
source /opt/ros/humble/setup.bash
source /home/jetson/lslidar_ws/install/setup.bash
exec ros2 run lslidar_driver lslidar_driver_node --ros-args \
  -r __ns:=/x10 \
  --params-file /home/jetson/lslidar_ws/src/lslidar_driver/config/lslidar_x10.yaml
