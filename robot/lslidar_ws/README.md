# lslidar_ws —— 镭神 M10P 雷达驱动（从 Jetson 实机拷出）

从实机 `~/lslidar_ws` 完整拷出的 M10P 驱动工作空间（2026-12-23）。
厂商源码 `LSLIDAR_ROS2_V5.2.0` **未修改**；`app/` 是实机上的启动脚本与只读诊断节点。

```
robot/lslidar_ws/
├── src/
│   ├── lslidar_driver/      厂商 ROS 2 驱动（C++ / ament_cmake，v5.2.0）
│   └── lslidar_msgs/        厂商消息定义
├── app/
│   ├── start_driver.sh      实机 systemd 单元调用的启动脚本
│   ├── start_subscriber.sh
│   ├── lidar_subscriber.py  只读诊断订阅节点
│   └── README.md            实机部署时的说明（快照）
└── docs/
    ├── live_validation.json   实机验证结果
    └── sdk_launch_validation.log
```

## 配置（`src/lslidar_driver/config/lslidar_x10.yaml`）

| 参数 | 值 |
| --- | --- |
| `lidar_type` / `lidar_model` | `X10` / `M10P` |
| `device_ip` | `192.168.1.200` |
| `msop_port` / `difop_port` | 2368 / 2369 |
| `frame_id` | `laser_link` |
| `pointcloud_topic` | `lslidar_point_cloud` |
| `laserscan_topic` | `scan` |
| 量程 | 0.15 ~ 25.0 m |

`frame_id` 是 `laser_link`，**尚未标定到机器人本体的安装位姿**；点云是单线二维扫描（z=0）。

## 话题（命名空间 `/x10`，`ROS_DOMAIN_ID=99`）

| 话题 | 类型 |
| --- | --- |
| `/x10/scan` | `sensor_msgs/msg/LaserScan` |
| `/x10/lslidar_point_cloud` | `sensor_msgs/msg/PointCloud2`（`x y z intensity`） |
| `/x10/time_topic` | `std_msgs/msg/Float64` |

`guohua_sdk` 的 `lidar_subscriber` 订阅的就是这两个话题，见 `robot/robot_driver_ws/src/guohua_sdk/guohua_sdk/lidar_subscriber.py`。

## 启动（实机上）

驱动由 systemd 用户单元 `guohua-lidar.service` 拉起，调 `app/start_driver.sh`：

```bash
systemctl --user start guohua-lidar.service
```

`app/start_driver.sh` 里用的是实机绝对路径 `/home/jetson/lslidar_ws/...`，
在别的目录重新编译后需相应调整。

手动等价：

```bash
source /opt/ros/humble/setup.bash
source ~/lslidar_ws/install/setup.bash
export ROS_DOMAIN_ID=99
ros2 run lslidar_driver lslidar_driver_node --ros-args \
  -r __ns:=/x10 \
  --params-file ~/lslidar_ws/src/lslidar_driver/config/lslidar_x10.yaml
```

## 编译

```bash
cd robot/lslidar_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
```

依赖 `rclcpp`、`sensor_msgs`、`pcl_conversions`、`libpcap` 等（见 `src/lslidar_driver/package.xml`）。
实机上 `libpcap0.8-dev` 是解包到 `~/lslidar_ws/deps/root` 的（没有全局装），重新编译时注意这一点。

## 验证（实机 2026-11 记录，见 `docs/live_validation.json`）

- 约 12 Hz（`scan` 72 帧 / 6 s，`cloud` 71 帧 / 6 s）
- `LaserScan`：1667 bins，882 个有效测距，0.15 ~ 19.1 m
- `PointCloud2`：886 点，`x y z intensity`，`point_step=32`，`layout_valid=true`
- 两种消息 `frame_id` 一致（`laser_link`）

## 已知限制

- `laser_link` → 机器人本体的安装外参未标定
- 未做测距精度、SLAM 或避障运动验收
- `app/README.md` 是实机部署快照，里面的 IP（`192.168.31.167`）与旧工作空间名
  （`~/guohua_ros2_ws`）已过时
