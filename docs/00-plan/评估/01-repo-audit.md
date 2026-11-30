# 01 仓库静态审计：ROS2_RM_Navigation（laohao78，MIT，43★，8 commits，341MB/864 文件）

## 结论
- **不建议直接合并为"底座"**：可构建性、许可、可维护性三项均不达标。建议定位为"参考实现 + 选择性抽取 3~5 个包"。
- 真正值得吸收的是**导航参数组织方式 + 仿真世界/地图资产**（全向底盘 nav2_params + STVL 配置、RMUL world/map）；算法代码几乎全是第三方捆绑，原创占比 <4%。
- 可维护性评分 **32/100**（rubric 见 §6）。

## 1) 依赖与 Humble 可用性（18 包）
- **apt 可装**：nav2_*（含 nav_2d_utils/dwb_critics，humble release 40）、gazebo_ros_pkgs（Classic 11）、imu_complementary_filter（imu_tools）、spatio_temporal_voxel_layer（humble 2.3.4-1 → ros-humble-spatio-temporal-voxel-layer）、libg2o（2020.5.29-4）；PCL/Eigen/OpenCV/Boost/SUITESPARSE 经 rosdep。
- **必须源码编译**：costmap_converter（rosdistro humble 无发布；上游有 humble 分支）、teb_local_planner（无发布；上游有 humble-devel / ros2-master 分支）、livox_ros_driver2 + Livox-SDK2（未发布）、FAST_LIO(GPL-2.0)、point_lio、linefit_ground_segmentation、icp_registration。
- **Humble 不可得/未声明**：rm_navigation/package.xml 仅 exec_depend spatio_temporal_voxel_layer，但 global_costmap 实际用 stvl（nav2_params_sim.yaml:307）；pb_rm_simulation 的 gazebo_plugin_path=${prefix}/plugins 与 launch 追加的 meshes/obstacles/obstacle_plugin/lib 目录均不存在。
- **隐式系统依赖未声明**：rm_serial_driver 用 libserial（include/uart.hpp:4）但 package.xml 未列 libserial-dev；FAST_LIO/point_lio 需 PythonLibs；teb 需 libg2o/SUITESPARSE/Boost。
- catkin_simple 只出现在 linefit 两个 CMakeLists 注释（CMakeLists.txt:4/6），**不是真实依赖**；teb 仅 "catkin" 注释残留。

## 2) 构建风险
- 顺序被外部前置绑死：livox_ros_driver2/src/CMakeLists.txt:61 强制 find_library(/usr/local/lib REQUIRED) → 须先手装 Livox-SDK2；仓库自带 3 个预编译 .so（7MB）**完全未被使用**。
- 无 CI（无 .github；仅上游 .gitlab-ci.yml/.travis.yml，CATKIN_WS=/root/catkin_ws 的 ROS1 残留）；build_all.sh 用 --parallel-workers 1，18 包/13 万行 C++ 首构建慢。
- 硬编码绝对路径 21 个文件：obstacle1.world:18/21/30/33、RMUL2026 model.sdf:21/42、sentry_robot_sim.urdf:283、config_Neupan/nav2_params_sim.yaml:117/119、icp.yaml:6、livox 相关 launch 5 处 /home/livox/livox_test.lvx → 换机即坏。
- 资源/install 错配：rm_nav_bringup/CMakeLists.txt:16-24 未 install config_TEB/config_Neupan/"config orin"；rm_navigation 默认 map=…/map/RMUL.yaml 但包内无 map；src/navigation/nav2_neupan_controller 为 0 字节空目录，config_Neupan 却引用其插件。
- 疑似 Humble 不兼容（未验证运行时）：nav2_params_sim.yaml:377-397 仍用 nav2_recoveries/Spin|BackUp + recovery_plugins 键（Humble 已改 nav2_behaviors + behavior_plugins）。
- 4 套 config 逐字节重复（config≡config_TEB），launch 从不引用变体；pb_rm_simulation/CMakeLists.txt:23 全局 -Wall -Werror，新编译器易失败。

