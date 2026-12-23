# M10P-PHY ROS 2 数据发布与订阅

已部署到 `jetson@192.168.31.167:/home/jetson/lslidar_ws`。

数据链路：雷达 UDP → 镭神 ROS 2 厂商驱动 → ROS 2 话题 → Python 订阅节点。

## 网络与驱动

- 雷达 `192.168.1.200:2369`，接收端 `192.168.1.102:2368`。
- Orin 的 `eno1` 保存 `192.168.4.23/24` 与 `192.168.1.102/24` 两个地址。
- 使用 ROS 2 Humble，`ROS_DOMAIN_ID=99`。
- 厂商源码来自 Orin 桌面的 `镭神激光/3. LSLIDAR_ROS2_V5.2.0_20260112.zip`。
- 解压到独立工作区 `~/lslidar_ws/src`，没有修改手臂工作区。
- 配置文件 `~/lslidar_ws/src/lslidar_driver/config/lslidar_x10.yaml`：型号 `M10P`、网口模式、最大距离 25 米、坐标系 `laser_link`，使用 Orin 系统时钟。
- 厂商解码源码未修改；缺失的 `libpcap0.8-dev` 通过系统配置的 Ubuntu 软件源下载并解包到工作区 `deps/root`，没有全局安装。该目录的 `libpcap.so` 指向系统现有 `libpcap.so.0.8`。

## 话题

| 话题 | 消息类型 | 用途 |
|---|---|---|
| `/x10/scan` | `sensor_msgs/msg/LaserScan` | 二维扫描 |
| `/x10/lslidar_point_cloud` | `sensor_msgs/msg/PointCloud2` | 扫描点云，z=0 |
| `/x10/time_topic` | `std_msgs/msg/Float64` | 扫描时间戳 |

`/x10/motor_control` 是厂商驱动订阅的启停命令入口。本目录的订阅程序不会向它发布命令。

## 在 Orin 上使用

驱动与只读订阅节点已通过用户服务启动。本次未启用开机自启动；重启或用户服务退出后可执行：

```bash
systemctl --user start guohua-lidar.service guohua-lidar-subscriber.service
```

查看后台订阅结果：

```bash
tail -f /home/jetson/lslidar_ws/logs/subscriber.log
```

前台运行一个额外订阅节点：

```bash
bash /home/jetson/lslidar_ws/app/start_subscriber.sh
```

订阅并保存有界验证结果：

```bash
bash /home/jetson/lslidar_ws/app/start_subscriber.sh --duration 10 --json-output /home/jetson/lslidar_ws/check.json
```

程序每 5 秒打印接收计数、平均频率、数据新鲜度与最近距离。收到有效扫描、点云字段和数据长度正确、两种消息坐标系一致且数据未过期时退出码为 0。新程序应在 `on_scan()` 中使用距离，在 `on_cloud()` 中使用点云。

查看或订阅 ROS 2 话题：

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=99
ros2 topic list -t
ros2 topic echo /x10/scan --once --qos-reliability best_effort
```

停止本次添加的数据程序（不发送雷达电机停止命令）：

```bash
systemctl --user stop guohua-lidar-subscriber.service guohua-lidar.service
```

## 验证范围

初次连续 10 秒实机订阅收到 118 帧扫描和 118 帧点云，约 11.7 Hz（包括发现启动耗时），有有效测距、点云字段 x/y/z/intensity 与一致时间戳。最终版本结果见 `live_validation.json`。

这验证数据通路；尚未标定 `laser_link` 到机器人本体的安装位姿，未做测距精度、SLAM 或避障运动验收。点云为二维激光扫描，不是三维多线雷达。

## guohua_sdk launch 接入

新增 `~/guohua_ros2_ws/src/guohua_sdk/launch/lidar.launch.py`，注册 `guohua_sdk` 可执行节点 `lidar_subscriber`。独立入口先启动已有 `guohua-lidar.service`，再启动 launch 管理的 `guohua_lidar_subscriber` 节点，域固定为 99。退出 launch 会停止该订阅节点；后台驱动仍继续发布数据。

`guohua_sdk.launch.py` 已包含雷达入口，默认 `enable_lidar:=true`，可传 `enable_lidar:=false` 关闭；其他组件原有默认行为保持。`lidar_namespace` 默认为 `x10`，修改它只改变订阅目标，不重命名后台驱动话题。

只启动雷达订阅（建议先停止原有后台订阅，避免重复日志）：

```bash
source /opt/ros/humble/setup.bash
source /home/jetson/guohua_ros2_ws/install/setup.bash
export ROS_DOMAIN_ID=99
systemctl --user stop guohua-lidar-subscriber.service
ros2 launch guohua_sdk lidar.launch.py
```

在原有整机启动流程中，使用 `ros2 launch guohua_sdk guohua_sdk.launch.py` 便会包含雷达订阅。整机入口也启动原有其他组件，本次只通过 `--show-args` 检查它的组合参数，没有执行整机启动。

原 SDK 文件备份在 Orin `~/lslidar_ws/sdk_integration_backup_20261109`。独立 launch 实机读取测试通过后，已停止测试 launch 并恢复原有后台订阅服务；使用 launch 时按上述命令切换。
