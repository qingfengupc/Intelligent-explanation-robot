#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bag 数据完整性检查

检查项
------
* 点云 / IMU 的条数、时间跨度、频率
* 点云帧间隔，定位断流位置
* 每帧点数分布，找出「残帧」（只有几百点的那种）

为什么必须跑
------------
`ros2 bag info` 的条数对得上，不代表数据没有缺陷。
本项目第一次采集时 bag info 显示 2617 帧完全正常，逐帧分析才发现
177.6 s 处有 2.19 s 断流，以及 10 个点数仅 2716（正常 519385）的残帧。
GLIM 遇到残帧会直接 abort，不是警告。

用法
----
  python3 check_bag.py <bag>
  python3 check_bag.py <bag> --min-points 10000

依赖：numpy、ROS 2（rosbag2_py / rclpy / sensor_msgs）
"""
import argparse
import sys

import numpy as np


def main():
    ap = argparse.ArgumentParser(description='bag 数据完整性检查')
    ap.add_argument('bag', help='bag 目录')
    ap.add_argument('--min-points', type=int, default=10000,
                    help='点数低于该值视为残帧（默认 10000）')
    ap.add_argument('--gap', type=float, default=0.15,
                    help='帧间隔超过该秒数视为断流（默认 0.15）')
    args = ap.parse_args()

    try:
        from rosbag2_py import SequentialReader, StorageOptions, ConverterOptions
        from rclpy.serialization import deserialize_message
        from sensor_msgs.msg import PointCloud2, Imu
    except ImportError as e:
        sys.exit('需要 ROS 2 环境（先 source /opt/ros/humble/setup.bash）：%s' % e)

    reader = SequentialReader()
    reader.open(StorageOptions(uri=args.bag, storage_id='sqlite3'),
                ConverterOptions('cdr', 'cdr'))

    print('话题:')
    for t in reader.get_all_topics_and_types():
        print('  %-28s %s' % (t.name, t.type))
    print()

    lidar_t, lidar_n = [], []
    imu_t = []
    bad_parse = 0

    while reader.has_next():
        topic, data, _ = reader.read_next()
        tname = topic.rsplit('/', 1)[-1].lower()
        if 'lidar' in tname or 'pointcloud' in tname:
            try:
                msg = deserialize_message(data, PointCloud2)
            except Exception:
                bad_parse += 1
                continue
            t = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
            lidar_t.append(t)
            lidar_n.append(int(msg.width) * int(msg.height))
        elif 'imu' in tname:
            try:
                msg = deserialize_message(data, Imu)
            except Exception:
                continue
            imu_t.append(msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9)

    if not lidar_t:
        sys.exit('没有找到点云话题')

    lt = np.array(lidar_t)
    ln = np.array(lidar_n)
    lt -= lt[0]

    print('=== 点云 ===')
    print('  帧数        : %d' % len(lt))
    print('  时间跨度    : %.2f s' % lt[-1])
    print('  平均频率    : %.2f Hz' % (len(lt) / lt[-1] if lt[-1] > 0 else 0))
    print('  点数 中位/最小/最大 : %d / %d / %d' % (
        int(np.median(ln)), int(ln.min()), int(ln.max())))

    dt = np.diff(lt)
    if len(dt):
        print('  帧间隔 中位/最大   : %.4f / %.4f s' % (np.median(dt), dt.max()))
        gaps = np.where(dt > args.gap)[0]
        if len(gaps):
            print('  --- 断流 %d 处 ---' % len(gaps))
            for g in gaps:
                print('      t=%.2f s 起，间隔 %.3f s' % (lt[g], dt[g]))
        else:
            print('  断流        : 无')

    bad = np.where(ln < args.min_points)[0]
    print()
    if len(bad):
        print('=== 残帧 %d 个（点数 < %d）===' % (len(bad), args.min_points))
        for b in bad:
            print('  第 %4d 帧  t=%9.3f s  点数 %6d  (中位的 %.1f%%)' % (
                b, lt[b], ln[b], 100.0 * ln[b] / np.median(ln)))
        print()
        print('建议：剔除这些帧后重存 bag（见 docs/02-建图流程.md 第三节），')
        print('      否则 GLIM 可能报 large per-point timestamp 并 abort。')
    else:
        print('=== 残帧：无 ===')

    if imu_t:
        it = np.array(imu_t)
        it -= it[0]
        print()
        print('=== IMU ===')
        print('  条数        : %d' % len(it))
        print('  平均频率    : %.2f Hz' % (len(it) / it[-1] if it[-1] > 0 else 0))

    if bad_parse:
        print('\n无法解析的消息: %d' % bad_parse)

    print()
    print('=== 结论 ===')
    ok = (len(bad) == 0) and (not len(dt) or dt.max() <= args.gap)
    print('  %s' % ('通过，可以进行建图' if ok else '有问题，先处理再建图'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
