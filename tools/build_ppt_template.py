#!/usr/bin/env python3
"""Build a visual-rich, strictly academic 14-slide presentation using the Beihang template (大创答辩.pptx)."""

from __future__ import annotations

from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

# Harmonized Beihang Academic Palette
BH_BLUE = RGBColor(0x00, 0x52, 0x9B)
BH_DARK = RGBColor(0x16, 0x3A, 0x6B)
TEAL = RGBColor(0x13, 0x8D, 0x75)
AMBER = RGBColor(0xD3, 0x54, 0x00)
DARK_TEXT = RGBColor(0x22, 0x2A, 0x35)
MUTED_TEXT = RGBColor(0x55, 0x63, 0x73)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
CARD_BG = RGBColor(0xFF, 0xFF, 0xFF)
SOFT_BLUE = RGBColor(0xEE, 0xF5, 0xFC)
SOFT_TEAL = RGBColor(0xEA, 0xF8, 0xF5)
SOFT_AMBER = RGBColor(0xFE, 0xF3, 0xE7)
BORDER_GRAY = RGBColor(0xD5, 0xDF, 0xEB)
ROW_ALT = RGBColor(0xF6, 0xF9, 0xFC)

FONT_CN = "微软雅黑"
TEMPLATE_PPT = Path(r"c:\Users\Lenovo\Desktop\大创与报销\大创答辩.pptx")
ROOT = Path(r"D:\pathology-agent")
ASSETS = ROOT / "outputs" / "ppt_assets"
OUT_PPT = ROOT / "outputs" / "病理图像分析智能体_北航模板汇报.pptx"

SECTION_TABS = {
    0: ("问题描述", 1.24),
    1: ("方法过程", 4.21),
    2: ("结果展示", 7.22),
    3: ("讨论总结", 10.18),
}


def delete_slide(prs: Presentation, index: int) -> None:
    rId = prs.slides._sldIdLst[index].rId
    prs.part.drop_rel(rId)
    del prs.slides._sldIdLst[index]


def move_slide_to_end(prs: Presentation, index: int) -> None:
    sldIdLst = prs.slides._sldIdLst
    el = sldIdLst[index]
    sldIdLst.remove(el)
    sldIdLst.append(el)


def add_rect(slide, left, top, width, height, fill_color: RGBColor, line_color: RGBColor | None = None, rounded: bool = True):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    if rounded:
        shape.adjustments[0] = 0.03
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    if line_color is not None:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(1.0)
    else:
        shape.line.fill.background()
    return shape


def add_textbox(slide, left, top, width, height, text: str, font_size: int = 12, bold: bool = False, color: RGBColor = DARK_TEXT, align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = FONT_CN
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def add_bullets(slide, left, top, width, height, items: list[tuple[str, str]], font_size: int = 11.5, space_after: int = 6, accent: RGBColor = BH_BLUE):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, (prefix, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.18
        r0 = p.add_run()
        r0.text = "▪ "
        r0.font.name = FONT_CN
        r0.font.size = Pt(font_size)
        r0.font.bold = True
        r0.font.color.rgb = accent
        if prefix:
            r1 = p.add_run()
            r1.text = prefix
            r1.font.name = FONT_CN
            r1.font.size = Pt(font_size)
            r1.font.bold = True
            r1.font.color.rgb = DARK_TEXT
        r2 = p.add_run()
        r2.text = body
        r2.font.name = FONT_CN
        r2.font.size = Pt(font_size)
        r2.font.color.rgb = DARK_TEXT
    return tb


def add_picture_fit(slide, img_path: Path, left, top, max_w, max_h):
    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = min(max_w / iw, max_h / ih)
    w = iw * ratio
    h = ih * ratio
    x = left + (max_w - w) / 2.0
    y = top + (max_h - h) / 2.0
    return slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))


def add_styled_table(slide, left, top, width, height, headers: list[str], rows: list[list[str]], highlight_row: int | None = None, font_size: float = 10.5):
    table_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    tbl = table_shape.table
    for c_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = BH_BLUE
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER if c_idx > 0 else PP_ALIGN.LEFT
        run = p.add_run()
        run.text = h_text
        run.font.name = FONT_CN
        run.font.size = Pt(font_size)
        run.font.bold = True
        run.font.color.rgb = WHITE

    for r_idx, row_vals in enumerate(rows):
        is_hl = (highlight_row is not None and r_idx == highlight_row)
        bg = SOFT_AMBER if is_hl else (WHITE if r_idx % 2 == 0 else ROW_ALT)
        for c_idx, val in enumerate(row_vals):
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if c_idx > 0 else PP_ALIGN.LEFT
            run = p.add_run()
            run.text = val
            run.font.name = FONT_CN
            run.font.size = Pt(font_size)
            run.font.bold = is_hl or (c_idx == 0)
            run.font.color.rgb = AMBER if (is_hl and c_idx in (1, 2)) else DARK_TEXT
    return table_shape


