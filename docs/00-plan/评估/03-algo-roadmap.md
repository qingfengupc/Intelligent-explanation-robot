# 03 算法改进路线：博物馆室内导航（结论版）

> 仅静态分析+公开资料检索，未编译/运行 ROS。路径前缀 `_eval_tmp/ROS2_RM_Navigation-master/` 已省略。

**结论：** RM 栈 = 「全向底盘 + LIO + NavFn/TEB + 全局 STVL」的竞赛形态。可复用其 Nav2 集成与 LIO 链路，但不可直接当博物馆底盘架构——**局部避障看不到动态障碍、底盘模型不匹配、recovery 参数失效、5 套参数分散**。先做「差速化 + 参数单一化 + 局部动态层」三项前置改造，再谈选型升级。

## 1 现状要点
- 参数 5 套：`config/`≡`config_TEB/`（sim md5 206bee125a，冗余）；`config_Neupan/` 仅 sim 有改动，但 `src/navigation/nav2_neupan_controller` 为空目录、模型路径硬编码 `/home/ros2/Documents/NeuPAN/.../model_5000.pth` → **NeuPAN 集成未完成、不可复现**；`config orin/` 与 base 差 53 项（20Hz、2–3m/s、局部 0.02m）= 竞速调参；`src/navigation/rm_navigation/params/nav2_params.yaml` 是 DWB 旧版（5Hz），仍被 launch 默认引用 → **配置双源**。
- 规划：全局 NavfnPlanner（Dijkstra，tolerance 0.5，5Hz）；局部 TEB（10Hz，dt_ref 1.0，max_vel_x 1.0/max_vel_theta 1.5，min_obstacle_dist 0.30，inflation_dist 0.40，no_inner 3/outer 2，权重含 max_vel_y/acc_lim_y = 全向模型）。
- 代价地图：局部 5m²@0.05、20/10Hz、仅 obstacle+inflation；全局 @0.04、5/2Hz、static+STVL+inflation。STVL `voxel_decay 0.5`（线性、voxel 0.1m）、mark 3m/0.2–2m、clear 仅清 1–8m（`min_z 1.0`）、`publish_voxel_map true`。**局部层无 STVL → 动态障碍不参与局部避障**。
- 行为树/recovery：无自定义 BT（用默认 navigate_to_pose_w_replanning_and_recovery）；参数写在旧名 `recoveries_server`，实际启动 Humble `behavior_server`（`src/navigation/rm_navigation/launch/navigation_launch.py:143-144`）→ **recovery 参数全部失效**。
- 定位/感知/底盘：FAST_LIO/Point_LIO 发 odom→base_link，map→odom 由 slam_toolbox localization / AMCL（OmniMotionModel，800 粒子）/ ICP 提供；MID-360→linefit 分割（sensor_height 0.275 sim/0.73 real，slope ±0.4）→pointcloud_to_laserscan（range 0.45–10m，scan_time 0.33m）。URDF 4 轮 continuous + `libgazebo_ros_planar_move`（全向），`fake_vel_transform`（spin 5.0）为哨兵小陀螺专用 → **博物馆差速底盘必须替换**。

## 2 选型建议（为什么 / 代价）
| 项 | 建议 | 为什么 / 代价 |
|---|---|---|
| 全局 | 短期 NavFn；1–2 月换 SmacPlanner2D；大图验证 Theta* | NavFn 路径贴障碍；Smac2D 路径更优但 5Hz 大图需 0.05m；Theta*（Humble 有）any-angle 更短、对膨胀代价敏感度未验证 |
| 局部 | RPP 为主（低速巡航）+ MPPI（人流段），TEB 留基线 | RPP 差速友好/最省算力/平滑，但避障弱需 inflation+collision monitor；MPPI Humble 可用、critic 可调、CPU 成本较高；TEB 需改差速并按 dt_ref 0.5–0.6 提平滑 |
| 社会化 | 局部 costmap 加 STVL/动态层，voxel_decay 0.3–0.5s；clear 的 min_z 改 0.1–0.3、max_z 2.0–2.5；再评估 nav2_social_costmap_plugin（第三方） | 现状行人点云只进全局 5Hz 层；社交层收益大但引入维护/兼容风险；行人预测需 detector/tracker，短期靠衰减+inflation |
| 定位 | LIO 出 odom + slam_toolbox loc 或 AMCL 出 map 校正（混合）；GLIM 离线图作先验/真值 | 纯 LIO 长时漂移；纯 AMCL 对 3D→2D 敏感、依赖初始位姿；混合需时间同步与 TF 仲裁 |
| 地图 | 2D 栅格 0.05 主地图 + 3D PCD 作定位参考；多楼层分层 yaml+楼层状态机；语义/拓扑后置 | Nav2 原生 2D；3D 直用吃算力；多楼层需扩展 map_server 与 TF |
| 舒适度 | velocity_smoother 改 CLOSED_LOOP、max_accel 0.5–0.8，控制 20Hz，记录 jerk | 现 OPEN_LOOP+acc 1.5 会顿挫；jerk 无原生约束，需后处理或 MPPI critic |

