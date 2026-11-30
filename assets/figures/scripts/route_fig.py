# -*- coding: utf-8 -*-
"""生成技术路线图（透明背景，高分辨率 PNG）。"""
from PIL import Image, ImageDraw, ImageFont
import os

W, H = 3300, 1930
SS = 1  # 直接高分辨率绘制
MSYH = r"C:\Windows\Fonts\msyh.ttc"
MSYHB = r"C:\Windows\Fonts\msyhbd.ttc"

def F(sz, bold=False):
    return ImageFont.truetype(MSYHB if bold else MSYH, sz)

img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

INK = (17, 24, 39, 255)
GRAY = (107, 114, 128, 255)
LGRAY = (156, 163, 175, 255)

X0, X1 = 210, 3040
CW = X1 - X0

def tier_boxes(y, h, n, gap):
    w = (CW - gap * (n - 1)) / n
    out = []
    for i in range(n):
        out.append((X0 + i * (w + gap), y, w, h))
    return out

def draw_lines(cx, cy, lines, sizes, bold_flags, fill):
    """lines: 文本行；垂直居中绘制。"""
    heights = []
    for ln, sz in zip(lines, sizes):
        heights.append(sz * 1.45)
    total = sum(heights)
    y = cy - total / 2
    for ln, sz, bf, hh in zip(lines, sizes, bold_flags, heights):
        d.text((cx, y + hh / 2), ln, font=F(sz, bf), fill=fill, anchor="mm")
        y += hh

def box(x, y, w, h, color, title, details, badge=None, title_sz=34, det_sz=26):
    d.rounded_rectangle((x, y, x + w, y + h), radius=16, fill=(255, 255, 255, 255),
                        outline=color, width=4)
    lines = [title] + details
    sizes = [title_sz] + [det_sz] * len(details)
    bolds = [True] + [False] * len(details)
    draw_lines(x + w / 2, y + h / 2, lines, sizes, bolds, INK)
    if badge:
        bw, bh = 132, 40
        bx, by = x + w - bw - 14, y + 12
        d.rounded_rectangle((bx, by, bx + bw, by + bh), radius=10, fill=(220, 38, 38, 255))
        d.text((bx + bw / 2, by + bh / 2), badge, font=F(22, True), fill=(255, 255, 255, 255), anchor="mm")

def rot_text(text, color, size=32, bold=True):
    f = F(size, bold)
    tmp = Image.new("RGBA", (600, 90), (0, 0, 0, 0))
    dd = ImageDraw.Draw(tmp)
    dd.text((300, 45), text, font=f, fill=color, anchor="mm")
    bb = tmp.getbbox()
    tmp = tmp.crop(bb)
    return tmp.rotate(90, expand=True)

def tier_label(text, color, cy):
    im = rot_text(text, color)
    img.paste(im, (int(70 - im.width / 2), int(cy - im.height / 2)), im)

def varrow(x, y1, y2, color=GRAY, wdt=5, head=26):
    d.line((x, y1, x, y2 - head), fill=color, width=wdt)
    d.polygon([(x - head * 0.62, y2 - head), (x + head * 0.62, y2 - head), (x, y2)], fill=color)

# ---------- 标题 ----------
d.text((1650, 72), "博物馆智能导览机器人技术路线", font=F(56, True), fill=INK, anchor="mm")
d.text((1650, 140), "以标准化技能接口为界：机器人工程与智能体分离开发、联合验证",
       font=F(30), fill=GRAY, anchor="mm")

# ---------- 第一层 平台与感知 ----------
A_y, A_h = 230, 200
A = tier_boxes(A_y, A_h, 5, 34)
tier_label("平台与感知", LGRAY, A_y + A_h / 2)
A_items = [
    ("轮式人形平台", ["智枢 2 号", "30 自由度 / 双臂"], None),
    ("MID-360 激光雷达", ["三维点云", "离线建图输入"], None),
    ("深度相机", ["视觉感知", "人流与展品识别"], None),
    ("麦克风阵列 / 音箱", ["语音唤醒与拾音", "讲解播报"], None),
    ("Jetson Orin", ["边缘算力", "实时推理"], None),
]
for (x, y, w, h), (t, det, b) in zip(A, A_items):
    box(x, y, w, h, LGRAY, t, det, b, title_sz=32, det_sz=25)

# ---------- 第二层 机器人工程 ----------
B_y, B_h = 540, 280
B = tier_boxes(B_y, B_h, 5, 34)
tier_label("机器人工程", (37, 99, 235, 255), B_y + B_h / 2)
B_items = [
    ("建图与地图工程", ["GLIM 离线建图", "0.05 m 2D 栅格 → 地图包"], None),
    ("定位", ["AMCL + 里程计 / EKF", "map→odom→base_link"], None),
    ("导航与避障", ["Nav2 + TEB / RPP", "静态与动态障碍"], None),
    ("导览社会性导航", ["带领 / 驻点 / 避让", "三态切换与指标"], "创新点一"),
    ("技能接口", ["ROS 2 Action", "状态 / 原因码 / 取消"], "创新点二"),
]
for (x, y, w, h), (t, det, b) in zip(B, B_items):
    box(x, y, w, h, (37, 99, 235, 255), t, det, b, title_sz=32, det_sz=25)