def new_template_content_slide(prs: Presentation, section_idx: int, page_title: str, slide_num: int):
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    title_set = False
    for ph in slide.placeholders:
        if ph.placeholder_format.idx == 10 or (0.6 < ph.top.inches < 1.0):
            ph.width = Inches(12.0)
            ph.text_frame.clear()
            p = ph.text_frame.paragraphs[0]
            run = p.add_run()
            run.text = page_title
            run.font.name = FONT_CN
            run.font.size = Pt(20)
            run.font.bold = True
            run.font.color.rgb = BH_DARK
            title_set = True
            break
    if not title_set:
        add_textbox(slide, 0.81, 0.72, 12.0, 0.46, page_title, font_size=20, bold=True, color=BH_DARK)

    sec_name, tab_x = SECTION_TABS[section_idx]
    tab = add_rect(slide, tab_x, 0.00, 1.97, 0.58, WHITE, rounded=False)
    tab.text_frame.word_wrap = False
    tab.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tab.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = sec_name
    r.font.name = FONT_CN
    r.font.size = Pt(20)
    r.font.bold = True
    r.font.color.rgb = BH_BLUE

    add_textbox(slide, 11.95, 7.12, 1.0, 0.26, f"{slide_num} / 14", font_size=9.5, bold=True, color=MUTED_TEXT, align=PP_ALIGN.RIGHT)
    return slide


