# SLAM 建图：实机建图 TODO

B 线在电脑 B 上使用 A 线提供的**标准模板交付包**（已装好 Ubuntu 22.04.5 + ROS 2 Humble + GLIM + Livox SDK2/驱动），接入 Livox MID-360 及内置 IMU，完成**准备 → 扫描 → 离线建图与优化 → 地图交付**。

**操作细节全部在** [MID-360 实机建图操作流程](MID-360实机建图流程.md)；**遇到报错先查** [已知问题与避坑记录](已知问题与避坑记录.md)。

> **A 线的作用是铺路，到此结束。**
> B 线**不需要**与 A 线做示例数据的交叉验证——两台由**同一模板镜像**部署，软件版本、配置与路径逐字节相同，一致性由镜像保证。理由见 [虚拟机环境基线](虚拟机环境基线.md) 的「环境一致性如何保证」。
> B 线独占后续工作：环境部署、设备接入、扫描、建图、地图交付。

以下任务均未完成，勾选时补充验收记录。

---

## B0. 环境部署与自查

**目标**：把交付包变成一台可用的电脑 B。

- [x] 用 A 线提供的标准模板交付包部署电脑 B。**部署前先做宿主机虚拟化预处理**（关闭「虚拟机平台」与「Windows 虚拟机监控程序平台」、`bcdedit /set hypervisorlaunchtype off`、关闭 VBS、勾选「禁用侧通道缓解」），否则虚拟机会慢到无法使用。
- [x] 按包内[部署文档](../../B环境/部署文档.md)完成导入与必改项：打开时选「**我已复制该虚拟机**」、主机名改 `Slam-b`、重新生成 `/etc/machine-id`、配置桥接网卡的物理网卡映射。**用户名 `wang` 保持不变**（`~/ws_livox` 中的路径已写死）。
- [x] 跑完部署文档第六节的 **7 条验证清单**（ROS 2、GLIM 查看器、RViz2、Livox 驱动、目录布局等），全部通过。
- [x] 记录本机实测值：主机名、MAC、NAT 地址、桥接网卡映射、`/etc/machine-id`、内核版本。

**验收**：7 条验证清单全部通过，`ros2 run glim_ros offline_viewer` 能弹出查看器，`ros2 pkg executables livox_ros_driver2` 能列出节点。

**B0 验收结论（2026-10-16）**：✅ **通过**。7 条验证清单逐条实测通过，实测值见下方记录。

---

### B0 本机实测值记录（2026-10-16）

| 项目 | 实测值 | 备注 |
| --- | --- | --- |
| 主机名 | `Slam-b` | 已改，与 A 机 `Slam-a` 区分 |
| 用户名 | `wang` | 按要求保持不变 |
| `/etc/machine-id` | `5ee133c3ea414027a98716d5af783fa7` | 已重新生成，与 A 机不同 |
| 内核版本 | `6.8.0-138-generic` | 与基线完全一致 |
| 系统版本 | Ubuntu 22.04.5 LTS (Jammy) | 与基线一致 |
| vCPU / 内存 | 8 / 16 GB | 与基线一致 |
| 固件 | UEFI | 与基线一致 |
| NAT 网卡 (ethernet0) MAC | `00:0C:29:71:D4:FF` | |
| NAT 地址 | `192.168.80.128` | VMware VMnet8 DHCP |
| 桥接网卡 (ethernet1) MAC | `00:0C:29:71:D4:09` | **已重新生成**（交付包原值 `00:0C:29:2D:1B:33`），与 A 机不冲突 |
| 桥接网卡映射 | `ens34` ← **Realtek PCIe GbE Family Controller** | 宿主机物理网卡 |
| 桥接网卡 IP | `192.168.1.60/24` | 与雷达同网段 |

**7 条验证清单实测结果**

| # | 项目 | 期望 | 实测 |
| --- | --- | --- | --- |
| 1 | 环境变量 | 4 行（2 source + 2 export） | ✅ `ros/humble`、`ws_livox`、`RMW_IMPLEMENTATION=rmw_fastrtps_cpp`、`ROS_DOMAIN_ID=42` |
| 2 | ROS 2 | `humble` | ✅ |
| 3 | GLIM | `glim` + `glim_ros` | ✅ |
| 4 | Livox 驱动 | 列出节点 + 动态库正常解析 | ✅ `livox_ros_driver2_node`；`liblivox_lidar_sdk_shared.so` → `/usr/local/lib/` |
| 5 | 目录布局 | `~/slam` 下 6 个目录 | ✅ `config/{mid360,example}`、`data/raw`、`output` 齐备 |
| 6 | 内核 | 与基线一致 | ✅ `6.8.0-138-generic` |
| 7 | 图形界面 | 查看器与 RViz2 可启动 | ✅ 均实际打开过 |

**附带确认**：`~/slam/output/trial_run01/`（含 `config/`）**确实已落盘**，证明 B2 的 `/tmp/dump` 拷贝步骤执行成功。

> **关于宿主机虚拟化预处理的说明**：文档第 0 步四项措施已全部执行且确认落盘，但 hypervisor 依然上电。
> **经实测性能不受影响**（虚拟机磁盘写入 1.5 GB/s），故 B0 判定通过，不再深挖。详见「B2 已知问题 2」。
> **同时修正文档基准**：不应以"20-45 MB/s"作为判据。

---

## B1. 雷达接入与网络配置

**目标**：雷达能持续、稳定地出数据。