## 3) 许可合规
- 顶层 MIT，但捆绑 **FAST_LIO = GPL-2.0 全文**（FAST_LIO/LICENSE；package.xml 却写 BSD，自相矛盾）；point_lio/include/IKFoM 亦 GPL-2.0 → 整体按 GPL 传染处理，须移除或隔离。
- license=TODO 的 5 包：rm_serial_driver、ros2_livox_simulation、icp_registration、rm_navigation、pb_rm_simulation（rm_nav_bringup 描述 TODO）。
- 无 LICENSE 文件但 package.xml 声明 BSD/MIT 的包 9 个（多为可溯源上游件）。
- 预编译 .so 3 个（liblivox_lidar_sdk_shared.so、libobstacle1/2.so）：无源码无签名，来源/许可不可验证 → 供应链风险，建议删（driver 反正需源码编译）。
- livox_ros_driver2 上游 GitHub 识别 NOASSERTION（本地声明 MIT），须保留上游 LICENSE.txt。

## 4) 质量信号
- 测试：全仓唯一活跃单测 costmap_converter/test/costmap_polygons.cpp（CMakeLists.txt:90）；teb 两个 gtest 注册被注释（CMakeLists.txt:154）；无 CI。
- 文档漂移：mainuse.md 整篇旧目录（src/rm_simulation、src/rm_perception…）；README 写 livox_sdk2/linefit_ground_segmentation 与实际不符；README.md:49 /home/ros2/Desktop/MY_nav；.docs 指向 PB_RM_Simulation（gitee SMBU-POLARBEAR；其上游 LihanChen2004/pb_rm_simulation 349★ 已 archived）。
- 体积：341MB 中 GIF 116MB + PCD 67MB + posegraph 37MB + PNG 32MB + STL 26MB，代码约 5MB（13 万行 C++：Livox-SDK2 5.2 万、driver 2.3 万、teb 1.8 万）。
- 提交历史：8 commits、单作者、约 2 个月；末次 4 条 NOP/NOP1/NOP2/NOP3（2026-04-23 05:52-06:02）→ 维护活跃度与规范性差；0 issues。
- TODO/FIXME 91 处（teb ~30、costmap_converter ~13，多为上游遗留）。

## 5) 原创 vs 捆绑
- 自研/定制约 **4.6k 行**：rm_nav_bringup 1182、rm_navigation 840、rm_serial_driver 362、fake_vel_transform 336、pb_rm_simulation 1469、icp_registration 494（LihanChen fork 修改）；占全仓代码 <4%。
- 其余 ~135k 行为整包捆绑：Livox-SDK2/livox_ros_driver2、FAST_LIO、point_lio、teb_local_planner、costmap_converter、imu_complementary_filter、linefit、pointcloud_to_laserscan、livox_laser_simulation。
- 结论：**原创边界极窄**，长期维护价值在"集成胶水 + 参数/场景资产"，而非算法实现。

## 6) 可维护性 rubric（10 分制）
- 可构建性 25% → 3（需预装 SDK、改绝对路径、补依赖）；依赖可得性 15% → 5（多数 apt/上游可取，teb/costmap 需源码）
- 许可合规 20% → 3（GPL 混入、license TODO、无源 .so）；代码质量 20% → 4（捆绑件尚可，胶水层薄弱）
- 测试与 CI 10% → 1（1 个活跃单测、零 CI）；场景契合 10% → 4（全向 RM 竞赛底盘 vs 博物馆差分车差异大）
- 加权 = **32/100**。

## 7) 建议（给 merge-strategist）
- 不整仓 merge；白名单抽包：costmap_converter / teb_local_planner 建议直接取上游 humble / humble-devel 分支而非本仓副本；pointcloud_to_laserscan、imu_complementary_filter 可用官方版；STVL 走 apt。
- 导航参数（nav2_params_sim.yaml 全向 + STVL）可作模板，但先修 recoveries→behaviors、去掉 NavFn 不适用部分。
- world/map/PCD 资产单独放 assets/网盘，勿进 git 主历史（341MB）；删除 Livox-SDK2 源码与 3 个 .so，改 submodule 或官方源码 tag；FAST_LIO/point_lio 若不采用直接剔除（GPL）。
- 需在 Linux + Humble 真机复验构建；本机无 ROS，以上均为静态分析。

## 8) 限制 / 未验证
- 无 ROS 环境：未编译、未运行；nav2 插件加载失败为静态推断。网络：web_fetch 被 DNS 策略拦截，仅 api.github.com / raw.githubusercontent / 本地文件。
- 另：本会话 CC Safety Net 插件把含 .sdf 的读取判为敏感路径（rule secret.ext.sdf），故 .sdf 内容仅取自早期扫描，未重新读取。