def build_from_template() -> None:
    prs = Presentation(str(TEMPLATE_PPT))

    # Rename Layout 1 top navigation bar tabs to match the 4 required sections
    tab_rename = {"研究背景": "问题描述", "项目介绍": "方法过程", "工作安排": "结果展示", "预期结果": "讨论总结", "预期成果": "讨论总结"}
    g13 = prs.slide_layouts[1].shapes[6]
    for el in g13._element.iter():
        if el.tag.endswith("}t") and el.text and el.text.strip() in tab_rename:
            el.text = tab_rename[el.text.strip()]

    # =========================================================================
    # SLIDE 1: Cover (Beihang native cover + Team & Advisor Info)
    # =========================================================================
    s_cover = prs.slides[0]
    tb5 = s_cover.shapes[4]
    tf5 = tb5.text_frame
    cover_lines = [
        ("病理图像分析智能体：", 40, True),
        ("基于 DeepSeek Harness 与 H&E 引导残差 SAM", 34, True),
        ("Pathology Image Analysis Agent: Nuclei Segmentation & Spatial Profiling", 18, False),
    ]
    for i, (txt, sz, is_bold) in enumerate(cover_lines):
        p = tf5.paragraphs[i] if i < len(tf5.paragraphs) else tf5.add_paragraph()
        p.clear()
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = txt
        r.font.name = FONT_CN
        r.font.size = Pt(sz)
        r.font.bold = is_bold
        r.font.color.rgb = BH_DARK if i < 2 else MUTED_TEXT

    # Add crisp Team & Advisor info bar right above the bottom Beihang college badge
    add_rect(s_cover, 2.35, 4.72, 8.63, 0.78, SOFT_BLUE, line_color=BH_BLUE)
    add_textbox(
        s_cover,
        2.45,
        4.78,
        8.43,
        0.66,
        "指导教师：刘超\n参与人员：李嘉澍  ·  李籽嘉  ·  孟泽锐",
        font_size=15,
        bold=True,
        color=BH_DARK,
        align=PP_ALIGN.CENTER,
    )

    # Delete original content slides (indices 1..13), keeping Cover (0) and Thanks (last)
    for idx in range(len(prs.slides) - 2, 0, -1):
        delete_slide(prs, idx)

    # =========================================================================
    # SLIDE 2 (问题描述): 图文并茂展示 MoNuSeg + PanNuke 真实切片与挑战
    # =========================================================================
    s2 = new_template_content_slide(prs, 0, "问题描述：H&E 病理细胞核分割挑战与双数据集基准", 2)

    # Left: Real 2x3 pathology dataset mosaic (MoNuSeg + 4 PanNuke organs)
    add_rect(s2, 0.38, 1.32, 7.65, 5.72, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s2, ASSETS / "dataset_showcase.png", 0.45, 1.38, 7.51, 5.60)

    # Right Top: Key Challenges (Concise Scientific Bullets)
    add_rect(s2, 8.20, 1.32, 4.75, 2.68, CARD_BG, line_color=BH_BLUE)
    add_rect(s2, 8.20, 1.32, 4.75, 0.38, BH_BLUE, rounded=False)
    add_textbox(s2, 8.35, 1.36, 4.45, 0.30, "核心科学问题与技术难点", font_size=13, bold=True, color=WHITE)
    add_bullets(
        s2,
        8.35,
        1.78,
        4.45,
        2.15,
        [
            ("染色与形态异质性：", "多中心/多器官 H&E 染色深浅差异显著，肿瘤核呈高密度粘连与不规则异型形态。"),
            ("评测与泛化需求：", "需兼顾像素级前景精度（Dice/IoU）与单核实例级完整性（AJI/PQ）。"),
            ("系统集成挑战：", "深度学习异构框架（TF/PyTorch）共存及端侧 4 GB 显存（RTX 2050）约束。"),
        ],
        font_size=11.2,
        space_after=7,
        accent=BH_BLUE,
    )

    # Right Bottom: Compact Dataset Specification Table
    add_styled_table(
        s2,
        8.20,
        4.16,
        4.75,
        2.88,
        headers=["维度", "MoNuSeg (主基准)", "PanNuke (进阶泛化)"],
        rows=[
            ["样本规模", "14 对 (1000×1000)", "40 对 (256×256)"],
            ["器官覆盖", "多器官 TCGA 切片", "8 大器官均衡采样"],
            ["标注类型", "二值前景掩膜", "1,636 实例 ID + 5 类核"],
            ["核心指标", "Dice / IoU / Prec / Rec", "Dice / IoU / AJI / PQ"],
        ],
        font_size=10.2,
    )

    # =========================================================================
    # SLIDE 3 (方法过程): DeepSeek Harness 框架原理与项目编排闭环
    # =========================================================================
    s3 = new_template_content_slide(prs, 1, "方法过程：DeepSeek Harness 框架原理与智能体编排机制", 3)

    # Left: Crisp DeepSeek Harness architecture diagram
    add_rect(s3, 0.38, 1.32, 8.15, 5.72, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s3, ASSETS / "dsh_framework_diagram.png", 0.45, 1.38, 8.01, 5.60)

    # Right Top: DeepSeek Harness Core Features
    add_rect(s3, 8.70, 1.32, 4.25, 2.75, CARD_BG, line_color=BH_BLUE)
    add_rect(s3, 8.70, 1.32, 4.25, 0.38, BH_BLUE, rounded=False)
    add_textbox(s3, 8.85, 1.36, 3.95, 0.30, "DeepSeek Harness 核心特性", font_size=13, bold=True, color=WHITE)
    add_bullets(
        s3,
        8.85,
        1.78,
        3.95,
        2.22,
        [
            ("插件式微内核：", "基于 Cordis 架构（MIT 开源），将文件、终端、权限与会话解耦为可组合插件。"),
            ("JSON-RPC 驱动：", "Python SDK 通过 stdio 驱动内置 dsh 运行时，实现大模型与本地环境的安全交互。"),
            ("轨迹持久化：", "sessions/ 完整留存工具调用与推理链路，支持断点续跑与科研审计。"),
        ],
        font_size=11.2,
        space_after=7,
        accent=BH_BLUE,
    )

    # Right Bottom: Project Orchestration Summary
    add_rect(s3, 8.70, 4.22, 4.25, 2.82, SOFT_TEAL, line_color=TEAL)
    add_textbox(s3, 8.85, 4.32, 3.95, 0.30, "本项目智能体编排范式", font_size=13, bold=True, color=TEAL)
    add_bullets(
        s3,
        8.85,
        4.68,
        3.95,
        2.30,
        [
            ("规范契约（AGENTS.md）：", "统一注册数据集、多环境解释器及工具 CLI 接口。"),
            ("多环境隔离调度：", "按任务自动路由至 .conda_stardist (TF) 或 .conda_sam (CUDA)。"),
            ("闭环误差归因：", "回读定量指标自动定位低召回瓶颈，生成结构化分析报告。"),
        ],
        font_size=11.2,
        space_after=7,
        accent=TEAL,
    )

    # =========================================================================
    # SLIDE 4 (方法过程): 项目四层系统架构全景图（最大化铺满，无空白）
    # =========================================================================
    s4 = new_template_content_slide(prs, 1, "方法过程：病理图像分析智能体四层系统架构全景", 4)

    add_rect(s4, 0.38, 1.30, 12.57, 4.92, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s4, ROOT / "outputs" / "sota_stardist" / "agent_architecture.jpg", 0.45, 1.34, 12.43, 4.84)

    # Compact 3-column bottom technical highlights
    bottom_cards = [
        ("驱动与控制层 (Python 3.14)", "4 个阶段驱动脚本通过 DeepSeekHarness SDK 下达声明式科研任务，支持会话恢复与日志审计。", BH_BLUE),
        ("模型执行层 (双 Conda 隔离)", "StarDist (TF 2.15) 与 SAM ViT-B (PyTorch CUDA 12.1) 独立运行，消除框架版本冲突。", TEAL),
        ("数据与产物闭环 (D 盘隔离)", "覆盖 MoNuSeg + PanNuke 双基准，自动产出掩膜、实例标签、误差图、Pathomics 与中文报告。", AMBER),
    ]
    for i, (t, d, col) in enumerate(bottom_cards):
        cx = 0.38 + i * 4.24
        add_rect(s4, cx, 6.30, 4.08, 0.76, CARD_BG, line_color=col)
        add_textbox(s4, cx + 0.12, 6.33, 3.84, 0.24, t, font_size=10.5, bold=True, color=col)
        add_textbox(s4, cx + 0.12, 6.57, 3.84, 0.46, d, font_size=9.5, color=DARK_TEXT)

    # =========================================================================
    # SLIDE 5 (方法过程): 论文原图介绍 StarDist 2D 与 SAM 原理
    # =========================================================================
    s5 = new_template_content_slide(prs, 1, "方法过程：核心分割模型原理 — StarDist 2D 与 SAM", 5)

    # Left: StarDist 2D Paper Figure + Concise Academic Summary
    add_rect(s5, 0.38, 1.32, 6.18, 5.72, CARD_BG, line_color=BH_BLUE)
    add_rect(s5, 0.38, 1.32, 6.18, 0.38, BH_BLUE, rounded=False)
    add_textbox(s5, 0.52, 1.36, 5.90, 0.30, "StarDist 2D（Schmidt et al., MICCAI 2018）— SOTA 基准模型", font_size=12.5, bold=True, color=WHITE)
    add_picture_fit(s5, ASSETS / "stardist_overview_2d.png", 0.48, 1.78, 5.98, 2.85)
    add_bullets(
        s5,
        0.52,
        4.72,
        5.90,
        2.25,
        [
            ("星形凸多边形表示：", "改进 U-Net 同时预测像素级目标中心概率与 32 方向径向距离，结合 NMS 实现密集粘连核实例分离。"),
            ("预训练权重：", "2D_versatile_he 专为 H&E 组织病理预训练，Precision 高（0.852）、推理快（0.72 s/张）。"),
            ("主要局限：", "固定概率阈值（0.692）与星形凸假设导致浅染核及不规则异形核召回率偏低。"),
        ],
        font_size=11.0,
        space_after=6,
        accent=BH_BLUE,
    )

    # Right: SAM Official Paper Figure + Concise Academic Summary
    add_rect(s5, 6.76, 1.32, 6.19, 5.72, CARD_BG, line_color=AMBER)
    add_rect(s5, 6.76, 1.32, 6.19, 0.38, AMBER, rounded=False)
    add_textbox(s5, 6.90, 1.36, 5.90, 0.30, "SAM（Kirillov et al., ICCV 2023）— 通用提示式视觉基础模型", font_size=12.5, bold=True, color=WHITE)
    add_picture_fit(s5, ASSETS / "sam_paper_arch.png", 6.86, 1.78, 5.99, 2.85)
    add_bullets(
        s5,
        6.90,
        4.72,
        5.90,
        2.25,
        [
            ("三模块解耦架构：", "ViT-B 图像编码器提取全局特征，提示编码器映射点/框提示，轻量解码器预测掩膜与 IoU 置信度。"),
            ("强边界泛化力：", "基于 SA-1B（10 亿掩膜）预训练，对任意形态目标具备优异零样本边缘刻画能力。"),
            ("领域适配关键：", "无提示 AMG 缺乏病理语义易误检基质，需结合病理物理先验构造精准 Prompt。"),
        ],
        font_size=11.0,
        space_after=6,
        accent=AMBER,
    )

    # =========================================================================
    # SLIDE 6 (方法过程): 实拍四步流程图 — H&E-Guided Residual SAM
    # =========================================================================
    s6 = new_template_content_slide(prs, 1, "方法过程：H&E 染色引导残差 SAM（Our 结果）四步实现流程", 6)

    # Top Large Real-Data 4-Step Pipeline Visual
    add_rect(s6, 0.38, 1.30, 12.57, 3.85, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s6, ASSETS / "method_pipeline_visual.png", 0.45, 1.35, 12.43, 3.75)

    # Bottom 4 Compact Technical Cards aligned directly under the 4 visual panels
    step_cards = [
        ("Step 1 染色光密度反卷积", "基于 Ruifrok-Johnston 矩阵分解 RGB 光密度，提取苏木精（Hematoxylin）通道以抑制伊红基质干扰。", BH_BLUE),
        ("Step 2 切片自适应阈值标定", "以当前切片 StarDist 已检出核的 H 光密度分布为基准动态标定阈值，适配跨中心染色差异。", TEAL),
        ("Step 3 残差候选 Prompt 生成", "在 StarDist 未覆盖区提取高 H 强度连通域，经面积/长宽比滤波后输出边界框 + 质心正点联合提示。", BH_DARK),
        ("Step 4 原生 FP16 SAM 融合", "1:1 原生分辨率单次编码（显存 < 1.9 GB），经 Predicted IoU ≥ 0.78 与 H 一致性双重校验后残差融合。", AMBER),
    ]
    for i, (st, sd, col) in enumerate(step_cards):
        cx = 0.38 + i * 3.18
        add_rect(s6, cx, 5.28, 3.03, 1.76, CARD_BG, line_color=col)
        add_rect(s6, cx, 5.28, 3.03, 0.34, col, rounded=False)
        add_textbox(s6, cx + 0.08, 5.31, 2.87, 0.28, st, font_size=10.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        add_textbox(s6, cx + 0.10, 5.68, 2.83, 1.28, sd, font_size=10.2, color=DARK_TEXT)

    # =========================================================================
    # SLIDE 7 (结果展示): SOTA 基准结果 (StarDist 柱状图 + 真实分割叠加图)
    # =========================================================================
    s7 = new_template_content_slide(prs, 2, "结果展示：MoNuSeg SOTA 基准 — StarDist 定量指标与分割效果", 7)

    # Left: Bar chart + compact KPI table
    add_rect(s7, 0.38, 1.32, 7.65, 4.25, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s7, ROOT / "outputs" / "sota_stardist" / "dice_iou_summary.png", 0.45, 1.38, 7.51, 4.12)

    add_styled_table(
        s7,
        0.38,
        5.68,
        7.65,
        1.36,
        headers=["指标 (14例均值±标准差)", "Dice", "IoU", "Precision", "Recall", "耗时/核数"],
        rows=[
            ["StarDist (2D_versatile_he)", "0.8051±0.038", "0.6755±0.052", "0.8518±0.037", "0.7680±0.069", "0.72s / 448核"],
        ],
        highlight_row=None,
        font_size=10.0,
    )

    # Right: Two real segmentation overlay images (Best vs Worst)
    add_rect(s7, 8.20, 1.32, 4.75, 2.80, CARD_BG, line_color=TEAL)
    add_textbox(s7, 8.32, 1.36, 4.50, 0.24, "最优样本 TCGA-ZF-A9R5 (Dice=0.855, Rec=0.887)", font_size=10, bold=True, color=TEAL)
    add_picture_fit(s7, ROOT / "outputs" / "sota_stardist" / "overlays" / "TCGA-ZF-A9R5-01A-01-TS1_overlay.png", 8.28, 1.62, 4.59, 2.44)

    add_rect(s7, 8.20, 4.24, 4.75, 2.80, CARD_BG, line_color=AMBER)
    add_textbox(s7, 8.32, 4.28, 4.50, 0.24, "最差样本 TCGA-AC-A2FO (Dice=0.714, Rec=0.598 漏检)", font_size=10, bold=True, color=AMBER)
    add_picture_fit(s7, ROOT / "outputs" / "sota_stardist" / "overlays" / "TCGA-AC-A2FO-01A-01-TS1_overlay.png", 8.28, 4.54, 4.59, 2.44)

    # =========================================================================
    # SLIDE 8 (结果展示): MoNuSeg 三方核心对比 (柱状图 + 指标表 + 真实分割叠加对比)
    # =========================================================================
    s8 = new_template_content_slide(prs, 2, "结果展示：MoNuSeg 三方对比 — SOTA vs SAM-AMG vs Our SAM-Hybrid", 8)

    # Left: Bar Chart
    add_rect(s8, 0.38, 1.32, 7.15, 5.72, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s8, ROOT / "outputs" / "comparison" / "model_comparison_bar.png", 0.45, 1.38, 7.01, 5.60)

    # Right Top: Summary Table
    add_styled_table(
        s8,
        7.72,
        1.32,
        5.23,
        2.15,
        headers=["方法 (MoNuSeg 14例)", "Dice", "IoU", "Prec", "Rec"],
        rows=[
            ["SOTA: StarDist", "0.8051", "0.6755", "0.8518", "0.7680"],
            ["SAM-AMG (零样本)", "0.3649", "0.2253", "0.4593", "0.3150"],
            ["Our SAM-Hybrid", "0.8159", "0.6901", "0.8073", "0.8276"],
            ["Our vs SOTA", "+1.08%", "+1.46%", "-4.45%", "+5.96%"],
        ],
        highlight_row=2,
        font_size=10.2,
    )

    # Right Middle: Real Overlay Comparison (SAM-AMG vs Our SAM-Hybrid on TCGA-HT-8564)
    add_rect(s8, 7.72, 3.60, 2.55, 2.30, CARD_BG, line_color=MUTED_TEXT)
    add_textbox(s8, 7.80, 3.64, 2.40, 0.22, "SAM-AMG 叠加 (Dice 0.365)", font_size=9.2, bold=True, color=MUTED_TEXT, align=PP_ALIGN.CENTER)
    add_picture_fit(s8, ROOT / "outputs" / "sam_amg" / "overlays" / "TCGA-HT-8564-01Z-00-DX1_overlay.png", 7.78, 3.88, 2.43, 1.96)

    add_rect(s8, 10.40, 3.60, 2.55, 2.30, CARD_BG, line_color=AMBER)
    add_textbox(s8, 10.48, 3.64, 2.40, 0.22, "Our SAM-Hybrid (Dice 0.801)", font_size=9.2, bold=True, color=AMBER, align=PP_ALIGN.CENTER)
    add_picture_fit(s8, ROOT / "outputs" / "sam_ours" / "overlays" / "TCGA-HT-8564-01Z-00-DX1_overlay.png", 10.46, 3.88, 2.43, 1.96)

    # Right Bottom: Concise Takeaway Strip
    add_rect(s8, 7.72, 6.02, 5.23, 1.02, SOFT_AMBER, line_color=AMBER)
    add_textbox(
        s8,
        7.85,
        6.08,
        4.98,
        0.90,
        "核心结论：Our SAM-Hybrid 在 14 例中实现 10 胜 4 负（胜率 71.4%），Recall 提升 +5.96%，Dice 达 0.8159（+1.08%），相对无提示 SAM-AMG 提升 +45.1%。",
        font_size=10.5,
        bold=True,
        color=BH_DARK,
    )

    # =========================================================================
    # SLIDE 9 (结果展示): 逐样本曲线与典型难例六联可视化（全画幅无空白）
    # =========================================================================
    s9 = new_template_content_slide(prs, 2, "结果展示：MoNuSeg 逐样本曲线与典型难例六联可视化对比", 9)

    add_rect(s9, 0.38, 1.30, 12.57, 2.54, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s9, ROOT / "outputs" / "comparison" / "per_sample_dice_comparison.png", 0.45, 1.34, 12.43, 2.46)

    add_rect(s9, 0.38, 3.92, 12.57, 1.52, CARD_BG, line_color=TEAL)
    add_textbox(s9, 0.52, 3.95, 12.3, 0.22, "最大增益样本 TCGA-HT-8564-01Z-00-DX1：StarDist 0.7494 → Our 0.8012（Dice +5.18%，IoU +6.91%，Recall +12.35%）", font_size=9.8, bold=True, color=TEAL)
    add_picture_fit(s9, ROOT / "outputs" / "comparison" / "visual_comparisons" / "TCGA-HT-8564-01Z-00-DX1_compare.png", 0.45, 4.18, 12.43, 1.22)

    add_rect(s9, 0.38, 5.52, 12.57, 1.52, CARD_BG, line_color=AMBER)
    add_textbox(s9, 0.52, 5.55, 12.3, 0.22, "原最低分样本提升 TCGA-AC-A2FO-01A-01-TS1：StarDist 0.7136 → Our 0.7524（Dice +3.88%，IoU +4.84%，Recall +9.77%）", font_size=9.8, bold=True, color=AMBER)
    add_picture_fit(s9, ROOT / "outputs" / "comparison" / "visual_comparisons" / "TCGA-AC-A2FO-01A-01-TS1_compare.png", 0.45, 5.78, 12.43, 1.22)

    # =========================================================================
    # SLIDE 10 (选做一): 四组组件消融（左柱状图 + 右真实四联误差图 + 精炼结论）
    # =========================================================================
    s10 = new_template_content_slide(prs, 2, "结果展示（选做一）：四组组件消融定量分析与误差可视化", 10)

    # Left: Bar Chart + Compact Conclusion Box
    add_rect(s10, 0.38, 1.32, 7.15, 4.35, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s10, ROOT / "outputs" / "advanced" / "ablation_comparison.png", 0.45, 1.38, 7.01, 4.23)

    add_rect(s10, 0.38, 5.78, 7.15, 1.26, SOFT_BLUE, line_color=BH_BLUE)
    add_bullets(
        s10,
        0.52,
        5.84,
        6.90,
        1.14,
        [
            ("单调递进验证：", "A0 (0.365) → A1 (0.758) → A2 (0.805) → A3 (0.816)，各模块均贡献显著正向增益。"),
            ("机理佐证：", "纯物理反卷积 A1 的 Recall (0.793) 高于 StarDist (0.768)，验证了 H 通道作为残差提示源的理论合理性。"),
        ],
        font_size=10.8,
        space_after=4,
        accent=BH_BLUE,
    )

    # Right: Real 2x2 Ablation Error Maps (A0 / A1 / A2 / A3)
    add_rect(s10, 7.72, 1.32, 5.23, 5.72, CARD_BG, line_color=TEAL)
    add_picture_fit(s10, ASSETS / "ablation_visual_4way.png", 7.80, 1.38, 5.07, 5.60)

    # =========================================================================
    # SLIDE 11 (选做二): 下游临床 Pathomics 形态学与空间微环境定量
    # =========================================================================
    s11 = new_template_content_slide(prs, 2, "结果展示（选做二）：下游 Pathomics 细胞核形态与空间微环境定量", 11)

    add_rect(s11, 0.38, 1.32, 6.20, 5.72, CARD_BG, line_color=BORDER_GRAY)
    add_textbox(s11, 0.52, 1.36, 5.95, 0.24, "14 例 TCGA 切片 8 维 Pathomics 特征 Z-Score 聚类热力图", font_size=10.5, bold=True, color=BH_DARK)
    add_picture_fit(s11, ROOT / "outputs" / "advanced" / "pathomics_heatmap.png", 0.44, 1.62, 6.08, 5.34)

    add_rect(s11, 6.74, 1.32, 6.21, 2.34, CARD_BG, line_color=TEAL)
    add_textbox(s11, 6.86, 1.36, 5.98, 0.22, "最高密度切片 TCGA-44-2665（803 核，NND=23.57 px，密度热力图 + Delaunay 图）", font_size=9.5, bold=True, color=TEAL)
    add_picture_fit(s11, ROOT / "outputs" / "advanced" / "spatial_microenvironment" / "TCGA-44-2665-01B-06-BS6_spatial.png", 6.80, 1.60, 6.09, 2.02)

    add_rect(s11, 6.74, 3.76, 6.21, 2.34, CARD_BG, line_color=AMBER)
    add_textbox(s11, 6.86, 3.80, 5.98, 0.22, "最大核面积切片 TCGA-AO-A0J2（平均核面积 587.64 px²，核形态与 H 光密度分布）", font_size=9.5, bold=True, color=AMBER)
    add_picture_fit(s11, ROOT / "outputs" / "advanced" / "spatial_microenvironment" / "TCGA-AO-A0J2-01A-01-BSA_spatial.png", 6.80, 4.04, 6.09, 2.02)

    add_rect(s11, 6.74, 6.20, 6.21, 0.84, SOFT_TEAL, line_color=TEAL)
    add_textbox(
        s11,
        6.86,
        6.26,
        5.98,
        0.72,
        "14 例 Pathomics 统计均值：核数 529.9/张 · 核面积 424.4 px² · 圆度 0.787 · 最近邻距离 NND 27.96 px · Clark-Evans R=1.26，实现像素分割向临床形态定量表征的延伸。",
        font_size=10.2,
        bold=True,
        color=BH_DARK,
    )

    # =========================================================================
    # SLIDE 12 (选做三): 更复杂数据集 PanNuke（双柱状图 + 指标表 + 真实器官五联对比图）
    # =========================================================================
    s12 = new_template_content_slide(prs, 2, "结果展示（选做三）：PanNuke 8 大器官 40 例跨数据集泛化与实例级验证", 12)

    # Top: Overall Pixel+Instance Chart & 8-Organ Breakdown Chart
    add_rect(s12, 0.38, 1.30, 5.95, 2.95, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s12, ROOT / "outputs" / "pannuke" / "comparison" / "pannuke_overall_comparison.png", 0.44, 1.34, 5.83, 2.87)

    add_rect(s12, 6.48, 1.30, 6.47, 2.95, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s12, ROOT / "outputs" / "pannuke" / "comparison" / "pannuke_by_organ.png", 6.54, 1.34, 6.35, 2.87)

    # Bottom Left: Compact PanNuke Metrics Table
    add_styled_table(
        s12,
        0.38,
        4.36,
        5.95,
        2.68,
        headers=["PanNuke (40例/8器官)", "Dice", "IoU", "Recall", "AJI", "PQ"],
        rows=[
            ["SOTA: StarDist", "0.7762", "0.6399", "0.6876", "0.6076", "0.6221"],
            ["SAM-AMG (零样本)", "0.6101", "—", "—", "0.3095", "0.3510"],
            ["Our SAM-Hybrid", "0.8207", "0.7000", "0.8085", "0.6348", "0.6169"],
            ["Our vs SOTA (38/40胜)", "+4.45%", "+6.01%", "+12.09%", "+2.71%", "-0.52%"],
        ],
        highlight_row=2,
        font_size=10.0,
    )

    # Bottom Right: Two Real Cross-Organ Visual Comparisons (Lung +6.55% & Breast +5.87%)
    add_rect(s12, 6.48, 4.36, 6.47, 1.30, CARD_BG, line_color=TEAL)
    add_textbox(s12, 6.58, 4.38, 6.28, 0.20, "肺组织 Lung（Dice +6.55%）：8/8 器官全胜，38/40 胜率（95%）", font_size=9.2, bold=True, color=TEAL)
    add_picture_fit(s12, ROOT / "outputs" / "pannuke" / "comparison" / "visual_comparisons" / "Lung_compare.png", 6.54, 4.59, 6.35, 1.04)

    add_rect(s12, 6.48, 5.74, 6.47, 1.30, CARD_BG, line_color=AMBER)
    add_textbox(s12, 6.58, 5.76, 6.28, 0.20, "乳腺组织 Breast（Dice +5.87%）：跨器官零微调显著提升 Recall 与 AJI", font_size=9.2, bold=True, color=AMBER)
    add_picture_fit(s12, ROOT / "outputs" / "pannuke" / "comparison" / "visual_comparisons" / "Breast_compare.png", 6.54, 5.97, 6.35, 1.04)

    # =========================================================================
    # SLIDE 13 (讨论总结): 双数据集汇总表 + 紧凑科研亮点与展望（无大面积空白）
    # =========================================================================
    s13 = new_template_content_slide(prs, 3, "讨论总结：双基准跨数据集汇总、局限性与未来方向", 13)

    # Top Full-Width Cross-Dataset Summary Table
    add_styled_table(
        s13,
        0.38,
        1.32,
        12.57,
        1.85,
        headers=["实验基准", "样本与任务复杂度", "StarDist SOTA", "SAM-AMG", "Our SAM-Hybrid", "相对 SOTA 净增益 / 胜率"],
        rows=[
            ["MoNuSeg (主基准)", "14 例 1000×1000 二值前景", "Dice 0.8051 / Rec 0.768", "Dice 0.3649", "Dice 0.8159 / Rec 0.828", "Dice +1.08% · IoU +1.46% · 10/14 胜"],
            ["PanNuke (跨器官)", "40 例 8 器官 1,636 真实实例", "Dice 0.7762 / AJI 0.608", "Dice 0.6101", "Dice 0.8207 / AJI 0.635", "Dice +4.45% · AJI +2.71% · 38/40 胜"],
        ],
        highlight_row=None,
        font_size=10.5,
    )

    # Bottom Left: Key Contributions
    add_rect(s13, 0.38, 3.34, 6.12, 3.70, CARD_BG, line_color=TEAL)
    add_rect(s13, 0.38, 3.34, 6.12, 0.40, TEAL, rounded=False)
    add_textbox(s13, 0.54, 3.39, 5.80, 0.30, "核心技术贡献", font_size=13.5, bold=True, color=WHITE)
    add_bullets(
        s13,
        0.54,
        3.86,
        5.80,
        3.10,
        [
            ("智能体自动化闭环：", "基于 DeepSeek Harness 实现异构环境调度、数据校验、定量评测、误差归因与报告生成全流程自动化。"),
            ("物理先验融合大模型：", "Ruifrok-Johnston 染色反卷积与自适应标定有效激活 SAM 零样本分割能力，跨器官泛化优势扩大 4 倍。"),
            ("完整实验与临床延伸：", "完成 4 组消融实验、实例级 AJI/PQ 评测及 Pathomics 空间微环境定量分析。"),
        ],
        font_size=11.8,
        space_after=10,
        accent=TEAL,
    )

    # Bottom Right: Limitations & Future Directions
    add_rect(s13, 6.83, 3.34, 6.12, 3.70, CARD_BG, line_color=AMBER)
    add_rect(s13, 6.83, 3.34, 6.12, 0.40, AMBER, rounded=False)
    add_textbox(s13, 6.99, 3.39, 5.80, 0.30, "局限性分析与后续研究方向", font_size=13.5, bold=True, color=WHITE)
    add_bullets(
        s13,
        6.99,
        3.86,
        5.80,
        3.10,
        [
            ("精确率与粘连核细化：", "引入背景负点提示（Negative Prompt）抑制深染基质误检，并结合距离变换分水岭拆分 SAM 补全粘连核以进一步提升 PQ。"),
            ("推理加速与轻量化：", "将 ViT-B 替换为 MobileSAM / SAM 2 Tiny，在保持高精度前提下实现 5–10× 推理提速。"),
            ("多类别细胞核诊断：", "利用 PanNuke 5 类细胞标签结合多模态视觉大模型，拓展至肿瘤/免疫/基质核分类与临床辅助诊断。"),
        ],
        font_size=11.8,
        space_after=10,
        accent=AMBER,
    )

    # Move Thanks slide (currently at index 1) to end (Slide 14)
    move_slide_to_end(prs, 1)

    OUT_PPT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPT))
    print(f"Successfully generated {len(prs.slides)}-slide visual-rich academic PPTX: {OUT_PPT}")


if __name__ == "__main__":
    build_from_template()