# ---------- 第三层 智能体 ----------
C_y, C_h = 920, 250
C = tier_boxes(C_y, C_h, 4, 40)
tier_label("智能体", (124, 58, 237, 255), C_y + C_h / 2)
C_items = [
    ("意图理解", ["固定意图 + 闭集槽位", "展品名 / 动作指令"], None),
    ("任务决策", ["LLM 选技能 + 行为树执行", "断网退规则"], "创新点三"),
    ("讲解编排", ["导览脚本 / 内容库", "检索增强生成"], None),
    ("多模态交互", ["ASR / TTS", "视觉与语音触发"], None),
]
for (x, y, w, h), (t, det, b) in zip(C, C_items):
    box(x, y, w, h, (124, 58, 237, 255), t, det, b, title_sz=32, det_sz=25)

# ---------- 第四层 验证 ----------
D_y, D_h = 1270, 210
D = tier_boxes(D_y, D_h, 3, 60)
tier_label("验证与迭代", (5, 150, 105, 255), D_y + D_h / 2)
D_items = [
    ("仿真回归", ["Gazebo + HuNavSim 人群", "rosbag 回放 / 指标对比"], None),
    ("实机验收", ["到点 ≤10 cm、朝向 ≤5°", "急停与失败恢复"], None),
    ("场馆试点", ["真实博物馆观众场景", "连续运行与反馈"], None),
]
for (x, y, w, h), (t, det, b) in zip(D, D_items):
    box(x, y, w, h, (5, 150, 105, 255), t, det, b, title_sz=32, det_sz=25)

# ---------- 层间箭头 ----------
def gap_label(text, cy):
    d.text((1650, cy), text, font=F(27), fill=GRAY, anchor="mm")

varrow(760, A_y + A_h + 6, B_y - 6)
varrow(2500, A_y + A_h + 6, B_y - 6)
gap_label("传感器数据 / 平台指令", (A_y + A_h + B_y) / 2)
d.text((760, (A_y + A_h + B_y) / 2), "", font=F(20), fill=GRAY)

varrow(760, B_y + B_h + 6, C_y - 6)
varrow(2500, B_y + B_h + 6, C_y - 6)
gap_label("技能调用（Action）与状态、原因码回传", (B_y + B_h + C_y) / 2)

varrow(760, C_y + C_h + 6, D_y - 6)
varrow(2500, C_y + C_h + 6, D_y - 6)
gap_label("整机联调 · 指标验收", (C_y + C_h + D_y) / 2)

# ---------- 横切：端云分级 ----------
E_y, E_h = 1590, 190
bx0, by0, bx1, by1 = X0 - 20, E_y - 20, X1 + 20, E_y + E_h + 20
d.rounded_rectangle((bx0, by0, bx1, by1), radius=18, outline=(217, 119, 6, 255), width=4)
E = tier_boxes(E_y, E_h, 3, 60)
tier_label("端云分级", (217, 119, 6, 255), E_y + E_h / 2)
E_items = [
    ("本地实时（端侧）", ["运动控制 / 避障 / 急停", "唤醒词 · 固定意图"], None),
    ("云端增强（云侧）", ["展品问答 / 讲解生成", "任务规划 · 语音识别"], None),
    ("断网降级", ["预生成讲解 + 三条口令", "全链路离线可用"], None),
]
for (x, y, w, h), (t, det, b) in zip(E, E_items):
    box(x, y, w, h, (217, 119, 6, 255), t, det, b, title_sz=32, det_sz=25)
d.text((1650, E_y - 52), "横切约束：按延迟与网络状态分级，保证业务连续性",
       font=F(27), fill=(217, 119, 6, 255), anchor="mm")

# ---------- 反馈迭代 ----------
fx = 3120
d.line((fx, D_y + D_h / 2, fx, 640), fill=(220, 38, 38, 255), width=5)
d.line((X1 + 10, 640, fx, 640), fill=(220, 38, 38, 255), width=5)
d.polygon([(X1 + 10, 640 - 16), (X1 + 10, 640 + 16), (X1 + 40, 640)], fill=(220, 38, 38, 255))
d.line((d_ := 0) if False else (X1 + 20, D_y + D_h / 2, fx, D_y + D_h / 2), fill=(220, 38, 38, 255), width=5)
lab = rot_text("指标不达标 → 回归修复", (220, 38, 38, 255), size=26, bold=False)
img.paste(lab, (int(fx + 40), int(960)), lab)

# ---------- 底部原则 ----------
d.text((1650, 1855), "贯穿原则：接口契约化 · 决策可退化 · 验证可复现 · 端云可分级",
       font=F(30, True), fill=GRAY, anchor="mm")

out = r"E:\大创文件\申报材料\技术路线图.png"
os.makedirs(os.path.dirname(out), exist_ok=True)
img.save(out)
print("saved", out, img.size)
