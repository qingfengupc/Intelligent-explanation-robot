#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PCD → Nav2 栅格地图（pgm + yaml）

输出格式
--------
* `<out>.pgm`  : P5 二进制灰度，0=占据 254=自由 205=未知
                 注意 205 在 trinary 模式下 p = 1 - 205/255 = 0.196 < free_thresh 0.25，
                 会被 map_server 判为「自由」，因此未知区不会挡路。
* `<out>.yaml` : nav2_map_server 元数据（image/mode/resolution/origin/阈值）

做法
----
1. 按高度带筛选点云（高度带以**雷达运动平面为 0**，地面在上方约 -1.2）
2. 剔除「距轨迹 NEAR_R 内」的点 —— 那是持雷达的人/设备，不是环境
3. 投影到 XY 网格，有点的格子标记为占据
4. 从轨迹位置出发做 8 邻域 BFS 生长自由空间，限制在 FREE_R 半径内，
   避免顺着门窗漏到室外
5. 其余为未知

用法
----
  python3 make_grid.py --pcd <in.pcd> --traj <traj_lidar.txt> --out <out_prefix>
                       [--zmin -1.0] [--zmax 0.6] [--res 0.05] [--near-r 0.7]

判据
----
* 自由栅格占比应在 50%~80%
* 「轨迹种子被占据挡住」应为 0，否则说明自回波没滤干净（加大 --near-r）
"""
import argparse
import re
import sys
from collections import deque

import numpy as np


def read_pcd_xyz(path):
    """读取 PCD 的 x/y/z（支持 DATA binary + float32）"""
    raw = open(path, 'rb').read()
    key = b'DATA binary\n'
    i = raw.find(key)
    if i < 0:
        sys.exit('只支持 DATA binary 格式的 PCD')
    i += len(key)
    header = raw[:i].decode('ascii', 'ignore')

    m = re.search(r'POINTS (\d+)', header)
    if not m:
        sys.exit('PCD 头里没有 POINTS 字段')
    n = int(m.group(1))

    fields = re.search(r'FIELDS (.+)', header).group(1).split()
    if fields[:3] != ['x', 'y', 'z']:
        sys.exit('PCD 的 FIELDS 不是以 x y z 开头：%s' % fields)

    return np.frombuffer(raw[i:i + n * 12], dtype='<f4').reshape(-1, 3)


def main():
    ap = argparse.ArgumentParser(description='PCD → Nav2 栅格地图')
    ap.add_argument('--pcd', required=True)
    ap.add_argument('--traj', required=True, help='traj_lidar.txt（用于确定自由空间种子）')
    ap.add_argument('--out', required=True, help='输出前缀，会生成 <out>.pgm 与 <out>.yaml')
    ap.add_argument('--zmin', type=float, default=-1.0, help='高度带下限（雷达平面为 0）')
    ap.add_argument('--zmax', type=float, default=0.6, help='高度带上限')
    ap.add_argument('--res', type=float, default=0.05, help='栅格分辨率')
    ap.add_argument('--near-r', type=float, default=0.7, help='剔除距轨迹该半径内的点')
    ap.add_argument('--free-r', type=float, default=8.0, help='自由空间生长半径上限')
    args = ap.parse_args()

    pts = read_pcd_xyz(args.pcd)
    print('PCD 点数: %d' % len(pts))

    traj = np.loadtxt(args.traj)
    pos_all = traj[:, 1:3]
    pos = pos_all[::5]                     # 轨迹很密，抽样加速
    print('轨迹点: %d（抽样 %d）' % (len(pos_all), len(pos)))

    # --- 1) 高度带 ---
    band = (pts[:, 2] >= args.zmin) & (pts[:, 2] <= args.zmax)
    P = pts[band]
    print('高度带 [%.2f, %.2f]: %d 点 (%.1f%%)' % (
        args.zmin, args.zmax, len(P), 100.0 * len(P) / len(pts)))
    if len(P) == 0:
        sys.exit('高度带内没有点，检查 --zmin/--zmax')

    # --- 2) 剔除近距离自回波 ---
    dmin = np.full(len(P), 1e9, dtype=np.float32)
    for k in range(len(pos)):
        dx = P[:, 0] - pos[k, 0]
        dy = P[:, 1] - pos[k, 1]
        np.minimum(dmin, np.hypot(dx, dy), out=dmin)
    keep = dmin > args.near_r
    removed = int((~keep).sum())
    print('剔除距轨迹 %.2f m 内: %d -> %d 点（删 %d，%.1f%%）' % (
        args.near_r, len(P), int(keep.sum()), removed,
        100.0 * removed / len(P)))
    P = P[keep]
    if len(P) == 0:
        sys.exit('剔除后无点，减小 --near-r')

    # --- 3) 栅格化 ---
    res = args.res
    x0 = np.floor(P[:, 0].min() / res) * res
    y0 = np.floor(P[:, 1].min() / res) * res
    x1 = np.ceil(P[:, 0].max() / res) * res
    y1 = np.ceil(P[:, 1].max() / res) * res
    NX = int(round((x1 - x0) / res)) + 1
    NY = int(round((y1 - y0) / res)) + 1
    print('栅格: %d x %d（%.1f x %.1f m）origin=(%.2f, %.2f)' % (
        NX, NY, (NX - 1) * res, (NY - 1) * res, x0, y0))

    ix = np.clip(((P[:, 0] - x0) / res).round().astype(np.int32), 0, NX - 1)
    iy = np.clip(((P[:, 1] - y0) / res).round().astype(np.int32), 0, NY - 1)

    grid = np.full((NY, NX), 205, dtype=np.uint8)
    grid[iy, ix] = 0
    occ = int((grid == 0).sum())
    print('占据栅格: %d' % occ)

    # --- 4) 自由空间 BFS ---
    tid = ((pos_all[:, 0] - x0) / res).round().astype(np.int32)
    tiy = ((pos_all[:, 1] - y0) / res).round().astype(np.int32)
    ok = (tid >= 0) & (tid < NX) & (tiy >= 0) & (tiy < NY)
    seeds = sorted(set(zip(tiy[ok].tolist(), tid[ok].tolist())))
    print('轨迹种子: %d' % len(seeds))

    max_steps = int(args.free_r / res)
    visited = np.zeros((NY, NX), dtype=bool)
    q = deque()
    blocked = 0
    for j, i_ in seeds:
        if grid[j, i_] == 0:
            blocked += 1
            continue
        if not visited[j, i_]:
            visited[j, i_] = True
            q.append((j, i_, 0))
    print('种子被占据挡住: %d / %d   %s' % (
        blocked, len(seeds), '' if blocked == 0 else '<-- 不为 0，请加大 --near-r'))

    NBR = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
    while q:
        j, i_, d = q.popleft()
        grid[j, i_] = 254
        if d >= max_steps:
            continue
        for dj, di in NBR:
            nj, ni = j + dj, i_ + di
            if 0 <= nj < NY and 0 <= ni < NX and not visited[nj, ni] and grid[nj, ni] != 0:
                visited[nj, ni] = True
                q.append((nj, ni, d + 1))

    free = int((grid == 254).sum())
    unk = int((grid == 205).sum())
    print('自由: %d (%.1f%%)  未知: %d  占据: %d' % (
        free, 100.0 * free / grid.size, unk, occ))

    # --- 5) 写文件（PGM 行序：高 Y 在上）---
    with open(args.out + '.pgm', 'wb') as f:
        f.write(b'P5\n%d %d\n255\n' % (NX, NY))
        f.write(grid[::-1, :].astype(np.uint8).tobytes())

    name = args.out.replace('\\', '/').split('/')[-1]
    with open(args.out + '.yaml', 'w', encoding='utf-8') as f:
        f.write('image: %s.pgm\n' % name)
        f.write('mode: trinary\n')
        f.write('resolution: %.3f\n' % res)
        f.write('origin: [%.3f, %.3f, 0.0]\n' % (x0, y0))
        f.write('negate: 0\n')
        f.write('occupied_thresh: 0.65\n')
        f.write('free_thresh: 0.25\n')

    print('已写出: %s.pgm / %s.yaml' % (args.out, args.out))

    # --- ASCII 预览 ---
    print('\n预览（# 占据  . 自由  ? 未知），上 = +Y：')
    step = max(1, NX // 100)
    vstep = max(1, NY // 45)
    for j in range(NY - 1, -1, -vstep):
        row = ''.join('#' if grid[j, i_] == 0 else ('.' if grid[j, i_] == 254 else '?')
                      for i_ in range(0, NX, step))
        print('  ' + row)


if __name__ == '__main__':
    main()
