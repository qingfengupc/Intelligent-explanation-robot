# 04 合并实施方案（结论版）

> 面向 task-4。静态分析结论，未编译未运行 ROS。作者 merge-strategist，2026-11-03。
> 修正：任务是 docs/02-navigation，但用户 docs/README.md 登记表里 02=simulation、**03=navigation**，本方案按 03-navigation/ 落地。

## 0 裁决：只导入「导航编排 + 参数」层，第三方分层获取；不整包 vendor、不用 subtree/submodule
- 论据：上游 341MB/864 文件，真正可复用代码约 1MB；顶层 MIT 但内含 GPL-2.0 的 FAST_LIO（LICENSE 实测 GPL-2.0，而其 package.xml:15 写 BSD）且上游已改其源码（src/localization/FAST_LIO/src/laserMapping.cpp:651-680 加发 lidar_odom→base_link），vendoring 会把 GPL 代码+许可证矛盾一起搬进公开仓库（用户仓库 private:false，api.github.com 已确认）。
- 论据：上游可跟随性=0 —— 8 commits 中 4 个是 NOP/NOP1-3，pushed_at=2026-04-23，单分支 master，唯一 release V1.0.0（2026-03-13），0 open issue。只能「冻结快照 + 自有 diff」，不能指望上游更新。
- 论据：用户仓库 main 单分支、无 src/、docs 阶段化。git subtree/submodule 会把 341MB 或外部指针带进历史，回滚和 A/B 机环境复现都变难；apt 混合无法表达 TEB 这类未发布包。
- apt 可获取（已核对 rosdistro humble/distribution.yaml）：navigation2 全套、slam_toolbox、gazebo_ros_pkgs、pointcloud_to_laserscan、spatio_temporal_voxel_layer(2.3.4-1，含 openvdb_vendor)。
- 必须 vendor 源码（未进 rosdistro）：teb_local_planner + teb_msgs、costmap_converter + costmap_converter_msgs（BSD，合计 1.3MB）。

