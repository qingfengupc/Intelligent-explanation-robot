#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bag + 优化轨迹 → 全局 PCD

原理
----
GLIM 的子图点云是 0.3 m 体素降采样。bag 里的原始 PointCloud2 是全密度，
traj_lidar.txt 是优化后的位姿。用优化位姿把原始点云逐帧变换到世界系，
即可得到比子图更密的全局点云，且不依赖 GLIM 的私有格式。

用法
----
  python3 export_pcd.py --bag <bag> --traj <traj_lidar.txt> --out <out.pcd>
                        [--margin 5.0] [--voxel 0.05]
                        [--zmin -1.6] [--zmax 2.2] [--topic /livox/lidar]

依赖：numpy、ROS 2（rosbag2_py / rclpy / sensor_msgs）

注意
----
* traj_lidar.txt 的列结构为 [Unix时间戳, tx, ty, tz, qx, qy, qz, qw]。
  脚本会做两项自检：col0 是否像绝对时间戳、四元数模长是否为 1。
* 导出后务必检查打印出的「点云范围」，应与「轨迹包围盒 + 2*MARGIN」相当。
"""
import argparse
import re
import sys

import numpy as np


def quat_to_rot(q):
    """四元数 (x, y, z, w) → 3x3 旋转矩阵，兼容非单位四元数"""
    x, y, z, w = q
    n = x * x + y * y + z * z + w * w
    if n < 1e-12:
        return np.eye(3)
    s = 2.0 / n
    return np.array([
        [1 - s * (y * y + z * z), s * (x * y - z * w), s * (x * z + y * w)],
        [s * (x * y + z * w), 1 - s * (x * x + z * z), s * (y * z - x * w)],
        [s * (x * z - y * w), s * (y * z + x * w), 1 - s * (x * x + y * y)],
    ])


def points_xyz(msg):
    """从 PointCloud2 里按字段偏移直接取 x/y/z，比逐点解析快两个数量级"""
    names, formats, offsets = [], [], []
    for f in msg.fields:
        if f.name in ('x', 'y', 'z'):
            names.append(f.name)
            offsets.append(f.offset)
            formats.append('<f4' if f.datatype == 7 else '<f8')   # 7=FLOAT32, 8=FLOAT64
    if len(names) != 3:
        return None
    dtype = np.dtype({'names': names, 'formats': formats,
                      'offsets': offsets, 'itemsize': msg.point_step})
    arr = np.frombuffer(msg.data, dtype=dtype)
    return np.stack([arr['x'], arr['y'], arr['z']], axis=1).astype(np.float32)


def load_traj(path):
    traj = np.loadtxt(path)
    if traj.ndim != 2 or traj.shape[1] < 8:
        sys.exit('轨迹文件列数不足 8 列：%s' % path)

    ts = traj[:, 0]
    pos = traj[:, 1:4]
    quat = traj[:, 4:8]

    # --- 自检 1：col0 是否为绝对时间戳 ---
    if ts[0] < 1e8:
        sys.exit('轨迹第 0 列不像 Unix 时间戳（首值 %.3f）。\n'
                 '若为相对时间或序号，需先与 bag 的时间基准对齐。' % ts[0])

    # --- 自检 2：四元数模长 ---
    norms = np.linalg.norm(quat, axis=1)
    if abs(norms.mean() - 1.0) > 0.01:
        sys.exit('col4~col7 不是单位四元数（模长均值 %.6f）。\n'
                 '可能列顺序不是 (qx, qy, qz, qw)，或该文件不是四元数。' % norms.mean())

    print('轨迹位姿: %d   时间 %.3f ~ %.3f' % (len(ts), ts[0], ts[-1]))
    print('轨迹包围盒 X[%.1f, %.1f] Y[%.1f, %.1f] Z[%.2f, %.2f]' % (
        pos[:, 0].min(), pos[:, 0].max(),
        pos[:, 1].min(), pos[:, 1].max(),
        pos[:, 2].min(), pos[:, 2].max()))
    return ts, pos, quat


def write_pcd(path, pts):
    header = (
        '# .PCD v0.7\n'
        'VERSION 0.7\n'
        'FIELDS x y z\n'
        'SIZE 4 4 4\n'
        'TYPE F F F\n'
        'COUNT 1 1 1\n'
        'WIDTH %d\n'
        'HEIGHT 1\n'
        'VIEWPOINT 0 0 0 1 0 0 0\n'
        'POINTS %d\n'
        'DATA binary\n'
    ) % (len(pts), len(pts))
    with open(path, 'wb') as f:
        f.write(header.encode('ascii'))
        f.write(np.ascontiguousarray(pts, dtype=np.float32).tobytes())


def main():
    ap = argparse.ArgumentParser(description='bag + 优化轨迹 → 全局 PCD')
    ap.add_argument('--bag', required=True, help='bag 目录（sqlite3 存储）')
    ap.add_argument('--traj', required=True, help='traj_lidar.txt 路径')
    ap.add_argument('--out', required=True, help='输出 PCD 路径')
    ap.add_argument('--topic', default='/livox/lidar', help='点云话题名')
    ap.add_argument('--margin', type=float, default=5.0, help='轨迹包围盒外扩米数（XY 裁剪）')
    ap.add_argument('--voxel', type=float, default=0.05, help='体素降采样分辨率，0 表示不降采样')
    ap.add_argument('--zmin', type=float, default=-1.6, help='高度裁剪下限')
    ap.add_argument('--zmax', type=float, default=2.2, help='高度裁剪上限')
    args = ap.parse_args()

    # 延迟导入，便于 --help 在无 ROS 环境下也能用
    try:
        from rosbag2_py import SequentialReader, StorageOptions, ConverterOptions
        from rclpy.serialization import deserialize_message
        from sensor_msgs.msg import PointCloud2
    except ImportError as e:
        sys.exit('需要 ROS 2 环境（先 source /opt/ros/humble/setup.bash）：%s' % e)

    ts, pos, quat = load_traj(args.traj)

    x0 = pos[:, 0].min() - args.margin
    x1 = pos[:, 0].max() + args.margin
    y0 = pos[:, 1].min() - args.margin
    y1 = pos[:, 1].max() + args.margin
    print('裁剪框 X[%.1f, %.1f] Y[%.1f, %.1f] Z[%.1f, %.1f]' % (
        x0, x1, y0, y1, args.zmin, args.zmax))

    reader = SequentialReader()
    reader.open(StorageOptions(uri=args.bag, storage_id='sqlite3'),
                ConverterOptions('cdr', 'cdr'))

    buf = []
    n_frames = 0
    dropped = 0
    while reader.has_next():
        topic, data, _ = reader.read_next()
        if topic != args.topic:
            continue
        msg = deserialize_message(data, PointCloud2)
        p = points_xyz(msg)
        if p is None or len(p) == 0:
            continue

        t = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        i = int(np.searchsorted(ts, t))
        i = min(max(i, 0), len(ts) - 1)
        if i > 0 and abs(ts[i - 1] - t) < abs(ts[i] - t):
            i -= 1

        w = p @ quat_to_rot(quat[i]).T + pos[i]
        keep = ((w[:, 0] > x0) & (w[:, 0] < x1) &
                (w[:, 1] > y0) & (w[:, 1] < y1) &
                (w[:, 2] > args.zmin) & (w[:, 2] < args.zmax))
        dropped += int((~keep).sum())
        if keep.any():
            buf.append(w[keep])

        n_frames += 1
        if n_frames % 600 == 0:
            print('  %d 帧, 累计 %d 点' % (n_frames, sum(len(a) for a in buf)), flush=True)

    if not buf:
        sys.exit('没有读到任何点云。检查 --topic 与 --bag 是否匹配。')

    print('处理帧数: %d   裁掉: %d 点' % (n_frames, dropped))
    pts = np.vstack(buf)
    del buf
    print('裁剪后: %d 点' % len(pts))

    if args.voxel > 0:
        vox = np.floor(pts / args.voxel).astype(np.int64)
        _, idx = np.unique(vox, axis=0, return_index=True)
        pts = pts[idx]
        print('%.2f m 体素后: %d 点' % (args.voxel, len(pts)))

    print('--- 必查 ---')
    print('点云范围 X[%.1f, %.1f] Y[%.1f, %.1f] Z[%.2f, %.2f]' % (
        pts[:, 0].min(), pts[:, 0].max(),
        pts[:, 1].min(), pts[:, 1].max(),
        pts[:, 2].min(), pts[:, 2].max()))
    print('Z 分位数 (0.5/1/5/50/95/99): %s' % ' '.join(
        '%.2f' % v for v in np.percentile(pts[:, 2], [0.5, 1, 5, 50, 95, 99])))

    write_pcd(args.out, pts)
    print('已写出: %s' % args.out)


if __name__ == '__main__':
    main()
