# -*- coding: utf-8 -*-
"""生成项目研究进度安排表（高分辨率 PNG，透明画布、白底表格）。"""
from PIL import Image, ImageDraw, ImageFont

MSYH = r"C:\Windows\Fonts\msyh.ttc"
MSYHB = r"C:\Windows\Fonts\msyhbd.ttc"

def F(sz, bold=False):
    return ImageFont.truetype(MSYHB if bold else MSYH, sz)

INK = (17, 24, 39, 255)
GRAY = (75, 85, 99, 255)
LINE = (156, 163, 175, 255)
HEAD = (243, 244, 246, 255)
WHITE = (255, 255, 255, 255)

TITLE = "项目研究进度安排（2026 年 11 月 — 2028 年 10 月）"
HEADERS = ["时间", "工作安排", "负责人", "阶段成果"]
ROWS = [
    ("2026年11月–2027年1月", "方案与接口契约 v1：定义技能 .action/.msg/.srv，搭建 fake skill server，对齐 Orin 与 ROS 2 环境", "负责人、成员A", "接口契约文档 v1；假服务端到端链路跑通"),
    ("2027年2月–2027年4月", "平台适配：底盘驱动接入与运动标定，里程计精度测试，MID-360 驱动上线", "成员A、成员B", "底盘可指令运动；里程计标定报告"),
    ("2027年2月–2027年7月", "【并行】智能体早期线：导览脚本与状态机、3–5 件展品讲解内容、语音链路选型", "成员C", "导览脚本可运行；内容样例 3 件"),
    ("2027年5月–2027年7月", "地图工程：实验室与场馆 GLIM 建图，0.05 m 栅格转换，地图包与 meta 规范", "成员B、负责人", "首版场馆地图包；建图流程文档"),
    ("2027年8月–2027年10月", "定位与导航：AMCL + EKF 定位链，Nav2 跨点导航，仿真回归基线", "成员B、成员C", "仿真到点 ≤10 cm、朝向 ≤5°"),
    ("2027年11月–2028年1月", "技能接口全量实现：六类 Action、失败原因码与恢复原语、契约一致性测试", "负责人、成员A", "六类技能上线；契约测试集"),
    ("2028年2月–2028年4月", "避障与社会性导航：动态障碍处理，带领-驻点-避让三态切换，HuNavSim 人群仿真", "成员C、成员B", "三态策略与指标；仿真对比数据"),
    ("2028年5月–2028年6月", "智能体 v1 集成：固定意图 + 闭集槽位，LLM 选技能与行为树执行，内容库扩充至 10 件", "成员C、负责人", "智能体 v1；10 件展品讲解稿"),
    ("2028年7月–2028年8月", "端云分级与断网降级，语音链路联调，整机联调与回归测试", "成员A、成员C", "三档降级可运行；语音闭环"),
    ("2028年9月", "场馆实机试点：真实观众导览，公开演示，运行数据采集", "全体成员", "演示录像；运行数据集"),
    ("2028年10月", "成果整理：论文、专利、软著，结题报告与材料归档", "负责人、全体", "结题报告；论文投稿；软著申请"),
]

PAD_X, PAD_Y = 22, 20
S_T, S_H, S_B = 30, 32, 28          # 时间列、表头、正文
LHT = int(S_B * 1.55)

W = 3600
cols = [70, 570, 2390, 2810, 3530]   # 5 条竖线 -> 4 列
col_fonts = [F(S_T), F(S_B), F(S_T), F(S_B)]

# —— 先量出每行高度 ——
tmp = Image.new("RGBA", (10, 10))
td = ImageDraw.Draw(tmp)

def wrap(text, font, maxw):
    lines, cur = [], ""
    for ch in text:
        if td.textlength(cur + ch, font=font) <= maxw:
            cur += ch
        else:
            lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines

row_cells = []
for r in ROWS:
    cells = []
    for i, txt in enumerate(r):
        cells.append(wrap(txt, col_fonts[i], cols[i + 1] - cols[i] - 2 * PAD_X))
    row_cells.append(cells)

heights = [max(len(c) for c in cells) * LHT + 2 * PAD_Y for cells in row_cells]
head_h = S_H * 2 + 2 * PAD_Y
title_h = 110
H = title_h + head_h + sum(heights) + 90

img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

# 标题
d.text((W / 2, 52), TITLE, font=F(40, True), fill=INK, anchor="mm")

top = title_h
table_top = top
table_bot = top + head_h + sum(heights)

# 表头
d.rectangle((cols[0], top, cols[-1], top + head_h), fill=HEAD)
for i, htxt in enumerate(HEADERS):
    d.text(((cols[i] + cols[i + 1]) / 2, top + head_h / 2), htxt,
           font=F(S_H, True), fill=INK, anchor="mm")

# 数据行
y = top + head_h
for cells, hh in zip(row_cells, heights):
    d.rectangle((cols[0], y, cols[-1], y + hh), fill=WHITE)
    for i, lines in enumerate(cells):
        cx = (cols[i] + cols[i + 1]) / 2
        ty = y + hh / 2 - (len(lines) * LHT) / 2 + LHT / 2
        for ln in lines:
            d.text((cx, ty), ln, font=col_fonts[i], fill=INK, anchor="mm")
            ty += LHT
    y += hh

# 网格
d.line((cols[0], table_top, cols[-1], table_top), fill=INK, width=5)
for x in cols:
    d.line((x, table_top, x, table_bot), fill=LINE, width=3)
d.line((cols[0], table_top + head_h, cols[-1], table_top + head_h), fill=INK, width=5)
yy = table_top + head_h
for hh in heights:
    yy += hh
    d.line((cols[0], yy, cols[-1], yy), fill=LINE, width=3)
d.rectangle((cols[0], table_top, cols[-1], table_bot), outline=INK, width=5)

# 脚注
d.text((cols[0] + 6, table_bot + 46), "注：负责人为角色代号，提交前可替换为真实姓名；标【并行】的行为与主线并行的早期工作线；每阶段末设集成日，验收不通过则回溯上一阶段。",
       font=F(26), fill=GRAY, anchor="lm")

out = r"E:\大创文件\申报材料\项目进度安排表.png"
img.save(out)
print("saved", out, img.size)