## 1 导入 / 排除清单
**进仓库**：src/rm_nav_bringup 的 launch/(7 个)、config/{simulation,reality}/ 8 个 yaml + MID360_config.json、urdf/、rviz/、9个参数文件调参.md、package.xml、CMakeLists（CMakeLists 需删掉 map PCD 两个 install 项，否则 install 报错）；rm_navigation/ 全包（81KB）；teb_local_planner/、costmap_converter/；processing/{linefit_ground_segementation_ros2, imu_complementary_filter}；可选 processing/pointcloud_to_laserscan（apt 有 2.0.1-3，优先 apt）。
**排除/另存**：PCD/ 68MB（RMUC.RMUL.pcd）、map/ 51MB（*.posegraph/*.data；仅 pgm+yaml 约 270KB 可留作格式参考）、.docs 与 FAST_LIO/doc 的 GIF/PDF 100MB+、pb_rm_simulation 29MB（RM 场地 STL 22MB + libobstacle*.so）、config_TEB（与 config 逐字节相同，diff -rq 实测）、config_Neupan（控制器包 nav2_neupan_controller 是 0 字节空目录，且写死 /home/ros2 绝对路径）、config orin（仅 AMCL 档位差异）、livox_ros_driver2+Livox-SDK2（用户已 pin commit）、FAST_LIO/point_lio 源码（GPL/自定义+已被改）、rm_serial_driver（RM 裁判系统）、sh/*.sh（build_serial.sh 引用空包必失败）。
**地图/世界**：全部改用 docs/01-slam 的 GLIM dump→7 步流程重生成（docs/01-slam/仿真环境搭建与验证.md:107-118），不用 RM 的 PCD/posegraph/RM 场地；pgm 分辨率从用户现状 0.2m（同文件:482）提到 0.05m 以匹配 nav2 代价地图；数据集外置（用户政策 docs/README.md:20-22 原文「地图单独保存，不直接提交」）。

## 2 目标布局（E:\大创文件 新增）
```
src/rm_nav/{rm_nav_bringup, rm_navigation, teb_local_planner, teb_msgs, costmap_converter, costmap_converter_msgs,
             linefit_ground_segmentation, linefit_ground_segmentation_ros, imu_complementary_filter}
maps/<map_id>/   # 只提交 map.pgm+map.yaml+meta.yaml(采集环境/雷达高度/上游commit/生成脚本sha)，PCD 走外置数据集
docs/03-navigation/{README.md, 合并与裁剪记录.md, 导航参数说明.md, 已知问题.md}   # 对齐 docs/01-slam 文体
tools/{map_gen/ (GLIM→2D 脚本), lio/ (拉 FAST_LIO 的 pin commit 脚本), setup/deps.sh, patches/}
```
README.md 增补一节「导航栈（RM 基线）」并链接 docs/03-navigation/README.md；.gitignore 增：`src/**/build/ install/ log/`、`*.pcd`、`*.posegraph`、`*.data`、`*.gif`、`_eval_tmp/`（同时保留 *.pgm/*.yaml）。

## 3 分阶段（验收命令 / 工时 / 角色）
- **阶段0 依赖** 0.5d（A机）: `rosdep install --from-paths src --ignore-src -r -y` + `sudo apt install ros-humble-navigation2 ros-humble-slam-toolbox ros-humble-spatio-temporal-voxel-layer ros-humble-pointcloud-to-laserscan`；验收 `ros2 pkg prefix spatio_temporal_voxel_layer` 有输出。
- **阶段1 构建** 0.5-1d（A机）: `colcon build --symlink-install --packages-select rm_nav_bringup rm_navigation teb_local_planner teb_msgs costmap_converter costmap_converter_msgs linefit_ground_segmentation_ros imu_complementary_filter`；验收 0 error，`ros2 pkg list | grep -c rm_nav`≥2，`ros2 launch rm_navigation navigation_launch.py --show-args` 正常打印（bringup_sim 要等阶段2 去掉 pb_rm_simulation include 才能 show-args）。
- **阶段2 仿真跑通** 2-3d（A机）: 用用户已有 Gazebo 世界+差速车+2D 雷达（有 /scan、真值 /odom，勿为此引入 Gazebo 3D 雷达，会破坏 0.97x 实时率），nav2 用改后参数（差速化：删 min_y_velocity_threshold 全向项、yaw_goal_tolerance 6.28→0.3、max_velocity [1,1,1.5]→[0.5,0,0.8]；局部 global_frame map→odom）；顺带删 Galactic 死配置 recoveries_server/nav2_recoveries 改成 behavior_server。验收：`ros2 action send_goal /navigate_to_pose` 连续 3 个目标成功、`ros2 run tf2_tools view_frames` 中 map→odom→base_link→livox_frame 无断链、`ros2 topic hz /cmd_vel`≈20Hz。
- **阶段3 换博物馆世界/地图** 1-2d（A机）: 按 docs/01-slam 流程生成 map_id=「博物馆样板区」的 pgm/yaml(0.05m)，用 `<world>` 同名机制替换三件套（launch 里 world 同时决定 map/PCD/仿真世界，见 bringup_sim.launch.py）；验收 map.yaml resolution=0.05、轨迹点全在自由空间、能规划到 5 个展点。
- **阶段4 实机** 3-5d（B机，风险最高）: MID-360→外部 FAST_LIO（tools/lio 脚本 pin 上游 commit）→linefit（sensor_height 由 0.275 改实测值）→pointcloud_to_laserscan 出 /scan；定位先用 AMCL（便宜、2D），ICP_registration 作备选；底盘未定→先 teleop/fake_vel_transform 验 TF 与 /scan，再接串口。验收 `ros2 topic hz /scan`≈10Hz、静止 5min 位姿漂移<0.1m、手动推车回环后 AMCL 重定位成功。
- **阶段5 算法改进** ≥2 周（A/B机）: TEB vs DWB/MPC 对比、动态行人（STVL 已有 3D 体素全局层）、展点任务编排。验收：展厅人流仿真下 10 次导航成功率≥9/10、最小间距≥0.4m。

## 4 风险与 git 策略
- **GPL 传染（高）**: 见 §0。缓解=FAST_LIO 不进仓库，写 MIT 适配节点订阅 /Odometry 补 lidar_odom→base_link；所有 GPL 件只在 install/ 或外部 ws，不链接自有代码；LICENSE 里如实标注。
- **上游停更（中）**: 快照 commit 0c682e3b + 每处本地改动记 `tools/patches/*.patch`（上游 sha + 改动理由），docs/03-navigation/合并与裁剪记录.md 记「上游 commit / 裁掉什么 / 为什么」。
- **Gazebo Classic EOL（中）**: 2025-01 已停止维护；阶段2 只复用现有验证链路，不新建 Gazebo 资产；中期评估 GZ Sim/Ignition 迁移，隔离在 launch 层。
- **双 LIO 冲突（高）**: GLIM(离线建图, MIT) 与 FAST_LIO(在线) 分工写死；同一时刻只跑一个 LIO 节点，odom→base_link 只允许一个发布者，否则 TF 树双父。
- **RM 专用耦合（中）**: 全向 spin_speed 5.0、yaw_tol 6.28、裁判系统串口、RM 场地世界全部不导入；机器人半径 0.4 按实车改，雷达安装高度按实测。
- **体积（低，已控）**: 341MB→约 1MB（不含 pgm）。
- **git**: 分支 `feat/rm-nav-import`，commit 粒度=一个包/一个阶段，阶段末打 tag（`nav-s1-build` 等）；回滚用 revert 或整分支丢弃；合并回 main 用 squash；每次实验按 docs/README.md 要求记环境版本+仓库 commit。

## 5 明确不要合并的部分及替代
pb_rm_simulation（RM 场地世界/网格/.so）→ 用用户自己的博物馆/室内世界；rm_serial_driver（RM 裁判系统协议）→ 按选型写 ros2_control/串口驱动；livox_ros_driver2+Livox-SDK2 → 用用户 pin 的 commit；FAST_LIO/point_lio 源码 → 外部脚本拉上游；config_TEB/Neupan/orin、nav2_neupan_controller（空包）、.docs GIF、sh/*.sh → 全部不进；RM 参数调参文档（9个参数文件调参.md）→ 只作参考改写进 docs/03-navigation/导航参数说明.md，不直接照抄。

## 6 关键证据索引
上游元数据: api.github.com/repos/laohao78/ROS2_RM_Navigation（created 2026-03-13, pushed 2026-04-23, master, 8 commits, release V1.0.0, MIT）；许可证: /repos/hku-mars/FAST_LIO/license=GPL-2.0 vs package.xml:15 BSD；apt 可得性: raw.githubusercontent.com/ros/rosdistro/master/humble/distribution.yaml；地图流程: docs/01-slam/仿真环境搭建与验证.md:107-118、:482；旧版残留: src/rm_nav_bringup/config/simulation/nav2_params_sim.yaml 的 recoveries_server 段（nav2_recoveries/Spin）；全向参数: 同文件 yaw_goal_tolerance 6.28 / min_y_velocity_threshold 0.05。