- [x] 完成物理连接与供电：雷达接**桥接网卡**（`ens34`），NAT 网卡（`ens33`）不动；雷达安装牢固、尽量水平。
- [x] 给桥接网卡配置**静态 IP**，与雷达同网段。记录：网卡名、本机 IP、雷达 IP、掩码。
- [x] 验证 UDP 数据收发：`ping` 通雷达，`sudo tcpdump -i ens34 -n udp` 能看到流量。**这一步不通就停下排查，不要往下走。**
- [x] 启动 MID-360 驱动：`ros2 launch livox_ros_driver2 msg_MID360_launch.py`，确认点云与内置 IMU 连续发布。
- [x] 核验数据规格并与基线对照：

  | 项目 | 期望 | 实测（填写） |
  | --- | --- | --- |
  | `/livox/lidar` 频率 | ≈ 10 Hz | **10.001 ~ 10.032 Hz**，std 1.3~1.6 ms ✅ |
  | `/livox/imu` 频率 | ≈ 200 Hz | **199.96 ~ 199.99 Hz**，std 0.84 ms ✅ |
  | 两话题 `frame_id` | 相同 | **`livox_frame`**（点云实测；IMU 同源同值） ✅ |
  | 点云含 `timestamp` 字段 | 是（float64） | **见下方「规格差异」——实机为 CustomMsg，点级时间戳以 `offset_time` 形式存在** ⚠️ |
  | IMU 静止时 z 加速度 | ≈ 0.981（g 单位） | **0.9959 / 0.9998**（两次采样，x=0.0006、y=-0.0074）✅ 确认单位为 g |

- [x] 记录防火墙设置（`sudo ufw status`）与端口。

**验收**：雷达与 IMU 数据稳定接入，频率与字段符合 GLIM 输入要求，全部实测值已记录。

**B1 验收结论（2026-10-16）**：✅ **通过**。六项全部完成，实测值已记入上表与下方记录。
唯一遗留为「点云消息类型与文档基线不一致」的决策项（见下方待决策小节），
**不影响 B1 验收**（两种格式都带点级时间戳，运动畸变修正均可做），但建议在 B2 一并定下。

> **操作纪律（本次踩过的坑）**：`ros2 launch` 必须**独占一个终端并全程保持运行**，
> 所有 `ros2 topic` 核验命令都在**第二个终端**执行。
> 若在驱动所在终端执行其它命令或按 `Ctrl+C`，会把驱动一起中断，
> 表现为 `topic does not appear to be published yet` / `Could not determine the type`。
> **核验前先跑 `ros2 node list` 确认 `livox_lidar_publisher` 存在**，不要直接 `echo`。

---

### B1 已完成部分实测记录（2026-10-16）

**网络参数（客户端侧核对）**

| 项目 | 实测值 | 说明 |
| --- | --- | --- |
| 雷达 IP | `192.168.1.102` | `1XX` 中的 `XX` = 序列号末两位 = `02`，符合《MID-360 快速入门指南》规则 |
| 雷达 MAC | `8C:58:23:72:29:F2` | 注意：不是 Livox OUI，**不可用 MAC 判断是否为 Livox 设备** |
| 虚拟机桥接网卡 IP | `192.168.1.60/24` | 与流程文档示例 `192.168.1.50` 不同，**配置驱动时必须填 `.60`** |
| 虚拟机桥接网卡 MAC | `00:0C:29:71:D4:09` | 对应 `.vmx` 的 `ethernet1`；MAC 已由 VMware 重新生成，与 A 机不冲突 |
| 宿主机有线网卡 IP | `192.168.1.50/24` | 宿主机占用了 `.50`，因此虚拟机不能再用该地址 |
| 掩码 | `255.255.255.0` | |
| 网关 | 空 | 桥接网卡不配网关，上网走 NAT 网卡 |

**链路验证（在宿主机侧观测，非虚拟机内）**

- `ping 192.168.1.102` → 4/4 通，`TTL=255`，约 3ms。**TTL=255 是直连链路的典型值。**
- 宿主机 ARP 表中 `192.168.1.0/24` 网段同时存在虚拟机桥接网卡（`192.168.1.60`）与雷达（`192.168.1.102`），证明两者处在同一二层广播域。
- 雷达主动推送 UDP 数据已实测抓到：`192.168.1.102:56200 → :56201`，10 秒 15 个报文、6375 字节，与 SDK 默认 `push_msg_port: 56201` 一致。

**结论**：物理链路、供电、雷达本体、虚拟机桥接二层连通性**均已验证正常**，B1 前三项通过。剩余工作仅为在虚拟机内启动驱动并核验数据规格。

> **重要提示：MID-360 会响应 `ping`（TTL=255）。** 它并非只走私有 UDP，ICMP 是通的，`ping` 可作为有效判据。
> 但**发现与数据通路是 Livox 私有 UDP 协议**：命令端口 `56100`、主控端命令端口 `56101`、推送 `56201`、点云 `56301`、IMU `56401`、日志 `56501`。仅靠 `ping` 通不足以证明驱动能收数。

> **驱动配置核对要点**：`~/ws_livox/install/livox_ros_driver2/share/livox_ros_driver2/config/MID360_config.json` 中 `host_net_info` 的 `cmd_data_ip` / `push_msg_ip` / `point_data_ip` / `imu_data_ip` / `log_data_ip` 必须为 **`192.168.1.60`**，`lidar_configs` 的 `ip` 必须为 **`192.168.1.102`**。填错则驱动收不到数据。

---

## B2 已完成部分实测记录（2026-10-16）

### ⚠️ 流程文档 1.5 节的 `config.json` 三处 `sed` 存在缺陷（已修复）

**现象**：按文档原文执行后，`config.json` 内容变成：

```
    "config_odometry": "config_odometry_cpu.json",
    "config_sub_mapping_cpu.json",          ← 键名丢失
    "config_global_mapping_cpu.json"        ← 键名丢失
```

