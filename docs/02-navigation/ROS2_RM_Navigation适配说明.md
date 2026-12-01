# ROS2_RM_Navigation 适配说明（museum_test_v1）

**日期**：2026-12-01
**适配对象**：[laohao78/ROS2_RM_Navigation](https://github.com/laohao78/ROS2_RM_Navigation)（MIT，ROS 2 Humble + Nav2 + FAST_LIO/Point_LIO）
**输入数据**：B 线 01 阶段实机建图产物 `museum_test_v1`（见 [B线交付说明](B线交付说明.md)）

---

## 一、结论先说

**框架本身不需要改代码**，它的设计就是"地图按 `world` 参数切换"。我们只需要按其约定放文件 + 改实车参数。

适配已在本地克隆仓库完成并提交（commit `0d37be7`）：

| 改动 | 文件 |
| --- | --- |
| 新增点云地图 | `src/rm_nav_bringup/PCD/museum_test_v1.pcd` |
| 新增栅格地图 | `src/rm_nav_bringup/map/museum_test_v1.pgm` + `.yaml` |
| 雷达 IP | `src/rm_nav_bringup/config/reality/MID360_config.json` |
| 地面分割高度 | `src/rm_nav_bringup/config/reality/segmentation_real.yaml` |

---

## 二、`world` 参数驱动的三份文件

这是理解整个适配的关键（`bringup_real.launch.py` 第 48/54/59 行）：

```python
slam_toolbox_map_dir = <bringup>/map/{world}          → map/{world}.data + .posegraph
nav2_map_dir         = <bringup>/map/{world}.yaml     → map/{world}.pgm + .yaml
icp_pcd_dir          = <bringup>/PCD/{world}.pcd      → PCD/{world}.pcd
```

**三份文件的文件名前缀必须完全一致**。传 `world:=museum_test_v1` 即同时生效。

---

## 三、定位方式的硬限制（最容易踩的坑）

| `localization:=` | 依赖 | 我们的 `museum_test_v1` | 说明 |
| --- | --- | --- | --- |
| `slam_toolbox` | `map/{world}.data` + `.posegraph` | ❌ **不可用** | GLIM dump 不是 slam_toolbox 序列化格式，无法生成 |
| `amcl` | `map/{world}.pgm` + `.yaml` | ✅ | 同时起 `map_server` |
| `icp` | `PCD/{world}.pcd` | ✅ | 同时起 `map_server` |

> 用 `slam_toolbox` 会直接起不来——它要靠 posegraph 重建地图，而我们给不出。
> 若要长期用 `slam_toolbox`，需在实车上用 slam_toolbox 现跑一遍建图并保存。

---

## 四、启动命令

### 已知地图导航（推荐先跑 icp）

```bash
ros2 launch rm_nav_bringup bringup_real.launch.py \
    world:=museum_test_v1 \
    mode:=nav \
    lio:=fastlio \
    localization:=icp \
    lio_rviz:=False \
    nav_rviz:=True
```

### 用 amcl

```bash
ros2 launch rm_nav_bringup bringup_real.launch.py \
    world:=museum_test_v1 \
    mode:=nav \
    lio:=fastlio \
    localization:=amcl \
    lio_rviz:=False \
    nav_rviz:=True
```

### 先不加载地图，只验证雷达与 LIO

```bash
ros2 launch rm_nav_bringup bringup_real.launch.py \
    world:=museum_test_v1 mode:=mapping lio:=fastlio \
    lio_rviz:=True nav_rviz:=False
```

---

## 五、本次改动的具体参数

### 1. `config/reality/MID360_config.json`

| 项 | 原值 | 新值 | 理由 |
| --- | --- | --- | --- |
| `host_net_info` 4 处 IP | `192.168.2.50` | `192.168.1.60` | 本机桥接网段 |
| `lidar_configs[0].ip` | `192.168.2.103` | `192.168.1.102` | 本台 MID-360 的静态 IP |
| `extrinsic_parameter.roll` | `180.0` | `0.0` | **必须与生成 PCD 时的驱动配置一致** |
| `extrinsic_parameter.yaw` | `-90.0` | `0.0` | 同上 |

> **注意**：`extrinsic_parameter` 是驱动对点云的旋转补偿。原仓库设 `roll=180` 是因为他们的雷达倒装。
> 我们的 PCD 是在 `roll=0` 下采集的，**这里若留 180，点云会上下颠倒，与 PCD 完全对不上**。
> 如果实车上雷达确实倒装，要把 PCD 一起翻转，不能只改一侧。

### 2. `config/reality/segmentation_real.yaml`

| 项 | 原值 | 新值 |
| --- | --- | --- |
| `sensor_height` | `0.73` | `1.2` |

依据：`museum_test_v1` 的坐标系里 Z=0 是雷达运动平面，地面在 **-1.2 m**（由墙面点下边界推断，精度约 ±10 cm）。
`linefit_ground_segmentation` 用这个值区分地面与障碍物，**填错会把墙当地面（无避障）或把地板当障碍（无法移动）**。

---

## 六、还需要按实车确认的三项（我没法替你定）

| 参数 | 文件 | 当前值 | 需要你填 |
| --- | --- | --- | --- |
| `base_link2livox_frame` | `config/reality/measurement_params_real.yaml` | `xyz "0.0 0.0 0.0"` / `rpy "0.0 0.0 0.0"` | 雷达到车体中心的真实偏移 |
| `robot_radius` | `config/reality/nav2_params_real.yaml` | `0.43` | 实车外接圆半径 |
| `sensor_height` | `config/reality/segmentation_real.yaml` | `1.2` | 实车上雷达的真实离地高度 |

> 这三项直接决定 TF 是否正确、碰撞是否安全、地面分割是否准确。
> **`robot_radius` 和 `sensor_height` 填错的表现分别是"贴墙撞"和"地面变成障碍/墙面消失"。**

---

## 七、两个 driver 的话题差异（排查用）

本仓库的 `livox_ros_driver2` 是**改造过的 fork**，`lddc.cpp` 里同时发布两路：

```
/livox/lidar              → livox_ros_driver2/msg/CustomMsg
/livox/lidar/pointcloud   → sensor_msgs/msg/PointCloud2   ← segmentation 用的是这个
```

而官方 `livox_ros_driver2` 在 `xfer_format=0` 时把 PointCloud2 直接发在 `/livox/lidar`。

本仓库 `xfer_format = 4`（AllMsg，全部格式都发），所以两路都有，**不需要改**。
但**如果换回官方驱动，必须把 `segmentation_real.yaml` 的 `input_topic` 改成 `/livox/lidar`**，否则地面分割收不到数据，Nav2 完全没有障碍物。

其余话题链（已验证一致）：

```
/livox/lidar/pointcloud → 地面分割 → /segmentation/obstacle
                                    → pointcloud_to_laserscan → /scan
/segmentation/obstacle → 局部代价地图 (livox_mark/livox_clear)
/scan                  → 全局代价地图 + AMCL
```

---

## 八、地图质量与已知问题

生成的栅格图 `map/museum_test_v1.pgm` 指标：

| 项 | 值 |
| --- | --- |
| 尺寸 | 511 × 364 格（25.5 × 18.2 m） |
| 分辨率 | 0.05 m |
| origin | (-4.45, -14.20, 0) |
| 占据 / 自由 / 未知 | 20264 / 133105 / 32635 |

**与仓库自带 RMUC 图的差距（需知悉，不阻塞验证）**：

1. **墙体偏厚且带散点** —— 来自 0.05 m 体素 + 配准残差；RMUC 是 slam_toolbox 出的干净细线
2. **方向是斜的** —— GLIM 的 map 系取首次观测时的航向，未做主轴对齐
3. **有未知区** —— `205` 灰在 trinary 模式下 `p = 1 - 205/255 = 0.196 < free_thresh 0.25`，会被判成**自由**，不会挡路

**剔除操作者自回波**：原始点云中 35.7% 的点位于轨迹 0.3 m 以内（手持者/设备），
建图时按"距轨迹 0.7 m 内剔除"过滤掉 68.1% 的高度带点，否则轨迹上每个栅格都会变成障碍，自由空间无法生长。

---

## 九、验证清单

```bash
# 1) 编译
cd ~/ROS2_RM_Navigation && colcon build --symlink-install && source install/setup.bash

# 2) 雷达是否通
ip -br addr | grep 192.168.1
ros2 topic hz /livox/lidar/pointcloud        # 应约 10 Hz

# 3) 地图是否能被 map_server 加载
ros2 run nav2_map_server map_server --ros-args \
  -p yaml_filename:=$HOME/ROS2_RM_Navigation/src/rm_nav_bringup/map/museum_test_v1.yaml
# 期望日志: "Loading map ... museum_test_v1.pgm" 且无 error

# 4) TF 链是否完整（应有 map→odom→base_link→livox_frame）
ros2 run tf2_tools view_frames

# 5) 导航
ros2 launch rm_nav_bringup bringup_real.launch.py \
    world:=museum_test_v1 mode:=nav lio:=fastlio localization:=icp
```

---

## 十、和原项目工程规则的关系

原项目规则要求 **"程序与启动配置里不写死区域名、地图 ID 或绝对路径，换图只改 `map_id`/版本或数据集路径"**。

这个框架**本来就满足**——`world` 是 launch 参数，三份文件按前缀匹配。所以：

- 不要修改 `world` 的默认值（`'328'` 是他们的地图）
- 新增地图 = 放三个同名文件 + 传 `world:=<新名字>`
- **不需要**在 launch 或 config 里写任何 `museum_test_v1` 字样
