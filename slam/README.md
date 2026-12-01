# slam —— 实机建图（MID-360 手持扫描）

本目录是 01 阶段的**实机建图产线**：从雷达采集、离线建图、质量检查，到导出点云与
2D 栅格图的完整流程、脚本和实测地图。

> **状态（2026-12）**：本目录是**独立的一期成果**，尚未并入完整的 ROS 2 导航框架。
> 后续会作为 `rm_nav_bringup` 的上游数据源整合，届时实机雷达会挂到 ROS 的 TF 树上
> （见文末「后续计划」）。

---

## 一、目录结构

```
slam/
├── README.md                      ← 本文件，总入口
├── docs/
│   ├── 01-环境.md                 虚拟机、ROS 2、驱动、网络配置（含已踩的坑）
│   ├── 02-建图流程.md             从开箱到出图的完整操作顺序
│   ├── 03-易错点.md               按"现象→原因→对策"整理的踩坑记录
│   └── 04-验证记录.md             三个脚本的虚拟机实跑结果与字节级校验
├── map/
│   └── museum_test_v1/            本次实扫地图（约 18×14 m 测试区域）
│       ├── museum_test_v1.pcd     点云，935,090 点 / 0.05 m 体素 / 10.7 MB
│       ├── metadata.yaml          坐标系、原点、参数、PCD 规格
│       ├── PCD_README.md          点云接口说明（Z 基准 + 推荐参数）
│       └── checks/quality.md      质量记录与已知缺陷
├── scripts/
│   ├── check_bag.py               bag 数据完整性检查（含残帧与断流检测）
│   ├── export_pcd.py              bag + 优化轨迹 → 全局 PCD
│   └── make_grid.py               PCD → Nav2 栅格图（pgm + yaml）
└── config/
    └── MID360_config.example.json 雷达驱动配置模板（改 IP 后使用）
```

---

## 二、这套流程能做什么

| 能力 | 输入 | 输出 |
| --- | --- | --- |
| 采集 | MID-360（以太网） | ROS 2 bag |
| 数据体检 | bag | 帧数、点数、断流、残帧清单 |
| 离线建图 | 清理后的 bag | GLIM 因子图 + 轨迹 |
| 导出点云 | bag + 轨迹 | PCD（全密度，可自选体素） |
| 导出栅格图 | PCD | `.pgm` + `.yaml`（Nav2 可直接用） |

实测数据：2607 帧 / 5216 万点 / 262 s / 轨迹 121 m / 回环闭合误差 0.65 m（0.5%）。

---

## 三、快速上手（已有 bag 的情况）

```bash
# 0) 装依赖（Ubuntu 22.04 + ROS 2 Humble）
#    详细见 docs/01-环境.md

# 1) 数据体检 —— 先看有没有断流和残帧
python3 scripts/check_bag.py ~/slam/data/raw/<bag>

# 2) 建图（GLIM 回放）
ros2 run glim_ros glim_rosbag ~/slam/data/raw/<clean_bag> \
  --ros-args -p config_path:=$HOME/slam/config/mid360
# 建图结束后 dump 在 /tmp/dump，立刻拷走（重启会清空）

# 3) 导出点云
python3 scripts/export_pcd.py \
  --bag  ~/slam/data/raw/<clean_bag> \
  --traj ~/slam/output/<batch>_dump/traj_lidar.txt \
  --out  ~/slam/output/<map_id>.pcd

# 4) 导出 2D 栅格（给 Nav2 用，可选）
python3 scripts/make_grid.py \
  --pcd  ~/slam/output/<map_id>.pcd \
  --traj ~/slam/output/<batch>_dump/traj_lidar.txt \
  --out  ~/slam/output/<map_id>
```

**从零开始的完整步骤见 [docs/02-建图流程.md](docs/02-建图流程.md)。**

---

## 四、本次地图 `museum_test_v1` 说明

| 项 | 值 |
| --- | --- |
| 采集方式 | 手持 MID-360，匀速走一圈后回到起点 |
| 时长 / 帧数 | 262.66 s / 2607 帧（原始 2617，剔除 10 个残帧） |
| 点云密度 | 20006 点/帧，总计 5216 万点 |
| 轨迹长度 | 121.0 m |
| 覆盖范围 | 17.9 × 14.0 m，Z 跨度 0.2 m（无累积高度漂移） |
| 子图数 | 7 |
| 回环对数 | 2 |
| 全局优化位移 | 3.4 mm |
| 墙面质量 | 单层，无重影 |
| **回环闭合误差** | **0.65 m（0.5%）** |

### ⚠️ 三条必须知道的限制

1. **绝对精度未验证** —— 现场没有用卷尺测量参照尺寸，只能确认轨迹自洽与相对精度。
   **下次采集必须带卷尺量 1~2 段明显距离。**
2. **点云含操作者自回波** —— 高度带内约 35.7% 的点位于轨迹 0.3 m 以内（持雷达的人/设备）。
   用于 2D 建图时需按「距轨迹 0.7 m 内剔除」过滤，否则轨迹上每个栅格都会变成障碍。
3. **未做逐点运动畸变补偿** —— 每帧用帧起始位姿整体变换，快速转动处可能有轻微模糊。