## 3 改进实验（基线→改动，指标贴合博物馆）
| # | 实验 | 假设 | 指标 / 采集 | 工作量 |
|---|---|---|---|---|
| E1 | 底盘差速化+TEB 重调（删 vy、nh 权重↑、forward drive、dt_ref 0.5–0.6） | 差速化后轨迹可行更平滑 | 成功率、路径长、耗时、acc、CPU | 3–5 人日 |
| E2 | TEB vs MPPI vs RPP 横评（同图同限速） | RPP 低速更平滑/省算力，MPPI 人流段更稳 | 同上+最小人距、急停次数、Orin CPU% | 5–7 人日 |
| E3 | 局部动态层（STVL/动态层+行人 world；RMUL2026 dynamic 已有但 launch 注释 `src/gazebo/pb_rm_simulation/launch/rm_simulation.launch.py:46`） | 局部看到人→人距↑、急停↓ | 最小人距、急停、成功率、costmap 延迟(rosbag) | 4–6 人日 |
| E4 | 定位混搭（LIO-only vs +AMCL vs +slam_toolbox loc） | 混合降漂移、重定位更快 | 漂移(evo)、重定位时间、CPU | 4–6 人日 |
| E5 | 舒适度（smoother CLOSED、acc 1.5→0.6、20Hz） | jerk p95↓ | jerk/acc p95、耗时 | 2–3 人日 |
| E6 | 大图性能（全局 0.04/5Hz+NavFn → 0.05/2Hz+Smac2D，关 voxel 发布） | CPU↓且规划 p95 达标 | 规划耗时 p95、CPU、成功率 | 2–3 人日 |

## 4 结构性问题与解耦
1. 5 套参数 + 两套 launch 默认（rm_nav_bringup 硬编码 `config/simulation`；rm_navigation 默认 `params/nav2_params.yaml`）→ 单一 base yaml + robot/site/planner overlay，`config_set:=` 参数化，删 config_TEB 与旧 yaml。
2. `recoveries_server`（旧节点名/旧插件名）不生效 → 迁 `behavior_server` + Humble 插件名。
3. 动态障碍链断裂：局部 costmap 无 STVL、全局 STVL 仅 5/2Hz → 局部加动态层并提到 10–20Hz。
4. 控制链延迟：TEB 10Hz + scan_time 0.33 + linefit/LIO 延迟 → controller 20Hz、scan_time 0.1、统一时间戳。
5. 无仿真回归/指标：无自定义 BT、无 scenario runner → nav2_simple_commander + Gazebo actor + rosbag 回放做回归。
6. 性能：`publish_voxel_map`/`always_send_full_costmap` 全 true、全局 0.04 → 关发布、全局 0.05、局部 3–4m。
7. 模型/坐标系耦合：全向 URDF、OmniMotionModel、base_link_fake、fake_vel_transform → 差速 URDF+diff_drive，删 base_link_fake。

## 5 依据（已验证 / 推断）
- 已验证（仓库内）：上列文件行号与参数值；config_TEB≡config（sim md5 206bee125a）；nav2_neupan_controller 空目录；recoveries_server vs behavior_server 名称错位；动态 world 文件存在但 launch 中注释（rm_simulation.launch.py:37,46）。
- 已验证（公开文档）：MPPI Humble 文档 https://docs.ros.org/en/ros2_packages/humble/api/nav2_mppi_controller/index.html ；Theta* Humble https://docs.ros.org/en/humble/p/nav2_theta_star_planner/ ；RPP Humble 二进制 https://mirrors.tuna.tsinghua.edu.cn/ros2/ubuntu/pool/main/r/ros-humble-nav2-regulated-pure-pursuit-controller/ ；STVL 上游 https://github.com/SteveMacenski/spatio_temporal_voxel_layer ；MPPI ROSCon2023 https://roscon.ros.org/2023/talks/On_Use_of_Nav2_MPPI_Controller.pdf ；社会化层 https://index.rosdabbler.com/r/nav2_social_costmap_plugin/ 。
- 推断（未验证，本机无 ROS）：Smac2D 在 5Hz 大图耗时、Theta* 对膨胀代价敏感度、MPPI 在 Orin CPU-only 的实时性、social costmap 与 Humble 兼容性。

## 风险与建议（给 Lead）
- 直接合并风险：把「全向+竞速调参+失效 recovery+双源配置」带进基线；**NeuPAN 不可用**（空目录+硬编码路径），不要列入依赖。
- 建议顺序：E1（差速化+参数单一化）与 E3（局部动态层）为前置改造 → E2 横评选型 → 其余按里程碑迭代；以「可复现仿真回归」定义算法改进完成。
