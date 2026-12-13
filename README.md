# 病理图像分析智能体（Pathology Image Analysis Agent）

> **北京航空航天大学 生物与医学工程学院 课程项目**  
> **指导教师**：刘超  
> **参与人员**：李嘉澍、李籽嘉、孟泽锐

本项目基于开源智能体框架 **DeepSeek Harness**，构建了一套**双环境解耦、端到端闭环**的病理图像细胞核分割与临床 Pathomics 空间微环境分析智能体。

![系统架构图](outputs/sota_stardist/agent_architecture.jpg)

---

## 一、核心实验结果一览

### 1. MoNuSeg 测试集（14 张 1000×1000 H&E 病理切片）

| 方法 | Dice | IoU | Precision | Recall | Accuracy |
|---|---:|---:|---:|---:|---:|
| **SOTA 基准**：StarDist (`2D_versatile_he`) | 0.8051 | 0.6755 | **0.8518** | 0.7680 | **0.9211** |
| **SAM 基线**：零样本 SAM-AMG (`ViT-B`) | 0.3649 | 0.2253 | 0.4593 | 0.3150 | 0.7699 |
| **Our 结果**：H&E-Guided Residual SAM | **0.8159** | **0.6901** | 0.8073 | **0.8276** | 0.9202 |
| **Our 相对 SOTA 变化** | **+1.08%** | **+1.46%** | -4.45% | **+5.96%** | -0.09% |

- 逐样本胜率：**10 胜 4 负（71.4%）**；最大提升样本 `TCGA-HT-8564`（**+5.18% Dice, +12.35% Recall**）。

### 2. PanNuke 跨器官实例基准（8 大人体器官 × 5 张 = 40 张，1,636 个真实细胞核实例）

| 方法 | Dice | IoU | Recall | **AJI（实例）** | **PQ（实例）** |
|---|---:|---:|---:|---:|---:|
| **SOTA 基准**：StarDist (`2D_versatile_he`) | 0.7762 | 0.6399 | 0.6876 | 0.6076 | **0.6221** |
| **SAM 基线**：零样本 SAM-AMG (`ViT-B`) | 0.6101 | — | — | 0.3095 | 0.3510 |
| **Our 结果**：H&E-Guided Residual SAM | **0.8207** | **0.7000** | **0.8085** | **0.6348** | 0.6169 |
| **Our 相对 SOTA 变化** | **+4.45%** | **+6.01%** | **+12.09%** | **+2.71%** | -0.52% |

- 逐样本胜率：**38 胜 2 负（95.0% 胜率）**；真实实例级 AJI **33 胜 7 负（82.5%）**；**8/8 全部器官 Dice 提升**（肺 +6.55%、乳腺 +5.87%、肾 +5.83%、胰腺 +5.40%）。

### 3. 四组组件消融实验（MoNuSeg）
`A0` 零样本 SAM-AMG (**0.3649**) → `A1` 纯 H&E 去卷积+Otsu (**0.7581**, Recall 0.7932) → `A2` StarDist SOTA (**0.8051**) → `A3` Our SAM-Hybrid (**0.8159**)。

---

## 二、仓库目录结构

```text
pathology-agent/
├── AGENTS.md                        # DeepSeek Harness 工作区规范与工具字典
├── .env.example                     # DeepSeek API 密钥配置模板（请勿提交真实密钥）
├── requirements_agent.txt           # 智能体控制层依赖 (DeepSeek Harness SDK)
├── requirements_stardist.txt        # StarDist / Pathomics / 消融 / PPT 依赖 (Python 3.10)
├── requirements_sam.txt             # SAM GPU 推理依赖 (Python 3.11 + PyTorch CUDA)
├── agent/                           # 【智能体驱动入口】
│   ├── run_sota_agent.py            #   阶段1：StarDist SOTA 基准智能体
│   ├── run_comparison_agent.py      #   阶段2：SAM 基线 & Our SAM-Hybrid 三方对比智能体
│   ├── run_advanced_agent.py        #   阶段3A：四组消融 + Pathomics 空间微环境分析智能体
│   └── run_pannuke_agent.py         #   阶段3B：PanNuke 8 大器官跨数据集泛化智能体
├── tools/                           # 【视觉模型与分析工具箱】
│   ├── run_stardist.py              #   StarDist 2D (2D_versatile_he) 实例推理
│   ├── run_sam.py                   #   SAM ViT-B 推理 (--mode amg / --mode ours, 支持断点续跑)
│   ├── evaluate.py                  #   统一二值分割评测与四联误差图生成
│   ├── compare_models.py            #   三方横向对比与六联可视化
│   ├── run_ablation_he.py           #   纯 H&E 苏木精去卷积传统基线与四组消融图
│   ├── run_pathomics.py             #   单核形态学、苏木精光密度、Delaunay 空间图与核密度热力图
│   ├── fetch_pannuke.py             #   从 PanNuke fold3 parquet 抽取 8 器官 40 例测试集
│   ├── evaluate_pannuke.py          #   像素级 + 真实实例级 AJI/PQ + 8 器官拆分评测
│   ├── make_ppt_visuals.py          #   生成汇报用实拍流程图与消融对比图
│   └── build_ppt_template.py        #   基于北航模板一键生成 14 页答辩 PPT
├── data/
│   └── PanNuke_MultiOrgan/          # PanNuke 8 器官 40 例均衡测试集（含真实实例标注）
└── outputs/                         # 完整实验指标、对比图、4 份自动中文分析报告与 14 页 PPT
    ├── 病理图像分析智能体_北航模板汇报.pptx
    ├── sota_stardist/SOTA_REPORT.md
    ├── comparison/COMPARISON_REPORT.md
    ├── advanced/ADVANCED_ANALYSIS_REPORT.md
    └── pannuke/comparison/PANNUKE_REPORT.md
```