详见 [map/museum_test_v1/checks/quality.md](map/museum_test_v1/checks/quality.md)。

---

## 五、脚本说明

三个脚本都是**纯 Python + numpy**，除 `export_pcd.py` 需要 ROS 2 的 `rosbag2_py`
读 bag 外，其余可在任意环境跑。全部支持 `--help`。

### check_bag.py

检查 bag 的帧数、每帧点数、时间间隔、断流与残帧。

```bash
python3 scripts/check_bag.py <bag>
```

**为什么必须先跑**：GLIM 遇到残帧会**直接 abort**，不是警告。而 `ros2 bag info`
的数字对得上，不代表数据没缺陷——本项目的 2.19 s 断流和 10 个残帧就是逐帧分析才发现的。

### export_pcd.py

用**优化后的轨迹**把 bag 里的原始点云逐帧变换到世界系，拼成全局 PCD。

```bash
python3 scripts/export_pcd.py --bag <bag> --traj <traj_lidar.txt> --out <out.pcd> \
       [--margin 5.0] [--voxel 0.05] [--zmin -1.6] [--zmax 2.2]
```

比 GLIM 子图点云密 6 倍（0.05 m vs 子图的 0.3 m），因为用的是原始全密度点云。

### make_grid.py

把 PCD 投影成 Nav2 的 2D 栅格（`P5` pgm + `map_server` yaml）。

```bash
python3 scripts/make_grid.py --pcd <in.pcd> --traj <traj_lidar.txt> --out <out_prefix> \
       [--zmin -1.0] [--zmax 0.6] [--res 0.05] [--near-r 0.7]
```

自由空间用从轨迹位置出发的 BFS 生长，并限制半径 8 m，避免顺着门窗漏到室外。

---

## 六、坐标系约定（重要）

**`museum_test_v1` 的 Z = 0 是雷达运动平面（手持高度），不是地面。**

| 参考面 | Z 值 | 依据 |
| --- | --- | --- |
| 地面 | **约 −1.2** | 墙面点下边界（远墙墙脚），精度约 ±10 cm |
| 雷达运动平面 | **0** | 轨迹 Z 中位数 |
| 天花板 | **约 +2.2** | Z 直方图高端 |

X / Y 以扫描起点为原点，轴向取首次观测时的航向（**未做主方向对齐**，地图在栅格图上
看起来是斜的，属正常现象）。

> **不要用「Z 直方图最大峰 = 地面」这种通用套路。** MID-360 垂直视场 −7°~+52° 偏上，
> 垂直墙会在雷达高度处造出一个假峰，真实地面反而采样极稀。详见
> [docs/03-易错点.md](docs/03-易错点.md)。

---

## 七、后续计划

| # | 事项 | 说明 |
| --- | --- | --- |
| 1 | **实机雷达型号适配** | 当前流程基于 Livox MID-360。实车雷达**不是这个型号**，需重新确认：驱动、话题、消息格式、内外参、TF 挂载点 |
| 2 | 挂到 ROS TF 树 | 实车雷达以 `base_link → <雷达 frame>` 挂到 TF 树上，与 `rm_nav_bringup` 的 `frame_id` 对齐 |
| 3 | 并入完整 ROS 2 导航框架 | 点云/栅格作为 `rm_nav_bringup` 的地图数据源（`world` 参数），适配记录见 `docs/02-navigation/ROS2_RM_Navigation适配说明.md` |
| 4 | 实际项目区域重扫 | 当前是 18×14 m 测试区域，非最终项目区域 |
| 5 | 补测绝对精度 | 现场用卷尺量 1~2 段尺寸对照 |
| 6 | 地图主方向对齐 | 可把墙面对齐到坐标轴，同时同步旋转 PCD，便于与仿真/导航地图对照 |

**1 和 2 是同一件事的两面**：新雷达接进来时，必须先确认消息格式（是本项目的
`PointCloud2` 还是厂商 `CustomMsg`），再把 frame 挂到 TF 树上，否则下游
（地面分割、`pointcloud_to_laserscan`、Nav2）全部收不到数据。

---

## 八、环境与资料

| 项 | 位置 |
| --- | --- |
| 环境搭建（VM / ROS / 驱动 / 网络） | [docs/01-环境.md](docs/01-环境.md) |
| 完整操作流程 | [docs/02-建图流程.md](docs/02-建图流程.md) |
| 易错点（现象→原因→对策） | [docs/03-易错点.md](docs/03-易错点.md) |
| 脚本验证记录（含 SHA256） | [docs/04-验证记录.md](docs/04-验证记录.md) |
| 雷达驱动配置模板 | [config/MID360_config.example.json](config/MID360_config.example.json) |

**实测环境**：Ubuntu 22.04.5 / ROS 2 Humble / GLIM 1.2.2 / livox_ros_driver2 1.2.8 /
Livox SDK2 / VMware Workstation 17.5.1。

**脚本状态**：三个脚本均已在上述环境实跑通过。
`export_pcd.py` 重新生成的 PCD 与本目录 `map/museum_test_v1/museum_test_v1.pcd`
**SHA256 完全一致**，即可由 bag 精确复现。详见 [docs/04-验证记录.md](docs/04-验证记录.md)。
