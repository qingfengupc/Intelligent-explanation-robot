# 02 适配度与差距：ROS2_RM_Navigation vs 博物馆讲解机器人（静态分析，未编译/未运行 ROS）

**结论：RM 仓库可当“架构模板”，不能直接跑。** 感知→LIO→地面分割→2D/3D 代价地图→Nav2→底盘 主干完整，但底盘、URDF、仿真世界、串口驱动与参数全是 RoboMaster 全向车/RM 赛场特化；可“借架构、换底盘/地图/世界”。RM 只有标准 Nav2 配置（Navfn+TEB），无原创导航算法，不能算算法改进起点。

## 1. 数据流与 TF 链（RM 现状）
Livox MID-360 → livox_ros_driver2（/livox/lidar、/livox/imu）→ imu_complementary_filter（/imu/data）→ FAST_LIO/Point_LIO（/Odometry + lidar_odom→base_link）→ linefit 地面分割 + pointcloud_to_laserscan（target_frame=livox_frame → /scan）→ Nav2（全局 static+STVL，局部 obstacle；Navfn+TEB+costmap_converter）→ /cmd_vel → fake_vel_transform → /cmd_vel_chassis → rm_serial_driver（13B 帧）→ 下位机。
TF：map→odom（slam_toolbox/AMCL/ICP 校正，1.7-4.1 Hz）→ lidar_odom（静态恒等 TF）→ base_link（LIO，5.5-9.4 Hz）；base_link→livox_frame 静态。
证据：FAST_LIO/src/laserMapping.cpp:634-635（lidar_odom→livox_frame）、651-680（lidar_odom→base_link）；TF/*.gv 实测；odom 只是 lidar_odom 的别名（launch 静态 TF 拼接）。

## 2. GLIM 与 FAST_LIO/Point_LIO 分工（P0 决策）
- 冲突：三者都吃 /livox/lidar+/livox/imu、都发里程计与 TF；同机同跑会抢话题、TF 冲突（GLIM 发 livox_frame，LIO 发 lidar_odom→base_link）。
- 建议：GLIM 仅离线建图+2D 栅格生产（用户 A 线已完成：277 s 数据/约 50 s、177 子图/5.89M 点，README.md:23）；运行时用 FAST_LIO 供 odom、AMCL 供 map→odom（静态地图首选）。GLIM 世界系与 pgm 只需一次性原点/初始位姿对齐，不引入运行时 TF。
- GLIM 在线定位（包成 map→odom）理论可行但未验证频率/稳定性，不建议 P0。时间坐标注意：用户 T_lidar_imu 单位阵未标定（已知问题:232-250）、雷达/IMU 共用 livox_frame（已知问题:260-279），接 LIO 需重标 extr。

## 3. 场景差距（按严重度）
| 级别 | 差距 | 影响 | 改造 |
|---|---|---|---|
| P0 | 全向→差速 | TEB 开 omni（max_vel_y 1.0、acc_lim_y 1.5）、AMCL OmniMotionModel、weight_kinematics_nh=0 | 差速 URDF+diff_drive；max_vel_y=0、nh/forward 权重拉高、TEB 重调 |
| P0 | 1 m/s/0.43m 半径/acc 1.5 | 博物馆人流中急停避让危险 | 限速 0.3-0.6 m/s、acc 0.3-0.5；footprint 改 0.5×0.4；膨胀按走廊重算 |
| P1 | 固定小场地 vs 大空间/多层 | 局部窗口 5×5m 太小；单层图无法多层 | 局部窗口 8-10m；多层 map_id 切换（P2） |
| P1 | 静态 box vs 人流/地图会变 | 参数过拟合、动态处理未验证 | 保留 12 行人仿真；STVL voxel_decay 0.5 是现成机制；地图变更用 ICP 局部重扫 |
| P1 | RM 激进 vs 博物馆平滑友好 | 讲解体验差、急转 | yaw_goal_tolerance 6.28 必改 0.2-0.3；velocity_smoother 已有；TEB 平滑权重 |
| P2 | 无展品语义/RFID/讲解调度 | RM 完全没有 | 新建语义点位 + 行为树任务调度（RM 无自定义 BT xml） |

## 4. 硬件与仿真差距
- 串口：rm_serial_driver 115200 8N1、/dev/ttyACM0、13 字节裸帧无帧头 = float32LE vx|vy(强制取反)|wz + CRC8(0x07)（uart.hpp:134,153-166）；只下发、无编码器/状态回传/无 odom；params wz_limit=0 堵死转向；代码订阅 /cmd_vel 而注释与测试用 /cmd_vel_chassis（rm_serial_driver.cpp:34-36）。→ 差速底盘须重写适配层（vx,wz，vy=0），下位机回传轮速兜底 odom。
- URDF：RM 实车 0.2×0.3×0.1、4 轮 fixed、无 base_footprint；用户需 0.5×0.4×0.2、2 连续轮+caster、base_footprint→base_link（用户文档已有草稿：仿真环境搭建与验证.md:282-284）；Gazebo 用 planar_move（全向）须换 libgazebo_ros_diff_drive。
- 仿真可复用：livox_laser_simulation_RO2/urdf/mid360.xacro（ray 100×360、10 Hz、/livox/lidar、0.1-200 m）可直接给用户世界喂 LIO；pb_rm_simulation 场地不可用（RM 赛场；physics 0.001s/1000Hz 与用户 0.004/250 不同：RMUL2026H_world.world:55,57）；PoseAnimation 障碍（obstacle1.cc 椭圆轨迹）不如用户 12 行人 numpy 模型。
- fake_vel_transform（云台/底盘解耦特化）对差速车是直通+无用 TF，删除或简化（fake_vel_transform.cpp:52-95）；RM 无自定义行为树/无测试。

## 5. 能力映射矩阵
| 能力 | RM 现成度 | 用户已有 | 处置 |
|---|---|---|---|
| 3D 建图 | FAST_LIO/Point_LIO | GLIM 离线（成熟） | 保留 GLIM，LIO 建图弃用 |
| 里程计 | FAST_LIO/Point_LIO | 无运行时 | 直接用（重标 extr） |
| 定位 | AMCL/slam_toolbox/ICP | 无 | AMCL（静态图） |
| 2D 栅格 | slam_toolbox/map_saver | 自建 GLIM→OccupancyGrid | 用用户流程 |
| 全局规划 | Navfn | 无 | 直接用 |
| 局部规划 | TEB+costmap_converter | 无 | 改差速参数 |
| 3D→2D 感知 | linefit+pointcloud_to_laserscan+STVL | 3D 点云 | 直接用（调 sensor_height） |
| 底盘驱动 | RM 13B 串口（全向） | 无底盘 | 新建 |
| 仿真世界 | RM 场地 | 博物馆 world+2D 雷达+人流 | 改（换 MID-360 插件） |
| 人流 | 脚本轨迹障碍 | 12 行人 numpy、0.97x/9.74Hz | 用用户方案 |
| 语义/RFID/调度 | 无 | 计划中 | 新建 |

## 6. P0/P1/P2
- P0：定 GLIM/LIO 分工；差速 URDF+Gazebo diff_drive；MID-360 ray 插件接入用户世界；Nav2 差速化（速度/加速度/yaw 容差/权重/footprint）；验证 map→odom→base_link 与 pgm 原点对齐。
- P1：linefit sensor_height 与地面分割按实车高；STVL min/max_height 按层高重调；AMCL 初始位姿与定位精度评估；地图变更/局部重扫；平滑限速标定。
- P2：展品语义点位+RFID 触发（新建）；行为树/讲解任务调度接导航（新建）；多层 map_id；人流社会力模型升级。

## 风险与未验证
- 全部为静态分析，未编译/未运行 ROS；RM 参数 real=sim 且 yaw_goal_tolerance=6.28、wz_limit=0，说明实机验证不足（nav2_params_real.yaml:1 注释“real 用 simulation 值覆盖”）。
- GLIM 与 LIO 同机会抢 /livox/lidar、TF 冲突；GLIM 在线定位未验证；Neupan 配置引用的包不在仓库内（未验证）。
- 代码复用率 40-60%、MID-360 仿真接入后实时率为估计，需编译实测。
