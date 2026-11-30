# -*- coding: utf-8 -*-
"""项目研究进度安排表（按真实姓名与当前进展重排；按打印尺度设计，插入 A4 不失真）。"""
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
ACC = (37, 99, 235, 255)

TITLE = "项目研究进度安排（2026 年 11 月 — 2028 年 10 月）"
HEADERS = ["时间", "工作安排（按负责人）", "负责人", "阶段成果"]

ROWS = [
    ("2026年11月\n–2027年1月",
     ["王兴业：技能接口契约 v1、fake server、Orin 环境",
      "葛瀚文：GLIM 建图基线、地图包与 meta 规范",
      "许昌：RFID 选型采购与读卡测试",
      "许昌、黄凯乐：Gazebo 仿真与 nav2 最小跑通"],
     "王兴业\n许昌",
     "契约文档 v1；实验室地图包 v1；RFID 选型报告；仿真 nav2 跑通"),
    ("2027年2月\n–2027年4月",
     ["葛瀚文：场馆 GLIM 建图、0.05 m 栅格转换",
      "许昌、黄凯乐：仿真回归基线、nav2 参数整定",
      "王兴业：导航与停靠技能服务端实现"],
     "葛瀚文\n许昌",
     "场馆地图包 v1；仿真到点 ≤10 cm；两项技能可用"),
    ("2027年5月\n–2027年7月",
     ["葛瀚文：AMCL + EKF 定位链、TF 契约与标定",
      "许昌：RFID 与展品点位绑定、读卡联动",
      "黄凯乐：HuNavSim 人群场景与仿真评测集"],
     "葛瀚文",
     "定位误差报告；展品—点位映射表；人群仿真场景"),
    ("2027年8月\n–2027年10月",
     ["葛瀚文、许昌：实车跨点导航与到点精度",
      "王兴业：六类 Action 技能封装与失败原因码",
      "黄凯乐：导览脚本与状态机（智能体早期线）"],
     "葛瀚文\n王兴业",
     "实车 A→B 无遥控；技能接口 v2；导览脚本 v1"),
    ("2027年11月\n–2028年1月",
     ["王兴业：契约一致性测试、mock 与回归",
      "黄凯乐：固定意图 + 闭集槽位、内容库 10 件",
      "许昌：动态避障与安全策略"],
     "王兴业\n黄凯乐",
     "契约测试集；意图识别 v1；10 件展品内容"),
    ("2028年2月\n–2028年4月",
     ["黄凯乐：带领-驻点-避让三态社会性导航",
      "葛瀚文：三态切换判据调参与场地测试",
      "许昌：避障实测与急停验证"],
     "黄凯乐\n许昌",
     "三态策略与评价指标；对比实验数据"),
    ("2028年5月\n–2028年6月",
     ["王兴业、黄凯乐：LLM 选技能 + 行为树执行",
      "许昌：端云接口与断网降级",
      "葛瀚文：语音链路（ASR/TTS）联调"],
     "王兴业",
     "智能体 v1；三档降级可运行；语音闭环"),
    ("2028年7月\n–2028年8月",
     ["全体：整机联调、回归测试、场馆走场踩点"],
     "王兴业",
     "全链路回归通过；演示脚本与应急预案"),
    ("2028年9月\n–2028年10月",
     ["场馆实机试点与公开演示；论文、专利、软著",
      "结题报告与材料归档"],
     "王兴业",
     "演示录像与运行数据；结题报告；论文投稿"),
]

# ---- 版式（按 A4 插入宽度 ≈ 17 cm 设计，正文字高约 8.5 pt）----
W = 3000
PAD_X, PAD_Y = 24, 22
cols = [30, 460, 1900, 2300, 2970]
F_T, F_W, F_O, F_R = F(46), F(50), F(48), F(46)
LH = [int(46 * 1.5), int(50 * 1.48), int(48 * 1.5), int(46 * 1.48)]
fonts = [F_T, F_W, F_O, F_R]

tmp = Image.new("RGBA", (10, 10))
td = ImageDraw.Draw(tmp)

def wrap(text, font, maxw):
    out, cur = [], ""
    for ch in text:
        if td.textlength(cur + ch, font=font) <= maxw:
            cur += ch
        else:
            out.append(cur)
            cur = ch
    if cur:
        out.append(cur)
    return out or [""]


def wrap_items(text, font, maxw):
    """先按「；」整条打包，放不下才拆字，避免词被劈开。"""
    items = [s for s in text.split("；") if s]
    lines, cur = [], ""
    for it in items:
        cand = (cur + "；" if cur else "") + it
        if td.textlength(cand, font=font) <= maxw:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = it
    if cur:
        lines.append(cur)
    out = []
    for ln in lines:
        out += wrap(ln, font, maxw) if td.textlength(ln, font=font) > maxw else [ln]
    return out or [""]

rows_lines = []
row_h = []
for r in ROWS:
    c0 = []
    for ln in r[0].split("\n"):
        c0 += wrap(ln, F_T, cols[1] - cols[0] - 2 * PAD_X)
    c1 = []
    for ln in r[1]:
        c1 += wrap(ln, F_W, cols[2] - cols[1] - 2 * PAD_X)
    c2 = []
    for ln in r[2].split("\n"):
        c2 += wrap(ln, F_O, cols[3] - cols[2] - 2 * PAD_X)
    c3 = wrap_items(r[3], F_R, cols[4] - cols[3] - 2 * PAD_X)
    cells = [c0, c1, c2, c3]
    rows_lines.append(cells)
    row_h.append(max(len(c) * LH[i] for i, c in enumerate(cells)) + 2 * PAD_Y)

head_h = 96
title_h = 130
H = title_h + head_h + sum(row_h) + 100

img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

d.text((W / 2, 62), TITLE, font=F(58, True), fill=INK, anchor="mm")

top = title_h
d.rectangle((cols[0], top, cols[-1], top + head_h), fill=HEAD)
for i, htxt in enumerate(HEADERS):
    d.text(((cols[i] + cols[i + 1]) / 2, top + head_h / 2), htxt,
           font=F(50, True), fill=INK, anchor="mm")

y = top + head_h
for cells, hh in zip(rows_lines, row_h):
    d.rectangle((cols[0], y, cols[-1], y + hh), fill=WHITE)
    for i, lines in enumerate(cells):
        cx = (cols[i] + cols[i + 1]) / 2
        block = len(lines) * LH[i]
        ty = y + (hh - block) / 2 + LH[i] / 2
        for ln in lines:
            d.text((cx, ty), ln, font=fonts[i], fill=INK, anchor="mm")
            ty += LH[i]
    y += hh

table_top, table_bot = top, y
d.line((cols[0], table_top, cols[-1], table_top), fill=INK, width=5)
for x in cols:
    d.line((x, table_top, x, table_bot), fill=LINE, width=3)
d.line((cols[0], table_top + head_h, cols[-1], table_top + head_h), fill=INK, width=5)
yy = table_top + head_h
for hh in row_h:
    yy += hh
    d.line((cols[0], yy, cols[-1], yy), fill=LINE, width=3)
d.rectangle((cols[0], table_top, cols[-1], table_bot), outline=INK, width=5)

d.text((cols[0] + 4, table_bot + 52),
       "注：每季度末设集成日，验收不通过则回溯上一阶段；负责人列首名为该阶段第一责任人。",
       font=F(38), fill=GRAY, anchor="lm")

out = r"E:\大创文件\申报材料\项目进度安排表.png"
img.save(out)
print("saved", out, img.size)