---

## 三、队友快速复现指南

### 第 1 步：克隆仓库
```bash
git clone https://github.com/Kevin24101050/pathology-image-analysis-agent.git
cd pathology-image-analysis-agent
```

### 第 2 步：配置双模型环境（避免 TensorFlow 与 PyTorch 依赖冲突）

1. **创建 StarDist & 分析环境（Python 3.10）**：
   ```bash
   conda create -y -p ./.conda_stardist python=3.10 pip
   ./.conda_stardist/Scripts/python.exe -m pip install -r requirements_stardist.txt
   ```
2. **创建 SAM GPU 环境（Python 3.11 + CUDA 12.1）**：
   ```bash
   conda create -y -p ./.conda_sam python=3.11 pip
   ./.conda_sam/Scripts/python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
   ./.conda_sam/Scripts/python.exe -m pip install -r requirements_sam.txt
   ```
3. **安装 DeepSeek Harness 智能体环境**：
   ```bash
   python -m venv .venv_agent
   ./.venv_agent/Scripts/python.exe -m pip install -r requirements_agent.txt
   ```
   复制 `.env.example` 到你的 `dsh-home` 目录并重命名为 `.env`，填入自己的 `DEEPSEEK_API_KEY`。

### 第 3 步：准备权重与数据集
1. **下载 SAM ViT-B 权重（358 MB）**：
   ```bash
   mkdir -p cache/sam
   curl -L -o cache/sam/sam_vit_b_01ec64.pth https://dl.fbaipublicfiles.com/segment_anything/sam_vit_b_01ec64.pth
   ```
   *(StarDist `2D_versatile_he` 权重将在首次运行 `run_stardist.py` 时自动下载至 `cache/keras/`。)*
2. **数据准备**：
   - 将课程下发的 `MoNuSeg_学生数据包` 放置到本地（可通过 `--data-dir` 指定路径）；
   - `data/PanNuke_MultiOrgan/` 已随仓库提供 40 例 8 器官测试集，亦可重新运行 `tools/fetch_pannuke.py` 从 HuggingFace `RationAI/PanNuke` 抽取。

### 第 4 步：一键运行各阶段智能体（或单独调用工具脚本）

- **方式 A：通过 DeepSeek Harness 智能体全自动运行**（把 `--workspace` 和 `--dsh-home` 改为你的本地路径）：
  ```bash
  # 1. MoNuSeg StarDist SOTA 基准
  python agent/run_sota_agent.py --workspace . --dsh-home /path/to/dsh-home

  # 2. MoNuSeg SAM-AMG & Our SAM-Hybrid 三方对比
  python agent/run_comparison_agent.py --workspace . --dsh-home /path/to/dsh-home

  # 3. 选做：四组消融 + 下游 Pathomics 空间微环境分析
  python agent/run_advanced_agent.py --workspace . --dsh-home /path/to/dsh-home

  # 4. 选做：PanNuke 8 大器官跨数据集与实例级 AJI/PQ 验证
  python agent/run_pannuke_agent.py --workspace . --dsh-home /path/to/dsh-home
  ```

- **方式 B：无 API Key 时直接运行底层视觉模型与评测脚本复现全部数值**：
  ```bash
  # StarDist 推理 + 评测
  ./.conda_stardist/Scripts/python.exe tools/run_stardist.py --data-dir /path/to/MoNuSeg --output-dir outputs/sota_stardist
  ./.conda_stardist/Scripts/python.exe tools/evaluate.py --data-dir /path/to/MoNuSeg --pred-dir outputs/sota_stardist

  # SAM-AMG 与 Our SAM-Hybrid 推理 + 三方对比
  ./.conda_sam/Scripts/python.exe tools/run_sam.py --mode amg --data-dir /path/to/MoNuSeg --output-dir outputs/sam_amg --checkpoint cache/sam/sam_vit_b_01ec64.pth
  ./.conda_sam/Scripts/python.exe tools/run_sam.py --mode ours --data-dir /path/to/MoNuSeg --stardist-dir outputs/sota_stardist --output-dir outputs/sam_ours --checkpoint cache/sam/sam_vit_b_01ec64.pth
  ./.conda_sam/Scripts/python.exe tools/compare_models.py --data-dir /path/to/MoNuSeg
  ```

---

## 四、硬件要求
- **最低配置**：支持 4 GB 显存笔记本 GPU（本项目在 **NVIDIA GeForce RTX 2050 4 GB + 16 GB RAM** 上全程实测跑通，FP16 峰值显存约 1.85 GB）。
