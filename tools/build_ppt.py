#!/usr/bin/env python3
"""Generate a clean 16:9 academic presentation (.pptx) for the Pathology Image Analysis Agent course project."""

from __future__ import annotations

from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

# Theme Palette (Academic Navy + Teal + Warm Amber)
NAVY = RGBColor(0x1B, 0x36, 0x5D)
DEEP_NAVY = RGBColor(0x10, 0x24, 0x42)
BLUE = RGBColor(0x2E, 0x86, 0xAB)
TEAL = RGBColor(0x16, 0xA0, 0x85)
AMBER = RGBColor(0xE6, 0x7E, 0x22)
RED = RGBColor(0xC0, 0x39, 0x2B)
DARK_TEXT = RGBColor(0x22, 0x2A, 0x35)
MUTED_TEXT = RGBColor(0x5C, 0x6B, 0x7A)
LIGHT_BG = RGBColor(0xF5, 0xF7, 0xFA)
CARD_BG = RGBColor(0xFF, 0xFF, 0xFF)
BORDER_GRAY = RGBColor(0xDC, 0xE3, 0xEB)
SOFT_BLUE = RGBColor(0xEB, 0xF4, 0xFA)
SOFT_TEAL = RGBColor(0xE8, 0xF8, 0xF5)
SOFT_AMBER = RGBColor(0xFD, 0xF2, 0xE9)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

FONT_CN = "Microsoft YaHei"
ROOT = Path(r"D:\pathology-agent")
OUT_PPT = ROOT / "outputs" / "病理图像分析智能体_大作业汇报.pptx"


def set_slide_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(slide, left, top, width, height, fill_color: RGBColor, line_color: RGBColor | None = None, rounded: bool = True):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    if rounded:
        shape.adjustments[0] = 0.04
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    if line_color is not None:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(1.0)
    else:
        shape.line.fill.background()
    return shape


def add_textbox(
    slide,
    left,
    top,
    width,
    height,
    text: str,
    font_size: int = 14,
    bold: bool = False,
    color: RGBColor = DARK_TEXT,
    align=PP_ALIGN.LEFT,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = FONT_CN
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def add_bullets(
    slide,
    left,
    top,
    width,
    height,
    items: list[tuple[str, str]],
    font_size: int = 13,
    space_after: int = 8,
    accent: RGBColor = NAVY,
):
    """Add formatted bullet points where each item is (bold_prefix, rest_text)."""
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)
    for idx, (prefix, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.22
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
    """Insert image centered within (left, top, max_w, max_h) preserving exact aspect ratio."""
    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = min(max_w / iw, max_h / ih)
    w = iw * ratio
    h = ih * ratio
    x = left + (max_w - w) / 2.0
    y = top + (max_h - h) / 2.0
    return slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))


def add_header(slide, section_tag: str, title: str, slide_num: int, total_slides: int = 13) -> None:
    """Standard clean slide header and footer."""
    set_slide_bg(slide, LIGHT_BG)
    # Top accent bar
    add_rect(slide, 0, 0, 13.333, 0.08, NAVY, rounded=False)
    # Section pill
    pill = add_rect(slide, 0.55, 0.25, 2.25, 0.34, SOFT_BLUE, line_color=BLUE, rounded=True)
    pill.adjustments[0] = 0.5
    add_textbox(slide, 0.55, 0.26, 2.25, 0.32, section_tag, font_size=11, bold=True, color=BLUE, align=PP_ALIGN.CENTER)
    # Slide Title
    add_textbox(slide, 2.95, 0.20, 9.8, 0.48, title, font_size=22, bold=True, color=NAVY)
    # Divider line
    add_rect(slide, 0.55, 0.72, 12.23, 0.02, BORDER_GRAY, rounded=False)
    # Footer
    add_textbox(
        slide,
        0.55,
        7.12,
        9.5,
        0.28,
        "《病理图像分析智能体》项目汇报  |  DeepSeek Harness × MoNuSeg × StarDist & SAM",
        font_size=9.5,
        color=MUTED_TEXT,
    )
    add_textbox(
        slide,
        11.5,
        7.12,
        1.28,
        0.28,
        f"{slide_num} / {total_slides}",
        font_size=9.5,
        bold=True,
        color=MUTED_TEXT,
        align=PP_ALIGN.RIGHT,
    )


def add_kpi_card(slide, left, top, width, height, label: str, value: str, sub: str, accent: RGBColor):
    add_rect(slide, left, top, width, height, CARD_BG, line_color=BORDER_GRAY, rounded=True)
    add_rect(slide, left, top, 0.08, height, accent, rounded=False)
    add_textbox(slide, left + 0.18, top + 0.10, width - 0.26, 0.28, label, font_size=11, bold=True, color=MUTED_TEXT)
    add_textbox(slide, left + 0.18, top + 0.38, width - 0.26, 0.45, value, font_size=24, bold=True, color=accent)
    add_textbox(slide, left + 0.18, top + 0.85, width - 0.26, 0.28, sub, font_size=10, color=MUTED_TEXT)