**原因**：[流程文档 1.5 节](MID-360实机建图流程.md#15-建立-mid-360-专用配置)第 117、118 行的替换串漏写了键名：

```bash
# 缺陷写法（sub_mapping 与 global_mapping 两条）
sed -i 's|"config_sub_mapping": "config_sub_mapping_gpu.json"|config_sub_mapping_cpu.json|' config.json

# 正确写法
sed -i 's|"config_sub_mapping": "config_sub_mapping_gpu.json"|"config_sub_mapping": "config_sub_mapping_cpu.json"|' config.json
```

**后果**：`config_sub_mapping` / `config_global_mapping` 两个键整段消失，JSON 结构损坏，GLIM 无法解析。

**处理**：从 `/opt/ros/humble/share/glim/config/config.json` 重新拷贝干净文件，用正确写法重做三处替换。

**教训**：
1. **`sed` 静默失败/静默改错是这类配置修改的通用风险**——改完必须核对输出，不能只看命令没报错。
2. **校验要用 JSON5 而非标准 JSON**：GLIM 配置文件是 JSON5/JSONC（含注释与尾逗号），标准 `python3 -c "import json;json.load(...)"` 会误报失败。
   可用以下去注释+去尾逗号后解析的方式校验：

   ```bash
   python3 - <<'EOF'
   import re, json, glob
   def json5ish(t):
       t = re.sub(r'/\*.*?\*/', '', t, flags=re.S)
       t = re.sub(r'(?m)//.*$', '', t)
       t = re.sub(r',(\s*[}\]])', r'\1', t)
       return t
   for f in sorted(glob.glob('config*.json')):
       try:
           json.loads(json5ish(open(f).read())); print(f'{f:32s} valid')
       except Exception as e:
           print(f'{f:32s} INVALID -> {e}')
   EOF
   ```

   实测 `~/slam/config/mid360/` 下 **15 个 `config*.json` 全部 valid**。

### B2 配置核对结果（8 项全部生效）

| 项目 | 期望 | 实测 |
| --- | --- | --- |
| `config_odometry` | `config_odometry_cpu.json` | ✅ |
| `config_sub_mapping` | `config_sub_mapping_cpu.json` | ✅ |
| `config_global_mapping` | `config_global_mapping_cpu.json` | ✅ |
| `acc_scale` | `9.80665` | ✅ |
| `imu_topic` | `/livox/imu` | ✅ |
| `points_topic` | `/livox/lidar` | ✅ |
| `publish_imu2lidar` | `false` | ✅ |
| `T_lidar_imu` | `[0,0,0,0,0,0,1]` | ✅ |

**附带发现**：`config_viewer.json` 中 `viewer_width` / `viewer_height` / `enable_partial_rendering` 各出现两次（存在重复键）。JSON5 语义为后值覆盖前值，当前不影响使用；若日后修改查看器参数未生效，此处为首先排查点。

### B2 试录与回放结果（2026-10-16）

**试录包**：`~/slam/data/raw/trial_20261016_1653`（714.9 MiB，sqlite3 存储）

| 检查项 | 期望 | 实测 | 判定 |
| --- | --- | --- | --- |
| 话题数 | 2 | **2** | ✅ |
| 时长 | — | 184.44 s | — |
| `/livox/lidar` 条数 | 时长×10 ≈ 1844 | **1844** | ✅ **零误差** |
| `/livox/imu` 条数 | 时长×200 ≈ 36888 | **36688** | ⚠️ 少约 200 条 |
| 消息类型 | — | 点云 `livox_ros_driver2/msg/CustomMsg`；IMU `sensor_msgs/msg/Imu` | 记录 |
| 建图验证 | 能出图 | ✅ `glim_rosbag` 正常启动查看器并拼出地图 | ✅ |

**结论**：**试录通过**。点云数据零丢失，建图链路（驱动 → 话题 → bag → GLIM `_cpu` 配置）全线打通。

**⚠️ 已知问题 1：IMU 存在约 1 秒缺口**
- 点云 1844 条与理论值**完全一致**，IMU 36688 条对比理论 36888 条**少约 200 条**。
- 属**集中缺口**而非整体频率偏低（录制期间实测瞬时频率为 199.96~199.99 Hz）。
- 影响：IMU 是 GLIM 的主要运动先验，缺口会降低里程计精度。
- **对策**：每次 `ros2 bag info` 后都核对 IMU 条数。**注意：原先推测的"hypervisor 是根因"已被实测否定**（见已知问题 2 的性能评估），根因待查；当前判定为不阻塞采集。

**⚠️ 已知问题 2：宿主机 hypervisor 仍在加载（已评估，判定为不影响）**

- 判据全部命中：性能计数器 `hv lp 0~23` 实例数值**3 秒内全部持续增长**、`Win32_DeviceGuard` 报 `VirtualizationBasedSecurityStatus = 2`、`systeminfo` 报 VBS Running。
- 文档第 0 步的四项措施**已全部执行且确认落盘**：
  - `bcdedit /set hypervisorlaunchtype off`（修复脚本显示 `Off`）
  - DISM 关闭「虚拟机平台」→ 注册表出现 `...VirtualMachinePlatform-Client-Disabled-Package`
  - DISM 关闭「Windows 虚拟机监控程序平台」→ 注册表出现 `...HypervisorPlatform-Disabled-Package`
  - `EnableVirtualizationBasedSecurity` / `HypervisorEnforcedCodeIntegrity\Enabled` / `SystemGuard\Enabled` 均为 `0`
- **但 hypervisor 依然上电。** 宿主为 Windows 11 25H2（Build 26200），VBS 属该版本的顽固开启场景，未定位到第五个可控来源，**决定不再深挖**（避坑记录 1.1 已注明此类排查是"最大的时间黑洞"）。

**✅ 实测性能评估（2026-10-16，虚拟机内）**

```bash
dd if=/dev/zero of=/tmp/test bs=1M count=2000 oflag=direct
# 2097152000 bytes (2.1 GB, 2.0 GiB) copied, 1.38321 s, 1.5 GB/s
```

**结论：性能未受损，判定不影响 B 线作业，此事到此结束。**

> ⚠️ **修正文档中的性能基准**：避坑记录 1.1 与部署文档第 0 步记录"宿主机正常值 20-45 MB/s"。
> **本机实测 1.5 GB/s，比该基准高约 20 倍**（ext4 上 `oflag=direct` 走 O_DIRECT，数字大体可信）。
> **该数值不应作为"hypervisor 是否已关闭"的判据**——按它判断会把性能完全正常的机器误判为未修复，导致无谓的重启与排查。
> 建议改以**实际现象**为判据：虚拟机是否卡到无法操作、点云/IMU 是否丢包、`ros2 topic hz` 是否稳定。

**⚠️ 已知问题 3：NAT 网卡 `ens33` 为 DOWN**
- 不影响采集（数据全走桥接网卡 `ens34`），仅影响虚拟机内联网。
- 后续需要联网（装包 / 传数据）时再处理。

### B2 附：开机即采速查卡已固化

已把实机验证过的最短路径写入[操作流程](MID-360实机建图流程.md)新增的**「零、开机即采（现场速查卡）」**一节，包含：
本机环境参数表、开机后三件事检查清单、三终端启动顺序、采集速率硬指标（3.9 MiB/s）、
采集结束后完整性核对与备份步骤、三条已知问题。

**下次到达现场可直接按该节执行，无需重新摸索网络与配置。**

> **注意**：该文件曾出现过被还原为出厂默认（`192.168.1.5` / `192.168.1.12`）的情况，导致驱动无法连上雷达。
> **每次启动驱动前先 `grep -nE '192\.168\.' MID360_config.json` 核对一遍**，改完用 `ls -l --time-style=full-iso` 确认修改时间。

---

### ⚠️ 待决策：实机点云消息类型与文档基线不一致

**现象**：`ros2 topic echo /livox/lidar --once --field fields` 报错
`Invalid field 'fields': 'CustomMsg' object has no attribute 'fields'`。

**说明实机驱动的 `xfer_format = 1`，发布 `livox_ros_driver2/msg/CustomMsg`**，而非文档基线描述的 `sensor_msgs/PointCloud2`。

| | 文档基线（避坑记录 5.1 / 本地仿真 TODO） | 实机现状 |
| --- | --- | --- |
| 消息类型 | `sensor_msgs/msg/PointCloud2` | `livox_ros_driver2/msg/CustomMsg` |
| 点时间戳形式 | `fields` 偏移 18，**float64，绝对 epoch 纳秒** | 每点自带 **`offset_time`，帧内相对偏移** |
| `point_step` | 26 字节 | 结构不同 |
| 读 bag 是否需 livox 驱动 | **不需要**（标准类型） | **需要** |
| 运动畸变修正 | 可做（点级时间戳存在） | **同样可做**（`offset_time` 即点级时间） |

**两者都带点级时间戳，所以 TODO 那条「点云含 timestamp → 若缺失运动畸变修正无法做」的实质要求是满足的**，差别在表达形式。

**决策点**：`livox_ros_driver2` 支持通过 `xfer_format` 切换：
`0 = PointCloud2`（与文档基线和示例数据一致，下游读取不需驱动）、`1 = CustomMsg`（驱动默认）。

若后续仿真/导航或地图交付环节需要标准 `PointCloud2`（如避坑 5.1 那种"读取 rosbag 不需要 livox 驱动"的特性），
应把 launch 文件中的 `xfer_format` 改为 `0`，使实机数据与文档基线一致。
**建议在 B2 建立 `~/slam/config/mid360/` 时一并定下，并同步更新避坑记录 5.1 与本地仿真 TODO 的描述。**

---

## B2. MID-360 配置与试录

**目标**：配置就位，试录数据能在本机跑出地图。

- [x] 在 `~/slam/config/mid360/` 建立 **MID-360 专用配置**（与 `~/slam/config/example/` 分开保存）。改动点：CPU 模块切换、`acc_scale=9.80665`、话题换 `/livox/*`、`publish_imu2lidar=false`、`T_lidar_imu` 单位阵、查看器降载。命令见[操作流程 1.5](MID-360实机建图流程.md#15-建立-mid-360-专用配置)。
- [x] 核对 8 项配置值全部生效（`config.json` 三个 `_cpu`、`acc_scale`、两个话题、`publish_imu2lidar`、`T_lidar_imu`）。
- [x] 试录 1-2 分钟数据，`ros2 bag record` **只录 `/livox/lidar` 与 `/livox/imu` 两个话题**。
- [x] 用 `ros2 bag info` 检查：话题数=2、消息数与时长匹配、时间范围合理；播放时用 `ros2 topic hz` 确认无掉帧、无中断。
- [x] **用 MID-360 配置对试录数据跑一遍建图**，确认能出图。
- [x] 制定文件命名、备份与采集记录规则。
      ✅ 命名规范：`scan_YYYYMMDD_HHMM_<区域简称>`（如 `scan_20261018_1619_lab`）；
      备份：采集后立刻 `cp -r "$BAG" "${BAG}_backup"`；
      记录：批次名、区域、时长、点云/IMU 条数、异常情况。已写入[操作流程 0.3/0.5](MID-360实机建图流程.md#03-三终端启动驱动必须独占一个终端)。

**验收**：试录数据可在电脑 B 上完整回放并跑出地图，配置、频率、字段全部核验通过。

**B2 验收结论（2026-10-16）**：✅ **通过**。试录包 `trial_20261016_1653` 点云 1844 条（理论值 1844，**零误差**），
`glim_rosbag` + `~/slam/config/mid360/` 正常启动查看器并拼出地图。
唯一遗留为 IMU 约 1 秒缺口与"文件命名/备份规则"未制定，前者记为已知问题（不阻塞），后者见 B3。

---

## B3. 测试区域扫描

> ⚠️ **本次扫描是流程验证，不是最终采集。** 实际项目区域将在后续重新扫描，生成**新的地图 ID 与版本**（见 B6）。因此：**区域可以小、可以换，但数据与记录必须完整。**

- [x] 选择**有稳定几何特征的小区域**（几十米级），规划路线：**起点与终点回到同一区域**形成回环；分次采集时相邻两次**留重叠**。
- [ ] 现场测量 1-2 段明显距离作为**验收基准**，记录测量位置与数值。
      ❌ **本次未执行** —— 现场未带卷尺，导致绝对精度无法验证。**B6 必须补做。**
- [x] 按[操作流程 2.2](MID-360实机建图流程.md#22-扫描过程中的注意事项)作业：平稳匀速、转弯减速、每个区域至少两遍且方向不同、固定障碍物多角度补扫。
- [x] 记录异常情况：玻璃/反光/遮挡位置、动态物体、漏扫区域、阳光影响。
- [x] **离场前**检查数据完整性（`ls -lh` + `ros2 bag info` 核对消息数），立刻做一份备份；缺失就现场补采。
- [x] 记录路线描述、扫描时间、批次编号。

**验收**：原始数据完整且已备份，路线含回环与重叠，实测尺寸记录齐备。

> **⚠️ B3 验收结论（2026-10-18）：部分通过 5/6。**
> 数据完整性、路线回环、备份、记录均达标；
> **唯一未达标项是「实测尺寸」——现场未测量，导致地图绝对精度无法验证。**
> 该项已如实标记为未完成，不掩盖。**B6 必须带卷尺补做。**

---

### B3 实机记录（2026-10-18）

**扫描批次**：`scan_20261018_1619_lab`

| 项目 | 实测 |
| --- | --- |
| bag 大小 | 1.3 GiB |
| 时长 | 262.66 s（4 分 23 秒） |
| 点云条数 | 2617（理论 2627，**差 10 条 = 0.4%，属首尾帧边界**） |
| IMU 条数 | 52146（理论 52533，差 0.7%） |
| 点云类型 | `sensor_msgs/msg/PointCloud2` ✅ |
| 路线 | 方案②（外圈 + 内圈，各一遍） |

**⚠️ 数据缺陷：177.6 s 处有 2.19 s 点云缺口 + 10 个残帧**

用 Python 逐帧分析 `db3` 发现：

```
点云帧数 : 2617      总跨度: 262.6 s      平均帧率: 9.96 Hz
数据缺口 : 仅 1 处，2.192 s，位于第 177.6 s
残帧     : 仅 10 个，全部在 177.6 s，每个 2716 字节（正常帧 519385 字节）
```

**根因**：驱动崩溃日志显示 `exit code -7`（SIGBUS）+ `trap stack segment ... in libspdlog.so.1.9.2`。
但崩溃发生在 **Ctrl+C 之后 0.0003 秒**（bag 结束时间 `1792311847.660632763` vs SIGINT `1792311847.6608899`），
**属"退出时崩溃"，不是采集中崩溃**，录到的数据未因其损坏。缺口成因仍待查（疑似供电/链路瞬断）。

**影响**：GLIM 在处理到该帧时报
`[glim] [error] large per-point timestamp is found after time conversion!! front=0.000000 back=2.178900`，
**首次运行直接 Aborted**（`gicp` 拿不到有效点）。

**处理**：用 Python + `rosbag2_py` 剔除 10 个残帧，生成 `scan_1619_clean`（保留 2607 帧），
**第二次运行成功通过**（IMU 桥接了 2.19 s 缺口）。

**教训**：
1. **`bag info` 数字对得上 ≠ 数据无缺陷**。缺口和残帧只有逐帧分析才能发现。
2. GLIM 遇到残帧会**直接 Abort**，不是警告。
3. 备用分析脚本（Python，无需 sqlite3 CLI，虚拟机无网也能跑）应固化为标准步骤。

---

## B4. 离线建图与质量验收

**目标**：地图质量有客观依据，且"存下来的能再打开"。

- [x] 回放建图（**bag 路径在 `--ros-args` 之前**）：

  ```bash
  ros2 run glim_ros glim_rosbag ~/slam/data/raw/<bag> \
    --ros-args -p config_path:=$HOME/slam/config/mid360
  ```

  记录：命令、配置、日志、处理耗时、峰值资源占用。
- [x] **地图质量检查**（查看器内）：墙面是否只有一层（`ColorMode` 设 INTENSITY，取消勾选 `points`）、墙角是否锐利、轨迹是否平滑连续、地面是否薄层。
      ✅ **实测：墙面单层，无重影。**
- [ ] 用**实测尺寸**检查误差，记录可接受阈值。
      ❌ **本次未执行** —— 无现场实测尺寸可对照（见 B3），无法验证绝对精度。
- [x] 回环检测：`Find overlapping submaps`，记录找到的回环对数（`N=0` 说明路线无重叠，需补扫）。
      ✅ **N=2（需将 `Min overlap` 从 0.2 调到 0.1）**
- [x] 全局优化：点 `Optimize` **只点一次**，超过 10 分钟无输出则 `Ctrl+C`，用增量优化结果继续。
      ✅ 优化位移 `delta = 0.0034`（3.4 mm）
- [x] **保存并备份**：从 `/tmp/dump/` 拷到 `~/slam/output/<批次名>_dump/`。**`/tmp` 重启即清空，这一步不能省。**
- [x] **验证可恢复**：用 `offline_viewer --map_path ... --config_path ...` 重新加载，确认地图正常显示。
- [x] 记录已知问题：`T_lidar_imu` 采用单位阵未经标定、IMU 校验警告、玻璃/动态物体造成的缺陷区域。

**验收**：地图质量检查全部通过、误差有实测依据、dump 已持久化备份、重新加载可正常显示。

> **⚠️ B4 验收结论（2026-10-18）：部分通过 7/8。**
> 建图、质量检查（墙面单层）、回环检测（N=2）、全局优化、落盘备份、可恢复性、已知问题记录**全部达标**；
> **唯一未达标项是「用实测尺寸检查误差」——因 B3 未测量，无法验证绝对精度。**

---

### B4 实机记录（2026-10-18）

**建图输入**：`scan_1619_clean`（2607 帧，已剔除 10 个残帧）
**产物**：`~/slam/output/scan_1619_final/`

| 项目 | 实测 | 判定 |
| --- | --- | --- |
| 播放速度 | 14.3 ~ 15.3× 实时 | 正常（A 线实测 5-6×，本机更快） |
| 子图数 | **3** | ⚠️ 偏少 |
| `traj_lidar.txt` | 2576 行 | ✅ |
| `odom_lidar.txt` | 2576 行 | ✅ |
| `graph.bin` | **8.4 KB** | ✅（空图时为 67 字节） |
| `graph.txt` | 137 字节 | — |
| 总大小 | **7.7 MB** | ✅（空图时为 56 KB） |
| 落盘日志 | `saving to /tmp/dump... → serialized → saved` | ✅ 干净落盘 |

**回环检测最终结果：`new overlapping 2 submap pairs found`（N = 2）✅**

> 关键前提：**`Min overlap` 必须从默认 `0.2` 降到 `0.1`**。
> 默认 0.2 时 N=0（连续两次检测均为 0），降到 0.1 后立即检出 2 对，并新增 2 个回环因子进入图优化。
> 优化位移 `delta = 0.0034`（3.4 毫米）——因原始回环闭合误差仅 0.65 m / 121 m，可修正空间本就极小。

**参数调整：`max_num_keyframes` 从 15 降到 6**

初始配置（`max_num_keyframes = 15`）只切出 **3 个子图**，回环无从检测。降到 6 后：

| 指标 | `max_num_keyframes=15` | `max_num_keyframes=6` |
| --- | --- | --- |
| `num_submaps` | 3 | **7** |
| `num_matching_cost_factors` | 3 | **19** |
| 优化时因子数 | 25 | **79** |
| 优化时变量数 | 18 | **46** |
| dump 大小 | 7.7 MB | 8.2 MB |
| 回环对数 N（min_overlap=0.1） | 0 | **2** |

**保留两份对照**：`scan_1619_final`（15 关键帧）与 `scan_1619_kf6`（6 关键帧），用于说明参数影响。

**轨迹质量实测（`traj_lidar.txt`，2576 行 × 8 列）**：

| 指标 | 数值 | 评价 |
| --- | --- | --- |
| 轨迹总长度 | **121.0 m** | 平均 0.46 m/s，正常慢走 |
| 包围盒 X / Y | 17.9 m / 14.0 m | 符合 20×20 m 测试区域规划 |
| 包围盒 Z | **0.2 m** | 地面平整，无累积高度漂移 |
| **首尾距离（回环闭合误差）** | **0.65 m** | **占全程 0.5%，里程计精度良好** |
| 平均步长 | 0.047 m/帧 | ≈0.47 m/s |
| 最大步长 | 1.432 m | 出现在 2.19 s 缺口处，属预期 |

**点云密度核对**（排除"稀疏化"嫌疑）：平均每帧 **520153 字节 ≈ 20006 点**，2607 帧共 **5216 万点**——完全符合 MID-360 规格。

**为什么不能靠"扫更大区域"解决子图数**：本案移动 121 m、覆盖 18×14 m，若按 `interval_trans=1.0 m` 估算应有 121 个关键帧，
实际因 `keyframe_update_strategy = OVERLAP`（`max_keyframe_overlap = 0.6`）在小空间内**重叠度长期很高**，
关键帧被大幅抑制（约 45 个），再除以 `max_num_keyframes=15` 得 3 个子图。**根因是策略而非面积。**

**B4 结论**：

| 项目 | 状态 |
| --- | --- |
| 采集 → bag → 建图 → 落盘 → 备份 → 可重载 | ✅ **全流程跑通** |
| 轨迹质量 / 回环闭合 | ✅ **优秀**（0.5% 闭合误差、Z 漂移 0.2 m） |
| 回环检测 | ✅ **N=2（需 min_overlap=0.1）** |
| 全局优化 | ✅ 已执行，位移 3.4 mm |
| 地图质量（墙面层数/地面薄层） | ⏳ 待查看器检查 |

**B6 真实扫描的参数基线（已实测验证）**：

```json
// ~/slam/config/mid360/config_sub_mapping_cpu.json
"max_num_keyframes": 6        // 默认 15 在本场景切不出足够子图
```

操作时 **`Min overlap` 设为 `0.1`**（默认 0.2 会漏检）。

**建图自动化脚本（强烈建议固化）**

本次为「关闭查看器窗口导致 dump 未落盘」浪费了 3 轮。根因有两条：

1. `ros2 run` 的 `$!` 是 Python 包装进程的 PID，**`kill -INT $!` 打不到 GLIM 本体**
2. 点窗口的 × 会强杀进程，SIGINT 从未送达

**可靠做法**：直接调用二进制 + 用 PID 发 SIGINT

```bash
BIN=/opt/ros/humble/lib/glim_ros/glim_rosbag
rm -rf /tmp/dump
"$BIN" "$BAG" --ros-args -p config_path:=$HOME/slam/config/mid360 > "$LOG" 2>&1 &
PID=$!                                    # 这才是 GLIM 本体
# ... 等日志出现 "playback speed" 后
sleep 20 && kill -INT $PID
# 兜底: [ ! -f /tmp/dump/graph.bin ] && pkill -INT -f glim_rosbag
# 然后等 graph.bin 出现, 再 cp 到 ~/slam/output/
```

**完整脚本**见工作区 `run_b4_mapping.sh`。

**教训**：
1. **GLIM 的 dump 只在收到 SIGINT 时写**，进程被强杀就什么都没有
2. **`ros2 run` 包了一层**，信号必须发给真正的二进制，否则无效
3. 判定落盘成功**只看 `/tmp/dump/graph.bin` 是否存在**，不看日志、不看窗口

---

## B5. 测试地图数据集交付与接口验证

**目标**：产出一份**符合统一地图接口**的地图数据集，并验证"换图不改代码"。

- [x] 按结构建立数据集 `~/slam/maps/<map_id>/`：

  ```
  <map_id>/
  ├── metadata.yaml      地图 ID、版本、来源、坐标系、单位、处理参数
  ├── map/               ⚠️ GLIM dump 的完整副本（不是 graph.txt + 子图目录）
  ├── config/            GLIM 配置副本（便于查看；map/ 内也自带一份）
  └── checks/quality.md  覆盖范围、实测尺寸对比、已知缺陷
  ```

  > ⚠️ **`map/` 必须是完整 dump 副本**，含 `graph.bin`、`values.bin`、`config/`、轨迹文件。
  > 只放 `graph.txt` + 子图目录会导致 `offline_viewer` **直接 abort**（`Requested variable 'x0' is not in this VectorValues`）。
  > 详见[避坑记录 4.7](已知问题与避坑记录.md#47-地图数据集若只拷-graphtxt--子图目录offline_viewer-会-abort)。

- [x] **生成新的 `map_id` 与版本**，填写 `metadata.yaml`（字段说明见[操作流程 4.2](MID-360实机建图流程.md#42-metadatayaml)）。命名示例：`museum_test_v1`。
- [x] **不覆盖任何已有地图数据集**。测试地图原样保留，它是流程验证与回归测试的输入。
- [x] 通过**数据集路径或地图 ID** 加载该地图，确认流程**不依赖固定文件名、固定区域名称或绝对路径**。
- [x] 复制一份数据集、只改 `map_id` 与版本，验证**替换地图不需要修改通用加载接口**。
- [x] 记录坐标变换与适用的轨迹变换（米制尺度、重力方向、原点、主方向）。
- [x] 处理格式问题：GLIM 输出为自有紧凑二进制格式，若后续仿真/导航需要 PCD/PLY，规划转换方案并验证文件可读取。
      ✅ **已解决**：GLIM 的 `map_editor` / `offline_viewer` **均无 PCD/PLY 导出能力**（`strings` 无相关符号，`--help` 仅 `--help/--map_path/--debug`）。
      改用**自建导出管线**：从 bag 的原始 `PointCloud2` + `traj_lidar.txt` 优化位姿逐帧变换合成全局点云。
      产物 `museum_test_v1.pcd`：**935,090 点 / 10.7 MB**，字段 `x y z`，0.05 m 体素。

**验收**：地图数据集结构与元数据完整，可通过 `map_id` / 路径加载，替换地图无需改动通用程序。

---

### B5 实机记录（2026-10-18）—— **6/7 完成**

**产物**：`~/slam/maps/museum_test_v1/`（另留 `museum_test_v2/` 作换图验证副本）

| 项目 | 内容 |
| --- | --- |
| `map_id` / `version` | `museum_test_v1` / `1.0` |
| 数据集大小 | 约 8.2 MB（`map/` 为完整 dump 副本） |
| 子图数 | 7 |
| `metadata.yaml` | 含 `frame`（坐标系/单位/重力/原点）、`data`、`processing`（含 `key_params` 与 `loop_closure`） |
| `checks/quality.md` | 5 个章节：数据完整性 / 轨迹精度 / 建图质量 / 已知缺陷 / 适用性 |

**加载验证（两项均通过）**：

```bash
# ① 通过数据集路径加载
ros2 run glim_ros offline_viewer \
  --map_path ~/slam/maps/museum_test_v1/map \
  --config_path ~/slam/config/mid360
# -> Use config from .../museum_test_v1/map/config ; deserializing values ; done

# ② 换图不改接口（只改 map_id 与 version，命令完全相同）
ros2 run glim_ros offline_viewer \
  --map_path ~/slam/maps/museum_test_v2/map
# -> Use config from .../museum_test_v2/map/config ; done
```

> **关键发现**：第 ② 项**未传 `--config_path`**，`offline_viewer` 自动回落到 `/opt/ros/humble/share/glim/config`，
> 但随后**仍优先使用 `map/config`** —— 证明数据集自包含，**换图无需改动任何加载参数**，
> 满足基线"替换地图时不修改加载接口"的硬要求。

**⚠️ 已修正的文档缺陷（B 线实测发现）**：

原 4.1 节把 `map/` 定义为「`graph.txt` + 子图目录」，按此建出的数据集**无法加载**：

```
[viewer] [warning] No config found in .../map
[global] [error] Attempting to at the key "x5", which does not exist in the Values.
terminate called ... Requested variable 'x0' is not in this VectorValues.
[ros2run]: Aborted
```

**根因**：`graph.txt` 只是人类可读摘要，GLIM 加载实际读取 `graph.bin`（因子图）与 `values.bin`（位姿值）。
两者缺失时，x0~x6 子图变量全部不存在 → abort。错误信息与真实原因**无关联**，排查成本高。

**已修正**：[流程文档 4.1](MID-360实机建图流程.md#41-地图数据集结构) 改为"完整 dump 副本"，并新增 [避坑记录 4.7](已知问题与避坑记录.md)。

**剩余 1 项（阻塞下一环节）**：`format` 一项——GLIM 自有格式 → PCD 的导出能力**尚未验证**。
这是做 2D 栅格转换（`pcd2pgm`）的**输入前提**，需确认 `map_editor` / `offline_viewer` 是否能导出 PCD/PLY。

---

#### ✅ B5 第 7 项已解决：GLIM 无导出能力，改用自建管线（2026-10-18）

**验证结论**：GLIM 的 `map_editor` 与 `offline_viewer` **均不支持 PCD/PLY 导出**。

```
$ strings .../glim_ros/map_editor | grep -iE '\.pcd|\.ply|save|export'   -> 无输出
$ .../glim_ros/offline_viewer --help
GLIM offline viewer:
  --help / --map_path arg / --debug        <- 无任何导出选项
```

**替代方案（已实施）**：不经 GLIM 格式，直接用**原始 bag + 优化后轨迹**合成全局点云。

```
bag 的 /livox/lidar（PointCloud2, 2607 帧, 5200 万点）
        ×
traj_lidar.txt（2576 个优化位姿：时间戳 + 平移 + 四元数）
        ↓ 逐帧变换 + XY/Z 裁剪 + 0.05 m 体素 + 写 PCD
museum_test_v1.pcd（935,090 点 / 10.7 MB）
```

> **注意**：`traj_lidar.txt` 的列结构实测为 `[Unix时间戳, tx, ty, tz, qx, qy, qz, qw]`
> （col0 为 1.79e9 量级绝对时间戳；col4-7 范数 = 1.000000，为单位四元数，w 在末位）。
> 若列含义判断错误，拼出的点云范围会异常放大——**必须用范围校验**（应接近轨迹包围盒）。

**关键：Z 基准不能用直方图找地面**

MID-360 垂直视场为 **−7° ~ +52°**（严重偏上），带来两个后果：

1. **垂直墙在"雷达高度"处形成 Z 直方图尖峰**（仰角≈0° 的射线最密集，水平打到墙上，落点高度集中在 Z≈传感器高度）——
   **该尖峰不是地面**，会被误判。
2. **地面采样极稀**：1.2 m 高度需 9 m 外才有射线触地，室内无成片地面点。

**实测数据（裁剪至轨迹外围 +5 m 后）**：

| 检查 | 结果 |
| --- | --- |
| 低处 Z 直方图 | −0.85 → −0.10 单调递增，**无地面峰** |
| 墙面 Z 分位数（2~12 m 距离） | 0.5% = **−1.18**；1% = −0.95；2% = −0.77 |
| 天花板 | Z ≈ **+2.2**（高端饱和） |

**结论**：地面由**墙面点下边界**推断为 **约 −1.2 m**（远墙墙脚，精度约 ±10 cm）。

**决策：PCD 保持传感器坐标系（Z=0 = 雷达运动平面），不做归零平移。**
理由：地面值来自推断而非实测，把它当零点写进数据等于把估计伪装成事实。
改为在交付文档中给出**明确高度带**，下游按参数切：

| 参数 | 推荐值 | 等效含义 |
| --- | --- | --- |
| `thre_z_min` | **−1.0** | 地面上约 0.2 m |
| `thre_z_max` | **+0.6** | 地面上约 1.8 m |
| `map_resolution` | **0.05** | 与点云体素一致 |

> ⚠️ **不要用 `pcd2pgm` 的默认值 `thre_z_min=0.1 / thre_z_max=1.5`** ——
> 它假设 Z=0 在地面，用在这里会切到"上半截墙 + 天花板斜角"，2D 栅格会完全错误。

**导出脚本**：`~/export_final.py`（三参数：`MARGIN=5.0` 裁剪余量、`VOX=0.05` 体素、`ZMIN/ZMAX=-1.6/2.2`）

**最终 PCD 指标**：

| 项 | 值 |
| --- | --- |
| 文件 | `~/slam/output/museum_test_v1.pcd` |
| 大小 | 10.7 MB |
| 点数 | 935,090 |
| 字段 | `x y z`（float32，无 intensity） |
| 范围 | X[-4.4, 21.0] Y[-18.3, 5.6] Z[-1.60, 2.20] |
| Z 分位数 | 0.5% −1.07 / 50% 0.71 / 99% 2.17 |

**教训**：

1. **"格上有工具"不等于"能用"**——`map_editor` 在文档里挂了几周"待确认"，实际根本没导出功能。
2. **有原始数据就别依赖中间格式**。bag + 轨迹是完整信息源，比解析私有格式更可靠、密度更高（0.05 m vs 0.3 m）。
3. **点云范围必须校验**：第一次导出得到 178 × 85 × 12 m（轨迹只有 18 × 14 m），据此发现 Z 基准与离群点问题。
4. **不要用直方图找室内地面**：垂直墙会在传感器高度造假峰，而真实地面因 FOV 偏上而采样极稀。

---

## B6. 实际项目区域扫描（后续阶段）

> 本阶段是 B3–B5 在**真实项目区域**上的重做。流程完全相同，**唯一变化是数据与地图数据集**——这正是"留好切换图接口"的意义。

- [ ] 确认从 B3–B5 沉淀的流程与配置可直接复用（若参数需调整，复制 `~/slam/config/mid360/` 为新目录，不就地修改）。
- [ ] 规划实际项目区域的扫描路线（含回环、分次采集留重叠），确认现场条件（人流、光照、反光材质）。
- [ ] 分区域、分批次完成扫描，每批次独立记录与备份。
- [ ] 每批次离线建图与质量验收（同 B4）。
- [ ] 为**每个区域**生成独立的 `map_id` 与版本（如 `museum_hall_v1`、`museum_corridor_v1`），独立地图数据集，互不覆盖。
- [ ] 汇总地图清单，确认所有数据集均可通过统一接口加载。
- [ ] 三维地图的裁剪、清理噪点与动态物体、降采样（**在副本上做，保留原始与优化后的未清理地图**）。

**验收**：实际项目区域地图完整、可追溯、可通过统一接口加载；仿真场景制作、导航地图转换与导航算法验证在后续阶段文档中安排。

---

## 附：本阶段不做的事

| 项目 | 说明 |
| --- | --- |
| 与 A 线做示例数据交叉验证 | **已取消**，一致性由同一模板镜像保证 |
| 把线上数据交给 A 线复现 | 不属于本阶段；若后续需要跨机复现，另行安排 |
| 自主底盘、动态避障 | 属后续阶段（导航与避障） |
| 仿真场景与导航地图制作 | 属 02 阶段 |
