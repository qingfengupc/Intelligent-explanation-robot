# take/：从 ROS2_RM_Navigation 筛出的可复用件

来源：`github.com/laohao78/ROS2_RM_Navigation` @ 0c682e3b（顶层 MIT，2026-04-23 末次推送）。
体积：本目录约 17MB，原仓 341MB（剔除 RM 赛场 world/STL、GIF、PCD、posegraph 与 GPL 组件）。

## 1 四个包（建议落到 `src/rm_nav/`）

| 目录 | 包名 | 许可 | 用途 |
|---|---|---|---|
| livox_laser_simulation_RO2 | ros2_livox_simulation | MIT (c) 2023 Ricardo Casimiro | Gazebo 仿真 MID-360：发 `<topic>`(CustomMsg,10Hz) + `<topic>/pointcloud`(PointCloud2,10Hz) |
| pointcloud_to_laserscan | pointcloud_to_laserscan | BSD | 3D 点云 → `/scan` |
| linefit_ground_segmentation_ros2 | linefit_ground_segmentation + _ros | BSD-3 | 地面分割 → `/segmentation/obstacle` |
| imu_complementary_filter | imu_complementary_filter | BSD | MID-360 内置 IMU 姿态融合 |

## 2 已做本地适配（4 处，均已在文件内注释标出）

1. `livox_laser_simulation_RO2/CMakeLists.txt:22,44-45`：原先硬编码 `libprotobuf.so.9` / `libboost_chrono.so.1.71.0`（Ubuntu 18.04 / protobuf 3.0 时代的 soname，22.04 上必然链接失败）→ 改为 `find_package(Protobuf REQUIRED)` + `${Protobuf_LIBRARIES}` + `Boost::chrono`。
2. `urdf/mid360.xacro:31`：原视觉 `<mesh filename="model://mid360.stl">`（需 `~/.gazebo/models/mid360/`，且该 STL 来自 RM 仓库资产）→ 改为无外部依赖的 cylinder(r0.045,h0.065)。
3. `urdf/mid360.xacro` sensor `<visualize>true` → false（3 万条射线在视口里绘制会明显掉帧）。
4. `samples=30000` 处加注释：CPU 实时率不足可降到 12000，或 `downsample` 调 2。

## 3 依赖

- apt：`ros-humble-gazebo-ros-pkgs`、Gazebo Classic 11、libprotobuf-dev、libboost-dev
- 已有/源码：`livox_ros_driver2`（本插件依赖其 `CustomMsg` 消息类型；你的 MID-360 + GLIM 链路应已构建）

## 4 构建

```bash
colcon build --symlink-install --packages-select \
  ros2_livox_simulation pointcloud_to_laserscan \
  linefit_ground_segmentation linefit_ground_segmentation_ros imu_complementary_filter
```

## 5 接入（与真实雷达共用同一话题契约）

```xml
<xacro:include filename="$(find ros2_livox_simulation)/urdf/mid360.xacro"/>
<xacro:mid360 name="livox_frame" topic="/livox/lidar">
  <origin xyz="0.12 0 0.175" rpy="0 0 0"/>
</xacro:mid360>
```

期望话题：`/livox/lidar`（CustomMsg, 10Hz）、`/livox/lidar/pointcloud`（PointCloud2, 10Hz）。

感知链：`pointcloud → linefit(/segmentation/obstacle) → pointcloud_to_laserscan(/scan)`

参数（源自 reference/config/simulation/）：
- segmentation_sim.yaml：`sensor_height: 0.275`（仿真值，实机必须实测）、`max_dist_to_line: 0.1`、`min_slope/max_slope: ∓0.4`、`r_min/r_max: 0.2/50`、`n_bins 120 / n_segments 360`
- pointcloud_to_laserscan（见 reference/launch/processing.launch.py:58-77）：`target_frame livox_frame`、`min_height -1.0`、`max_height 0.1`、`angle_increment 0.0043`、`range 0.45–10`、`use_inf true`、`transform_tolerance 0.01`

## 6 与 GLIM / 实机的关系

- 仿真用本包；实机同一组话题由 livox_ros_driver2 发布 → p2l / linefit / Nav2 配置在仿真与实机通用。
- 建图（GLIM 1.2.2，离线）与导航（LIO 出 odom→base_link + AMCL/slam_toolbox 出 map→odom）**分时**，不要同时跑 GLIM 与 LIO（抢 `/livox/lidar` 与 TF）。
- reference/config/reality/MID360_config.json 的 `extrinsic_parameter` 与 measurement_params_real.yaml 的 `base_link2livox_frame` 是同一外参的两种写法，必须一致。

## 7 仍需自己补的（否则"能跑"≠"能导航"）

1. 差速底盘 URDF + `libgazebo_ros_diff_drive.so`（上游用 `libgazebo_ros_planar_move.so` 全向移动，会绕过轮子物理）。
2. 局部 costmap 加 STVL（上游只在全局层挂 STVL）。
3. 差速参数化：AMCL `robot_model_type` DiffMotionModel、删 vy 相关、footprint 0.5×0.4、max_vel 0.6 / acc 0.5、`yaw_goal_tolerance 0.2`、`min_obstacle_dist 0.35`、`sim_time 2.0`、recoveries → behavior_server。