def add_styled_table(slide, left, top, width, height, headers: list[str], rows: list[list[str]], highlight_row: int | None = None):
    n_rows = len(rows) + 1
    n_cols = len(headers)
    table_shape = slide.shapes.add_table(n_rows, n_cols, Inches(left), Inches(top), Inches(width), Inches(height))
    tbl = table_shape.table

    for c_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER if c_idx > 0 else PP_ALIGN.LEFT
        run = p.add_run()
        run.text = h_text
        run.font.name = FONT_CN
        run.font.size = Pt(11.5)
        run.font.bold = True
        run.font.color.rgb = WHITE

    for r_idx, row_vals in enumerate(rows):
        is_hl = (highlight_row is not None and r_idx == highlight_row)
        bg = SOFT_AMBER if is_hl else (WHITE if r_idx % 2 == 0 else LIGHT_BG)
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
            run.font.size = Pt(11)
            run.font.bold = is_hl or (c_idx == 0)
            run.font.color.rgb = AMBER if (is_hl and c_idx in (1, 2)) else DARK_TEXT
    return table_shape


def build_presentation() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: Cover
    # =========================================================================
    s1 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s1, DEEP_NAVY)
    # Decorative left vertical stripe & subtle corner blocks
    add_rect(s1, 0, 0, 0.25, 7.5, TEAL, rounded=False)
    add_rect(s1, 0.25, 0, 0.08, 7.5, AMBER, rounded=False)

    add_textbox(s1, 0.9, 1.05, 11.5, 0.45, "课程大作业项目结题汇报  |  PATHOLOGY IMAGE ANALYSIS AGENT", font_size=13, bold=True, color=RGBColor(0x7F, 0xDB, 0xDA))
    add_textbox(s1, 0.9, 1.65, 11.5, 0.95, "病理图像分析智能体", font_size=44, bold=True, color=WHITE)
    add_textbox(
        s1,
        0.9,
        2.70,
        11.2,
        0.85,
        "基于 DeepSeek Harness 框架与 H&E 引导残差 SAM 的\nMoNuSeg 细胞核分割及空间微环境定量分析",
        font_size=20,
        color=RGBColor(0xD6, 0xE4, 0xF0),
    )

    # 3 Highlight Metric Badges on Cover
    cover_badges = [
        ("MoNuSeg 超越 SOTA", "0.8159 Dice", "+1.08% Dice / +5.96% Recall (10胜4负)", TEAL),
        ("PanNuke 8大器官泛化", "0.8207 Dice", "+4.45% Dice / +2.71% AJI (38胜2负, 8/8器官)", AMBER),
        ("全流程智能体闭环", "100% 自主", "DeepSeek Harness 编排分割→对比→消融→Pathomics", BLUE),
    ]
    for i, (lbl, val, desc, col) in enumerate(cover_badges):
        bx = 0.9 + i * 3.92
        add_rect(s1, bx, 4.15, 3.65, 1.55, RGBColor(0x18, 0x33, 0x58), line_color=col, rounded=True)
        add_textbox(s1, bx + 0.22, 4.30, 3.2, 0.30, lbl, font_size=11.5, bold=True, color=RGBColor(0xA9, 0xC6, 0xE2))
        add_textbox(s1, bx + 0.22, 4.63, 3.2, 0.50, val, font_size=28, bold=True, color=col)
        add_textbox(s1, bx + 0.22, 5.20, 3.2, 0.38, desc, font_size=10.5, color=RGBColor(0xD0, 0xDF, 0xEE))

    add_textbox(s1, 0.9, 6.35, 11.5, 0.45, "汇报小组：___________      指导教师：___________      日期：2026年12月", font_size=13, color=RGBColor(0x9A, 0xB4, 0xCE))

    # =========================================================================
    # SLIDE 2: Agenda (4 Required Parts)
    # =========================================================================
    s2 = prs.slides.add_slide(blank_layout)
    add_header(s2, "汇报目录", "报告结构与核心内容概览", 2)

    agenda_items = [
        ("01", "问题描述", "病理细胞核分割的临床价值与技术挑战、MoNuSeg 数据集特征与评测边界、端侧硬件约束。", BLUE),
        ("02", "方法过程", "DeepSeek Harness 四层智能体架构与双环境解耦设计、StarDist SOTA 基线与 Our H&E-Guided Residual SAM 创新方案。", NAVY),
        ("03", "结果展示", "SOTA 基准结果、三方定量与可视化对比（超越 SOTA）、选做四组消融实验及下游临床 Pathomics 空间微环境分析。", TEAL),
        ("04", "讨论总结", "智能体科研闭环价值、误差权衡与局限性剖析、面向跨器官大规模病理分析的未来演进方向。", AMBER),
    ]
    for i, (num, title, desc, col) in enumerate(agenda_items):
        row = i // 2
        c = i % 2
        cx = 0.75 + c * 6.05
        cy = 1.25 + row * 2.75
        add_rect(s2, cx, cy, 5.75, 2.35, CARD_BG, line_color=BORDER_GRAY, rounded=True)
        add_rect(s2, cx, cy, 5.75, 0.10, col, rounded=False)
        badge = add_rect(s2, cx + 0.28, cy + 0.35, 0.78, 0.78, col, rounded=True)
        badge.adjustments[0] = 0.2
        add_textbox(s2, cx + 0.28, cy + 0.48, 0.78, 0.52, num, font_size=22, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        add_textbox(s2, cx + 1.25, cy + 0.42, 4.2, 0.45, f"（{i + 1}）{title}", font_size=20, bold=True, color=NAVY)
        add_textbox(s2, cx + 0.28, cy + 1.30, 5.2, 0.85, desc, font_size=13, color=DARK_TEXT)

    # =========================================================================
    # SLIDE 3: Part 1 - Problem Description
    # =========================================================================
    s3 = prs.slides.add_slide(blank_layout)
    add_header(s3, "（1）问题描述", "病理细胞核分割任务背景、数据集与工程挑战", 3)

    # Left Card: Clinical & Task Background
    add_rect(s3, 0.55, 0.95, 6.0, 5.95, CARD_BG, line_color=BORDER_GRAY)
    add_textbox(s3, 0.80, 1.12, 5.5, 0.4, "临床背景与核心痛点", font_size=17, bold=True, color=NAVY)
    add_bullets(
        s3,
        0.80,
        1.62,
        5.5,
        4.9,
        [
            ("临床意义：", "H&E 病理切片中的细胞核形态（大小、圆度、深染程度）与空间排布是肿瘤分级、增殖活性评估的关键依据。"),
            ("视觉难点：", "多器官染色深浅差异显著；肿瘤区细胞核高度密集粘连；浅染核与异形核边界模糊，传统方法易漏检或粘连。"),
            ("工程痛点：", "传统深度学习脚本流程割裂、跨框架依赖冲突（TensorFlow vs PyTorch），缺乏自主数据校验与误差归因能力。"),
            ("题目目标：", "基于 DeepSeek Harness 搭建病理图像分析智能体，在 MoNuSeg 上先产出 StarDist SOTA 基准，再构建 SAM 改进方案（Our结果）对比超越，并拓展更复杂的下游病理分析。"),
        ],
        font_size=13.5,
        space_after=14,
        accent=BLUE,
    )

    # Right Top Card: MoNuSeg Dataset
    add_rect(s3, 6.80, 0.95, 5.98, 3.15, CARD_BG, line_color=BORDER_GRAY)
    add_textbox(s3, 7.05, 1.12, 5.5, 0.4, "MoNuSeg 实验数据包概况", font_size=17, bold=True, color=TEAL)
    add_bullets(
        s3,
        7.05,
        1.60,
        5.5,
        2.35,
        [
            ("样本规模：", "14 对 TCGA 多器官 H&E 病理测试图像与标准标注（共 28 个 PNG），全部为 1000×1000 分辨率。"),
            ("配对与校验：", "严格按 XY配对清单.csv 主干名配对，智能体自动验证全部 14 对 SHA-256 哈希与通道模式（RGB / L）。"),
            ("评测边界：", "标准掩膜 Y 为合并后的二值前景掩膜 {0, 255}，因此统一采用像素级 Dice、IoU、Precision、Recall、Accuracy 评测。"),
        ],
        font_size=12.5,
        space_after=10,
        accent=TEAL,
    )

    # Right Bottom Card: Local Hardware & Resource Constraints
    add_rect(s3, 6.80, 4.30, 5.98, 2.60, SOFT_BLUE, line_color=BLUE)
    add_textbox(s3, 7.05, 4.45, 5.5, 0.38, "本地算力与环境约束（端侧可复现）", font_size=16, bold=True, color=NAVY)
    add_bullets(
        s3,
        7.05,
        4.90,
        5.5,
        1.85,
        [
            ("GPU 算力：", "NVIDIA GeForce RTX 2050（4 GB 显存），需采用原生 1000×1000 单次编码 + FP16 混合精度防止显存溢出。"),
            ("存储与环境：", "C 盘仅剩 ~2 GB，全部项目代码、双 Conda 环境、模型权重与缓存严格隔离至 D 盘。"),
        ],
        font_size=12.5,
        space_after=10,
        accent=NAVY,
    )

    # =========================================================================
    # SLIDE 4: Part 2 - Agent Architecture (with Generated Diagram!)
    # =========================================================================
    s4 = prs.slides.add_slide(blank_layout)
    add_header(s4, "（2）方法过程", "基于 DeepSeek Harness 的四层病理分析智能体架构", 4)

    arch_img = ROOT / "outputs" / "sota_stardist" / "agent_architecture.jpg"
    add_rect(s4, 0.55, 0.90, 12.23, 4.95, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s4, arch_img, 0.65, 0.96, 12.03, 4.83)

    # 3 Bottom Callout Cards
    highlights = [
        ("双环境完全解耦", "Python 3.14 跑 DeepSeek Harness 大脑；TensorFlow 2.15 与 PyTorch CUDA 12.1 各自独立 Conda 环境，零冲突。", NAVY),
        ("SOP 驱动工具编排", "通过 AGENTS.md 声明工具契约，智能体通过 JSON-RPC 自主调度推理、评测、对比与消融脚本。", TEAL),
        ("闭环诊断与自进化", "智能体回读指标表，自动定位 StarDist 漏检瓶颈，驱动下一步 SAM 方案设计并生成结构化中文报告。", AMBER),
    ]
    for i, (t, d, col) in enumerate(highlights):
        cx = 0.55 + i * 4.14
        add_rect(s4, cx, 5.98, 3.95, 1.02, CARD_BG, line_color=col)
        add_textbox(s4, cx + 0.15, 6.04, 3.65, 0.28, t, font_size=12, bold=True, color=col)
        add_textbox(s4, cx + 0.15, 6.32, 3.65, 0.62, d, font_size=10.5, color=DARK_TEXT)

    # =========================================================================
    # SLIDE 5: Part 2 - Algorithm Design (StarDist SOTA -> Our SAM-Hybrid)
    # =========================================================================
    s5 = prs.slides.add_slide(blank_layout)
    add_header(s5, "（2）方法过程", "算法演进：从 StarDist SOTA 诊断到 H&E-Guided Residual SAM", 5)

    # Left: StarDist SOTA
    add_rect(s5, 0.55, 0.95, 5.85, 5.95, CARD_BG, line_color=BLUE)
    add_rect(s5, 0.55, 0.95, 5.85, 0.48, BLUE, rounded=False)
    add_textbox(s5, 0.75, 1.02, 5.4, 0.35, "阶段一：SOTA 基准 — StarDist 2D (2D_versatile_he)", font_size=15, bold=True, color=WHITE)
    add_bullets(
        s5,
        0.75,
        1.60,
        5.45,
        3.45,
        [
            ("核心机制：", "改进 U-Net 同时预测像素级目标概率与 32 方向径向距离，用星形凸多边形 + NMS 精确分离粘连细胞核。"),
            ("预处理规范：", "采用官方分位数归一化 normalize(img, 1, 99.8) 与 (2,2,1) 分块推理，CPU 单张仅耗时 0.72 秒。"),
            ("智能体诊断出的短板：", "虽然整体 Dice 达 0.8051、Precision 高达 0.8518，但 Recall 仅 0.7680（FN 约为 FP 的 1.75 倍）。"),
            ("根因分析：", "固定概率阈值（0.692）与星形凸假设导致浅染核、细长异形核出现明显漏检（如 TCGA-AC-A2FO 召回率仅 59.8%）。"),
        ],
        font_size=13,
        space_after=12,
        accent=BLUE,
    )
    add_rect(s5, 0.75, 5.65, 5.45, 1.02, SOFT_BLUE, line_color=BLUE)
    add_textbox(s5, 0.90, 5.75, 5.15, 0.82, "痛点转化问题：\n如何保留 StarDist 的高精确率优势，同时利用 SAM 强大的零样本边界刻画能力，专门补全漏检细胞核？", font_size=12, bold=True, color=NAVY)

    # Right: Our SAM-Hybrid
    add_rect(s5, 6.90, 0.95, 5.88, 5.95, CARD_BG, line_color=AMBER)
    add_rect(s5, 6.90, 0.95, 5.88, 0.48, AMBER, rounded=False)
    add_textbox(s5, 7.10, 1.02, 5.5, 0.35, "阶段二：Our 方案 — H&E-Guided Residual SAM (ViT-B)", font_size=15, bold=True, color=WHITE)
    add_bullets(
        s5,
        7.10,
        1.60,
        5.50,
        3.75,
        [
            ("Step 1 物理染色反卷积：", "采用 Ruifrok-Johnston 染色矩阵提取苏木精（Hematoxylin）光密度通道，剥离伊红背景，凸显细胞核染色质。"),
            ("Step 2 切片级自适应校准：", "以当前切片 StarDist 已检出核的 H 光密度分布为基准动态标定阈值，自适应不同医院/器官染色深浅。"),
            ("Step 3 残差候选 Prompt：", "仅在 StarDist 未覆盖区域提取高置信漏检核连通域，生成紧凑边界框 + 质心正点联合 Prompt。"),
            ("Step 4 原生 1:1 SAM 精修：", "利用 SAM 原生 1024×1024 编码器对 1000×1000 病理图单次 FP16 编码（显存 < 1.9 GB），结合预测 IoU 与染色一致性过滤后残差融合。"),
        ],
        font_size=12.8,
        space_after=11,
        accent=AMBER,
    )
    add_rect(s5, 7.10, 5.65, 5.50, 1.02, SOFT_AMBER, line_color=AMBER)
    add_textbox(s5, 7.25, 5.75, 5.20, 0.82, "同步设置对照基线（SAM-AMG）：\n零样本无提示自动掩膜生成，验证“无领域先验直接用通用大模型”与“领域 Prompt 引导 SAM”的本质差距。", font_size=12, bold=True, color=RGBColor(0x9C, 0x4A, 0x0A))

    # =========================================================================
    # SLIDE 6: Part 3 - SOTA Baseline Results (StarDist)
    # =========================================================================
    s6 = prs.slides.add_slide(blank_layout)
    add_header(s6, "（3）结果展示", "SOTA 基准表现：StarDist (2D_versatile_he) 14 例测试结果", 6)

    # Left Chart
    add_rect(s6, 0.55, 0.95, 8.15, 5.95, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s6, ROOT / "outputs" / "sota_stardist" / "dice_iou_summary.png", 0.65, 1.05, 7.95, 5.75)

    # Right KPIs & Analysis
    add_kpi_card(s6, 8.95, 0.95, 3.83, 1.18, "平均 Dice / IoU", "0.8051 / 0.6755", "14 例中有 9 例 Dice 超过 0.80", BLUE)
    add_kpi_card(s6, 8.95, 2.28, 3.83, 1.18, "Precision vs Recall", "0.8518 vs 0.7680", "精确率高，召回率低 8.38%（漏检为主）", NAVY)
    add_kpi_card(s6, 8.95, 3.61, 3.83, 1.18, "平均检出核数 / 耗时", "448 核 / 0.72 s", "CPU 推理高效稳定，零样本基线扎实", TEAL)

    add_rect(s6, 8.95, 4.95, 3.83, 1.95, CARD_BG, line_color=BORDER_GRAY)
    add_textbox(s6, 9.12, 5.05, 3.5, 0.30, "极值样本诊断", font_size=13, bold=True, color=NAVY)
    add_bullets(
        s6,
        9.12,
        5.38,
        3.5,
        1.45,
        [
            ("最好：", "TCGA-ZF-A9R5，Dice 0.8547，Recall 0.8872。"),
            ("最差：", "TCGA-AC-A2FO，Dice 0.7136，Precision 0.8844 但 Recall 骤降至 0.5981。"),
        ],
        font_size=11.5,
        space_after=8,
        accent=AMBER,
    )

    # =========================================================================
    # SLIDE 7: Part 3 - Three-Way Quantitative Comparison
    # =========================================================================
    s7 = prs.slides.add_slide(blank_layout)
    add_header(s7, "（3）结果展示", "核心对比：StarDist SOTA vs SAM-AMG vs Our SAM-Hybrid", 7)

    # Top Left: Grouped Bar Chart
    add_rect(s7, 0.55, 0.95, 7.15, 5.95, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s7, ROOT / "outputs" / "comparison" / "model_comparison_bar.png", 0.65, 1.05, 6.95, 5.75)

    # Right Top: Summary Table
    add_styled_table(
        s7,
        7.92,
        0.95,
        4.86,
        2.35,
        headers=["方法", "Dice", "IoU", "Prec", "Rec"],
        rows=[
            ["SOTA: StarDist", "0.8051", "0.6755", "0.8518", "0.7680"],
            ["SAM-AMG (零样本)", "0.3649", "0.2253", "0.4593", "0.3150"],
            ["Our SAM-Hybrid", "0.8159", "0.6901", "0.8073", "0.8276"],
            ["Our vs SOTA", "+1.08%", "+1.46%", "-4.45%", "+5.96%"],
        ],
        highlight_row=2,
    )

    # Right Bottom: Key Takeaways
    add_rect(s7, 7.92, 3.50, 4.86, 3.40, CARD_BG, line_color=AMBER)
    add_textbox(s7, 8.12, 3.65, 4.45, 0.35, "定量对比核心结论", font_size=15, bold=True, color=AMBER)
    add_bullets(
        s7,
        8.12,
        4.08,
        4.48,
        2.70,
        [
            ("全面超越 SOTA：", "Our SAM-Hybrid 平均 Dice 达 0.8159（+1.08%），IoU 达 0.6901（+1.46%），14 例中 10 胜 4 负（胜率 71.4%）。"),
            ("精准打通召回瓶颈：", "Recall 从 0.7680 跃升至 0.8276（+5.96%），精确率仅温和回退 4.45%，换取更高的整体 F1/Dice。"),
            ("远超纯 SAM 基线：", "相比零样本 SAM-AMG（Dice 0.3649），提升超 +45 个百分点，证明病理先验 Prompt 是释放 SAM 潜力的关键。"),
        ],
        font_size=12,
        space_after=10,
        accent=AMBER,
    )

    # =========================================================================
    # SLIDE 8: Part 3 - Per-Sample Curve & Visual Comparisons
    # =========================================================================
    s8 = prs.slides.add_slide(blank_layout)
    add_header(s8, "（3）结果展示", "逐样本表现与典型难例六联可视化对比", 8)

    # Top: Per-sample Dice Curve
    add_rect(s8, 0.55, 0.90, 12.23, 2.75, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s8, ROOT / "outputs" / "comparison" / "per_sample_dice_comparison.png", 0.65, 0.94, 12.03, 2.66)

    # Bottom: 2 Visual 6-Panel Comparisons stacked cleanly
    add_rect(s8, 0.55, 3.76, 12.23, 1.56, CARD_BG, line_color=TEAL)
    add_textbox(s8, 0.70, 3.80, 11.9, 0.25, "最大提升样本 TCGA-HT-8564-01Z-00-DX1（StarDist 0.7494 → Our 0.8012，Dice +5.18%，Recall +12.35%）", font_size=10.5, bold=True, color=TEAL)
    add_picture_fit(s8, ROOT / "outputs" / "comparison" / "visual_comparisons" / "TCGA-HT-8564-01Z-00-DX1_compare.png", 0.65, 4.04, 12.03, 1.24)

    add_rect(s8, 0.55, 5.42, 12.23, 1.56, CARD_BG, line_color=AMBER)
    add_textbox(s8, 0.70, 5.46, 11.9, 0.25, "原 SOTA 最差样本逆袭 TCGA-AC-A2FO-01A-01-TS1（StarDist 0.7136 → Our 0.7524，Dice +3.88%，Recall +9.77%）", font_size=10.5, bold=True, color=AMBER)
    add_picture_fit(s8, ROOT / "outputs" / "comparison" / "visual_comparisons" / "TCGA-AC-A2FO-01A-01-TS1_compare.png", 0.65, 5.70, 12.03, 1.24)

    # =========================================================================
    # SLIDE 9: Part 3 (Optional Task 3A) - 4-Way Ablation Study
    # =========================================================================
    s9 = prs.slides.add_slide(blank_layout)
    add_header(s9, "（3）结果展示·选做", "进阶实验一：四组组件消融实验验证各模块边际贡献", 9)

    add_rect(s9, 0.55, 0.95, 7.65, 5.95, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s9, ROOT / "outputs" / "advanced" / "ablation_comparison.png", 0.65, 1.05, 7.45, 5.75)

    add_rect(s9, 8.42, 0.95, 4.36, 5.95, CARD_BG, line_color=NAVY)
    add_textbox(s9, 8.62, 1.12, 3.96, 0.38, "消融阶梯与机理解读", font_size=16, bold=True, color=NAVY)
    add_bullets(
        s9,
        8.62,
        1.62,
        3.96,
        5.05,
        [
            ("A0 → A1（+39.3% Dice）：", "纯传统 H&E 苏木精去卷积 + Otsu（无深度学习）即可达到 0.7581 Dice，远高于无先验 SAM-AMG（0.3649）。"),
            ("关键发现（A1 vs A2）：", "纯物理模型 A1 的 Recall（0.7932）反而高于深度学习 StarDist（0.7680），从机理上证明了 H 通道是补全漏检核的绝佳提示源！"),
            ("A2 → A3（+1.08% Dice）：", "将 H 通道高召回候选送入 SAM ViT-B 精修过滤后与 StarDist 融合，实现 0.3649 → 0.7581 → 0.8051 → 0.8159 的严格单调递增。"),
            ("方法论启示：", "物理先验（H&E）+ 专用模型（StarDist）+ 基础大模型（SAM）三者互补，缺一不可。"),
        ],
        font_size=12.5,
        space_after=12,
        accent=TEAL,
    )

    # =========================================================================
    # SLIDE 10: Part 3 (Optional Task 3B) - Downstream Pathomics & Spatial TME
    # =========================================================================
    s10 = prs.slides.add_slide(blank_layout)
    add_header(s10, "（3）结果展示·选做", "进阶实验二：下游临床 Pathomics 形态学与空间微环境定量分析", 10)

    # Left: 14-Slide Pathomics Z-Score Heatmap
    add_rect(s10, 0.55, 0.92, 6.10, 6.00, CARD_BG, line_color=BORDER_GRAY)
    add_textbox(s10, 0.70, 0.98, 5.8, 0.28, "14 张 TCGA 切片 8 维 Pathomics 特征 Z-Score 画像", font_size=11.5, bold=True, color=NAVY)
    add_picture_fit(s10, ROOT / "outputs" / "advanced" / "pathomics_heatmap.png", 0.62, 1.28, 5.96, 5.56)

    # Right Top: Spatial Microenvironment 4-panel for densest slide
    add_rect(s10, 6.82, 0.92, 5.96, 2.38, CARD_BG, line_color=TEAL)
    add_textbox(s10, 6.95, 0.96, 5.7, 0.26, "最致密切片 TCGA-44-2665（803 核，NND = 23.57 px，核密度热力图 + Delaunay 空间图）", font_size=10, bold=True, color=TEAL)
    add_picture_fit(s10, ROOT / "outputs" / "advanced" / "spatial_microenvironment" / "TCGA-44-2665-01B-06-BS6_spatial.png", 6.88, 1.24, 5.84, 2.02)

    # Right Middle: Spatial Microenvironment 4-panel for largest nuclei slide
    add_rect(s10, 6.82, 3.42, 5.96, 2.38, CARD_BG, line_color=AMBER)
    add_textbox(s10, 6.95, 3.46, 5.7, 0.26, "最大核异型切片 TCGA-AO-A0J2（平均核面积 587.64 px²，核形态与 H-OD 分布）", font_size=10, bold=True, color=AMBER)
    add_picture_fit(s10, ROOT / "outputs" / "advanced" / "spatial_microenvironment" / "TCGA-AO-A0J2-01A-01-BSA_spatial.png", 6.88, 3.74, 5.84, 2.02)

    # Right Bottom: Summary Strip
    add_rect(s10, 6.82, 5.92, 5.96, 1.00, SOFT_TEAL, line_color=TEAL)
    add_textbox(
        s10,
        6.98,
        5.98,
        5.65,
        0.88,
        "临床跃迁：从“像素掩膜”升级为可解释病理特征（14 例均值：529.9 核/张、平均核面积 424.4 px²、圆度 0.787、NND 27.96 px、Clark-Evans R = 1.26），可直接支撑肿瘤异型性与微环境分型。",
        font_size=11,
        bold=True,
        color=DEEP_NAVY,
    )

    # =========================================================================
    # SLIDE 11: Part 3 (Optional Task 3C) - PanNuke Multi-Organ Generalization
    # =========================================================================
    s11_pan = prs.slides.add_slide(blank_layout)
    add_header(s11_pan, "（3）结果展示·选做", "进阶实验三：更复杂数据集 PanNuke（8 器官 40 例）跨数据集与实例级 AJI/PQ 验证", 11)

    # Left Top: Overall Pixel + Instance Chart
    add_rect(s11_pan, 0.55, 0.92, 5.95, 3.35, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s11_pan, ROOT / "outputs" / "pannuke" / "comparison" / "pannuke_overall_comparison.png", 0.62, 0.98, 5.80, 3.22)

    # Right Top: 8-Organ Breakdown Chart
    add_rect(s11_pan, 6.72, 0.92, 6.06, 3.35, CARD_BG, line_color=BORDER_GRAY)
    add_picture_fit(s11_pan, ROOT / "outputs" / "pannuke" / "comparison" / "pannuke_by_organ.png", 6.80, 0.98, 5.90, 3.22)

    # Bottom Left: Metrics Table
    add_styled_table(
        s11_pan,
        0.55,
        4.42,
        6.35,
        2.50,
        headers=["PanNuke (40例/8器官)", "Dice", "IoU", "Recall", "AJI(实例)", "PQ(实例)"],
        rows=[
            ["SOTA: StarDist", "0.7762", "0.6399", "0.6876", "0.6076", "0.6221"],
            ["SAM-AMG (零样本)", "0.6101", "—", "—", "0.3095", "0.3510"],
            ["Our SAM-Hybrid", "0.8207", "0.7000", "0.8085", "0.6348", "0.6169"],
            ["Our vs SOTA 变化", "+4.45%", "+6.01%", "+12.09%", "+2.71%", "-0.52%"],
        ],
        highlight_row=2,
    )

    # Bottom Right: Cross-Dataset Findings
    add_rect(s11_pan, 7.12, 4.42, 5.66, 2.50, SOFT_AMBER, line_color=AMBER)
    add_textbox(s11_pan, 7.30, 4.52, 5.3, 0.34, "跨数据集泛化核心结论（显著扩大领先优势）", font_size=14, bold=True, color=AMBER)
    add_bullets(
        s11_pan,
        7.30,
        4.90,
        5.32,
        1.95,
        [
            ("8/8 器官全胜、38/40 胜率（95%）：", "在肺（+6.55%）、乳腺（+5.87%）、肾（+5.83%）等难例器官上提升尤为惊人。"),
            ("越复杂、优势越大：", "跨多器官后 StarDist 召回率跌至 68.8%，Our 方案拉回 +12.09% Recall，同时真实实例级 AJI 提升 +2.71%（33/40 胜）。"),
            ("零微调强泛化：", "证明 H&E-Guided Residual SAM 并非在 MoNuSeg 过拟合，而是跨器官通用的稳健方案。"),
        ],
        font_size=11.5,
        space_after=7,
        accent=AMBER,
    )

    # =========================================================================
    # SLIDE 12: Part 4 - Discussion & Summary
    # =========================================================================
    s11 = prs.slides.add_slide(blank_layout)
    add_header(s11, "（4）讨论总结", "项目亮点、当前局限性与未来改进方向", 12)

    # Left: Key Achievements & Value
    add_rect(s11, 0.55, 0.95, 5.95, 5.95, CARD_BG, line_color=TEAL)
    add_rect(s11, 0.55, 0.95, 5.95, 0.48, TEAL, rounded=False)
    add_textbox(s11, 0.75, 1.02, 5.5, 0.35, "核心成果与技术亮点", font_size=16, bold=True, color=WHITE)
    add_bullets(
        s11,
        0.75,
        1.62,
        5.55,
        5.0,
        [
            ("真正的智能体科研闭环：", "基于 DeepSeek Harness 实现“数据哈希校验 → 模型调度 → 定量评测 → 误差归因 → 报告撰写”全自动闭环，而非静态脚本。"),
            ("双环境解耦与端侧友好：", "隔离 TensorFlow 与 PyTorch CUDA 环境，FP16 原生分辨率推理使 SAM ViT-B 在 4 GB 显存笔记本上稳定运行。"),
            ("跨数据集稳健超越 SOTA：", "在 MoNuSeg（+1.08% Dice，10胜4负）与更复杂的 PanNuke 8大器官 40例（+4.45% Dice，+2.71% 实例 AJI，38胜2负）双数据集均显著超越 StarDist。"),
            ("拓展临床 Pathomics 价值：", "完成 4 组消融实验与 14 例切片的单核形态学 + Delaunay 空间微环境定量分析，让分割结果真正服务于病理诊断。"),
        ],
        font_size=13,
        space_after=14,
        accent=TEAL,
    )

    # Right: Limitations & Future Work
    add_rect(s11, 6.83, 0.95, 5.95, 5.95, CARD_BG, line_color=AMBER)
    add_rect(s11, 6.83, 0.95, 5.95, 0.48, AMBER, rounded=False)
    add_textbox(s11, 7.03, 1.02, 5.5, 0.35, "局限性剖析与未来展望", font_size=16, bold=True, color=WHITE)
    add_bullets(
        s11,
        7.03,
        1.62,
        5.55,
        5.0,
        [
            ("Precision 轻度回退（-4.45%）：", "高召回补全在深染间质区域引入少量假阳性；后续可在负样本背景加 Negative Point Prompt 进一步抑制过检。"),
            ("实例粘连与 PQ 细化：", "PanNuke 上 Dice/AJI 显著领先但 PQ 基本持平（-0.52%），后续可对 SAM 补全核引入分水岭/点提示拆分粘连核进一步提升 PQ。"),
            ("推理速度优化：", "StarDist 仅 0.72 s/张，SAM ViT-B 约 25 s/张；后续可替换为 MobileSAM 或 SAM 2 Tiny 实现 5–10× 加速。"),
            ("多模态病理智能体升级：", "结合视觉大模型（VLM）直接读图做细胞分类（肿瘤/淋巴/基质核）与自动化病理初筛报告生成。"),
        ],
        font_size=13,
        space_after=14,
        accent=AMBER,
    )

    # =========================================================================
    # SLIDE 13: Closing / Q&A
    # =========================================================================
    s12 = prs.slides.add_slide(blank_layout)
    set_slide_bg(s12, DEEP_NAVY)
    add_rect(s12, 0, 0, 0.25, 7.5, TEAL, rounded=False)
    add_rect(s12, 0.25, 0, 0.08, 7.5, AMBER, rounded=False)

    add_textbox(s12, 0.9, 1.75, 11.5, 0.95, "感谢各位老师与同学聆听！", font_size=40, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    add_textbox(s12, 0.9, 2.85, 11.5, 0.55, "敬请批评指正  |  Q & A", font_size=22, color=RGBColor(0x7F, 0xDB, 0xDA), align=PP_ALIGN.CENTER)

    add_rect(s12, 2.0, 4.05, 9.33, 2.25, RGBColor(0x18, 0x33, 0x58), line_color=BLUE, rounded=True)
    add_textbox(s12, 2.3, 4.20, 8.7, 0.35, "提交源码与完整实验产物清单（D:\\pathology-agent）", font_size=13.5, bold=True, color=RGBColor(0x7F, 0xDB, 0xDA))
    add_textbox(
        s12,
        2.3,
        4.60,
        8.75,
        1.55,
        "• 智能体驱动与规范：AGENTS.md  |  agent/run_sota_agent.py  |  run_comparison_agent.py  |  run_advanced_agent.py  |  run_pannuke_agent.py\n"
        "• 模型与分析工具：tools/run_stardist.py  |  run_sam.py  |  evaluate.py  |  compare_models.py  |  run_ablation_he.py  |  run_pathomics.py  |  evaluate_pannuke.py\n"
        "• 自动报告与图表：SOTA_REPORT.md  |  COMPARISON_REPORT.md  |  ADVANCED_ANALYSIS_REPORT.md  |  PANNUKE_REPORT.md",
        font_size=11.0,
        color=RGBColor(0xD6, 0xE4, 0xF0),
    )

    OUT_PPT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPT))
    print(f"Successfully generated {len(prs.slides)}-slide PPTX: {OUT_PPT}")


if __name__ == "__main__":
    build_presentation()
