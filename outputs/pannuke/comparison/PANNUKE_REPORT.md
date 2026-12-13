# PanNuke 多器官跨数据集泛化验证报告

> 数据集：RationAI/PanNuke fold3 多器官子集（8 种器官 × 5 张 = 40 张）  
> 评测脚本：`D:\pathology-agent\tools\evaluate_pannuke.py`  
> 生成时间：2026-12-13  
> 口径：以 `pannuke_summary.json` 为主；器官级 P/R、DQ/SQ、胜负与最值来自同一批预测和真实实例 ID 的补充统计。数值为描述性结果，未做显著性检验。

## 1. 摘要

在 40 张 PanNuke 多器官图像上对比 StarDist SOTA、零样本 SAM-AMG 和 Our SAM-Hybrid。数据覆盖 Breast、Colon、Lung、Kidney、Prostate、Stomach、Pancreatic、Liver 共 8 种器官，含 1,636 个真实单核实例。

核心结果：

- **Our SAM-Hybrid 像素级指标全面提升。** Dice 0.7762→0.8207（+4.45 个百分点），IoU 0.6399→0.7000（+6.01），Recall 0.6876→0.8085（+12.09）；Precision 0.9014→0.8404（−6.10）。
- **AJI 提升，PQ 略降。** AJI 0.6076→0.6348（+2.71 个百分点），33/40 张胜出；PQ 0.6221→0.6169（−0.52 个百分点），19/40 张胜出。PQ 的轻微下降主要来自 SQ 降低，而不是 DQ 明显恶化。
- **跨器官 Dice 改善一致。** 8/8 器官平均 Dice 高于 StarDist；Lung 增益最大（+6.55 个百分点），Colon 最小（+1.07）。样本级 Dice 38/40 张胜出。
- **实例级改善不完全同步。** 6/8 器官平均 AJI 高于 StarDist，4/8 器官平均 PQ 高于 StarDist；Colon、Pancreatic、Breast 的实例级结果需谨慎解释。
- **零样本 SAM-AMG 不适合直接作为核实例分割器。** Dice 0.6101、AJI 0.3095、PQ 0.3510；Recall 0.7280 但 Precision 仅 0.5559，表现为前景覆盖多而实例粘连和误检严重。
- **与 MoNuSeg 方向一致。** 两数据集均表现为 Hybrid 提升 Dice/IoU/Recall、降低 Precision，且 SAM-AMG 远落后；PanNuke 增益更大，符合多器官异质性和更低 StarDist 召回带来的更大补漏空间。

结论：**Our SAM-Hybrid 在 PanNuke 上是有效的召回补漏型增强方案，像素级泛化明确、AJI 有改善；但 PQ 尚未同步超越 StarDist，实例边界质量和误检抑制仍是关键短板。**

## 2. 数据与清单核查

`dataset_meta.json` 与 `XY配对清单.csv` 核查结果：

| 核查项 | 结果 |
|---|---|
| 清单样本数 / 元数据声明 | 40 / 40 |
| 器官分组 | 8 器官各 5 张 |
| 清单真实核总数 / 元数据声明 | 1,636 / 1,636 |
| X、Y、实例 `.npy` 缺失路径 | 0 |
| 重复 X 条目 | 0 |
| 图像/掩膜/实例尺寸 | 全部 256×256，逐样本三者一致 |
| 实例 ID 数与 `num_gt_nuclei` | 40/40 一致 |
| 实例数据类型 | int32 |

五类标签计数与元数据核对：

| 类别 | 清单合计 | 元数据分布 |
|---|---:|---:|
| Neoplastic | 534 | 534 |
| Inflammatory | 664 | 664 |
| Connective | 320 | 320 |
| Dead | 0 | 未单列（本子集为 0） |
| Epithelial | 118 | 118 |
| 合计 | 1,636 | 1,636 |

说明：Y 掩膜为二值前景（0/255），真实实例身份由独立 `gt_instances/*_inst.npy` 提供；5 类标签在清单中以每类计数给出。所选 40 张中 Dead 为 0，故无法评估该类。路径、尺寸、实例数和类别汇总均一致，数据可用于像素与 AJI/PQ 评测。

## 3. 实验与评测设置

实际运行命令：

```powershell
D:\pathology-agent\.conda_stardist\python.exe D:\pathology-agent\tools\run_stardist.py --data-dir D:\pathology-agent\data\PanNuke_MultiOrgan --output-dir D:\pathology-agent\outputs\pannuke\sota_stardist --n-tiles 1 1 1
D:\pathology-agent\.conda_sam\python.exe D:\pathology-agent\tools\run_sam.py --mode amg --data-dir D:\pathology-agent\data\PanNuke_MultiOrgan --output-dir D:\pathology-agent\outputs\pannuke\sam_amg
D:\pathology-agent\.conda_sam\python.exe D:\pathology-agent\tools\run_sam.py --mode ours --data-dir D:\pathology-agent\data\PanNuke_MultiOrgan --stardist-dir D:\pathology-agent\outputs\pannuke\sota_stardist --output-dir D:\pathology-agent\outputs\pannuke\sam_ours
D:\pathology-agent\.conda_stardist\python.exe D:\pathology-agent\tools\evaluate_pannuke.py
```

三套方法均完成 40/40 预测。StarDist 生成 40 个掩膜和 40 个实例标签；SAM-AMG 与 Our Hybrid 各生成 40 个掩膜；评测生成 8 张器官代表样本对比图。指标定义：Dice = 2TP/(2TP+FP+FN)，IoU = TP/(TP+FP+FN)；Precision 衡量预测前景正确率，Recall 衡量真实前景召回率；AJI 为实例级聚合 Jaccard 指数；PQ = DQ × SQ，DQ 反映实例检测/匹配质量，SQ 反映匹配实例分割质量。汇总均为先逐图计算、再对 40 张取平均；器官指标为对应 5 张的平均。

## 4. 总体结果

### 4.1 像素级指标

| 方法 | Dice ↑ | IoU ↑ | Precision ↑ | Recall ↑ |
|---|---:|---:|---:|---:|
| StarDist SOTA | 0.7762 | 0.6399 | **0.9014** | 0.6876 |
| SAM-AMG 零样本基线 | 0.6101 | 0.4540 | 0.5559 | 0.7280 |
| **Our SAM-Hybrid** | **0.8207** | **0.7000** | 0.8404 | **0.8085** |
| Ours − SOTA | **+0.0445** | **+0.0601** | **−0.0610** | **+0.1209** |

解读：Our Hybrid 相对 StarDist 的 Dice、IoU、Recall 分别提升 4.45、6.01、12.09 个百分点，说明 SAM 残差补漏恢复了 StarDist 漏检；Precision 下降 6.10 个百分点，表明新增候选包含假阳性或边界外溢。SAM-AMG 的 Recall 虽高于 StarDist，但 Precision 严重不足，Dice/IoU 大幅落后，说明通用 SAM 掩膜不能直接替代病理核级筛选与实例分离。Our Hybrid 相比 SAM-AMG，Dice 提升 21.06 个百分点、IoU 提升 24.60 个百分点。

### 4.2 真实实例级指标

| 方法 | AJI ↑ | PQ ↑ | DQ（辅助） | SQ（辅助） |
|---|---:|---:|---:|---:|
| StarDist SOTA | 0.6076 | **0.6221** | 0.7634 | **0.8146** |
| SAM-AMG 零样本基线 | 0.3095 | 0.3510 | 0.4498 | 0.7813 |
| **Our SAM-Hybrid** | **0.6348** | 0.6169 | **0.7653** | 0.8045 |
| Ours − SOTA | **+0.0271** | **−0.0052** | +0.0020 | −0.0100 |

解读：AJI 从 0.6076 增至 0.6348（+2.71 个百分点），33/40 张胜出，说明补漏在实例匹配层面总体有效。PQ 下降 0.52 个百分点；分解后 DQ 略升 0.20 个百分点，而 SQ 下降约 1.00 个百分点，故 PQ 的小幅回退更接近新增核的边界质量或合并质量问题，而不是实例检测数量全面变差。像素 Dice 提升并不自动等价于更好的单核实例质量；在密集粘连区域，SAM 恢复区域可能增加核间重叠或边界外溢。

## 5. 八种器官的分器官结果

### 5.1 分器官 Dice 与实例指标

| 器官 | SOTA Dice | AMG Dice | Ours Dice | ΔDice | SOTA AJI | Ours AJI | ΔAJI | SOTA PQ | Ours PQ | ΔPQ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Breast | 0.7734 | 0.5977 | 0.8321 | +0.0587 | 0.6129 | 0.6238 | +0.0108 | 0.6086 | 0.5935 | −0.0150 |
| Colon | 0.7453 | 0.5803 | 0.7560 | +0.0107 | 0.5808 | 0.5754 | −0.0055 | 0.6001 | 0.5302 | −0.0699 |
| Kidney | 0.7826 | 0.4461 | 0.8409 | +0.0583 | 0.6069 | 0.6504 | +0.0435 | 0.6186 | 0.6485 | +0.0299 |
| Liver | 0.7936 | 0.7271 | 0.8473 | +0.0537 | 0.6364 | 0.6795 | +0.0431 | 0.6307 | 0.6454 | +0.0148 |
| Lung | 0.7301 | 0.6141 | 0.7956 | +0.0655 | 0.5555 | 0.6139 | +0.0584 | 0.5686 | 0.5871 | +0.0184 |
| Pancreatic | 0.7113 | 0.5261 | 0.7653 | +0.0540 | 0.5264 | 0.5123 | −0.0140 | 0.5866 | 0.5808 | −0.0059 |
| Prostate | 0.8028 | 0.5835 | 0.8357 | +0.0329 | 0.6127 | 0.6573 | +0.0447 | 0.6350 | 0.5949 | −0.0401 |
| Stomach | **0.8709** | **0.8061** | **0.8929** | +0.0220 | **0.7294** | **0.7655** | +0.0361 | **0.7284** | **0.7548** | +0.0265 |

### 5.2 分器官 Precision / Recall 变化

| 器官 | SOTA Precision | Ours Precision | ΔPrecision | SOTA Recall | Ours Recall | ΔRecall |
|---|---:|---:|---:|---:|---:|---:|
| Breast | 0.8830 | 0.8293 | −0.0537 | 0.6917 | 0.8438 | +0.1521 |
| Colon | 0.9180 | 0.7905 | −0.1275 | 0.6327 | 0.7343 | +0.1016 |
| Kidney | 0.8918 | 0.8672 | −0.0246 | 0.7034 | 0.8228 | +0.1194 |
| Liver | 0.9088 | 0.8550 | −0.0539 | 0.7045 | 0.8415 | +0.1369 |
| Lung | 0.8653 | 0.8199 | −0.0454 | 0.6332 | 0.7816 | +0.1484 |
| Pancreatic | 0.9014 | 0.7732 | −0.1281 | 0.5932 | 0.7658 | +0.1726 |
| Prostate | 0.9363 | 0.8993 | −0.0370 | 0.7040 | 0.7810 | +0.0770 |
| Stomach | 0.9063 | 0.8887 | −0.0176 | 0.8384 | 0.8975 | +0.0591 |

### 5.3 分器官胜负统计

| 器官 | Dice 胜/5 | AJI 胜/5 | PQ 胜/5 |
|---|---:|---:|---:|
| Breast | 5 | 4 | 1 |
| Colon | 3 | 3 | 0 |
| Kidney | 5 | 4 | 4 |
| Liver | 5 | 4 | 4 |
| Lung | 5 | 5 | 3 |
| Pancreatic | 5 | 3 | 3 |
| Prostate | 5 | 5 | 0 |
| Stomach | 5 | 5 | 4 |
| **合计** | **38/40** | **33/40** | **19/40** |

## 6. 八器官鲁棒性分析

### 6.1 总体鲁棒性

- **8/8 器官 Dice 提升**：混合补漏在多器官形态与染色差异下具有一致正向作用。
- **Dice 变异度下降**：40 张样本 Dice 标准差由 StarDist 的 0.0741 降至 Our Hybrid 的 0.0595；最差单图 Dice 由 0.5188 提升到 0.5953，说明均值和最差样本下限均改善。
- **器官均值范围收窄**：StarDist 器官均值 Dice 范围为 0.7113–0.8709，Our Hybrid 为 0.7653–0.8929；高低器官差距由约 15.96 个百分点降至 12.76 个百分点。
- **AJI 器官间波动略有增加**：AJI 均值提高，但样本标准差由 0.0911 增至 0.0997，说明整体实例匹配改善的同时，少数样本副作用更突出。
- **PQ 胜率仅 19/40**：器官级 PQ 在 Kidney、Liver、Lung、Stomach 提升，在 Breast、Colon、Pancreatic、Prostate 下降，说明实例层面仍是部分器官获益、部分器官受损。

### 6.2 器官分层解读

1. **Stomach：综合表现最佳且稳定。** StarDist 已较强（Dice 0.8709、AJI 0.7294、PQ 0.7284），Our Hybrid 进一步达到 Dice 0.8929、AJI 0.7655、PQ 0.7548，5/5 样本 Dice 和 AJI 胜出，且没有明显损害实例质量。
2. **Lung：Dice 与 AJI 增益最大。** Dice +6.55、AJI +5.84、Recall +14.84 个百分点；基线 Recall 仅 0.6332，提示漏检明显，Hybrid 在低召回、边界相对可辨的器官上收益最大。
3. **Kidney 与 Liver：像素与实例指标同向改善。** Kidney 的 Dice +5.83、AJI +4.35、PQ +2.99 个百分点；Liver 的 Dice +5.37、AJI +4.31、PQ +1.48 个百分点。两者 Precision 仅小幅下降，是较理想的部署场景。
4. **Breast：像素增益大，实例质量未同步。** Dice +5.87、Recall +15.21 个百分点，但 AJI 仅 +1.08、PQ −1.50 个百分点，提示 SAM 恢复区域可能带来边界外溢或核间融合。
5. **Prostate：AJI 改善但 PQ 明显下降。** AJI +4.47、Recall +7.70 个百分点，但 PQ −4.01 个百分点，5 张中 PQ 全部未胜出，说明新增实例匹配改善而匹配实例的边界纯度下降。
6. **Pancreatic：整体最难。** StarDist Dice 最低（0.7113），Our Hybrid 虽升至 0.7653 仍为 8 器官最低；AJI −1.40、PQ −0.59 个百分点。Recall +17.26 同时 Precision −12.81，是补漏收益与假阳性代价最尖锐的器官。
7. **Colon：平均 Dice 增益最小，PQ 回退最大。** Dice 仅 +1.07，AJI −0.55、PQ −6.99 个百分点，Precision −12.75 个百分点；是硬负样本抑制和实例后处理最迫切的场景。

### 6.3 SAM-AMG 的器官差异

- AMG Dice 在 Stomach 最高（0.8061），在 Kidney 最低（0.4461）；40 图 Dice 标准差高达 0.1436，明显高于 StarDist 的 0.0741 和 Hybrid 的 0.0595。
- AMG 在 Stomach 的 Dice 很高，但 AJI 仅 0.2575、PQ 仅 0.4419：Recall 0.9247 伴随 Precision 0.7159、DQ 很低，是前景覆盖大但实例粘连的典型表现。
- Kidney 上 AMG Recall 达 0.8094，但 Precision 仅 0.3274、DQ 仅 0.3779，证明零样本 AMG 对器官和染色域变化高度敏感，不能仅凭像素 Recall 判断实例分割能力。

## 7. 与 MoNuSeg 的跨数据集一致性讨论

本项目已有的 MoNuSeg 14 例测试采用相同思路的三方流程，但其汇总主要输出像素级指标，未提供 AJI/PQ 实例汇总。因此本节重点讨论像素级方向性一致性，实例级仅对 PanNuke 内部作判断。

### 7.1 两数据集总体指标对照

| 数据集 | 方法 | Dice | IoU | Precision | Recall |
|---|---|---:|---:|---:|---:|
| MoNuSeg（14 例） | StarDist SOTA | 0.8051 | 0.6755 | 0.8518 | 0.7680 |
| MoNuSeg（14 例） | SAM-AMG | 0.3649 | 0.2253 | 0.4593 | 0.3150 |
| MoNuSeg（14 例） | Our Hybrid | 0.8159 | 0.6901 | 0.8073 | 0.8276 |
| MoNuSeg（14 例） | Ours − SOTA | **+0.0108** | **+0.0146** | **−0.0445** | **+0.0596** |
| PanNuke（40 例） | StarDist SOTA | 0.7762 | 0.6399 | 0.9014 | 0.6876 |
| PanNuke（40 例） | SAM-AMG | 0.6101 | 0.4540 | 0.5559 | 0.7280 |
| PanNuke（40 例） | Our Hybrid | 0.8207 | 0.7000 | 0.8404 | 0.8085 |
| PanNuke（40 例） | Ours − SOTA | **+0.0445** | **+0.0601** | **−0.0610** | **+0.1209** |

### 7.2 一致的方向性

1. **Dice、IoU、Recall 均提升，Precision 均下降。** 两数据集呈完全相同的收益/代价方向，说明 Hybrid 的核心机制不是针对单一数据集的偶然拟合，而是稳定的补漏驱动增强。
2. **Recall 增益最大，Dice 次之，IoU 再次。** MoNuSeg Recall 提升 5.96 个百分点，PanNuke 提升 12.09 个百分点；两者 Recall 增益都明显大于 Dice/IoU，说明主要解决 StarDist 漏检瓶颈。
3. **SAM-AMG 在两数据集均显著落后。** MoNuSeg AMG Dice 仅 0.3649，PanNuke 为 0.6101；共同结论是通用 SAM 自动掩膜不能替代病理核先验、提示和后处理。
4. **StarDist 的高精度、低召回特征一致。** MoNuSeg Precision/Recall 为 0.8518/0.7680，PanNuke 为 0.9014/0.6876，均存在召回短板，为 Hybrid 留下主要提升空间。
5. **样本胜负方向一致。** MoNuSeg 上 Hybrid 在 10/14 张 Dice 胜出；PanNuke 上在 38/40 张胜出，未出现跨数据集方向反转。

### 7.3 差异及可能原因

1. **PanNuke 的 Dice/IoU 增益更大。** PanNuke 增量为 +4.45/+6.01 个百分点，MoNuSeg 为 +1.08/+1.46。PanNuke 是 8 器官混合队列，组织形态、染色和核密度差异更大，StarDist 漏检更严重（Recall 0.6876 < 0.7680），补漏空间更大。
2. **PanNuke 的 Precision 代价也更大。** PanNuke Precision 下降 6.10 个百分点，高于 MoNuSeg 的 4.45；多器官场景下 SAM 候选面对更复杂背景，假阳性更难用统一阈值抑制。
3. **绝对 Dice 不宜直接横向比较。** 两数据集在样本来源、分辨率（PanNuke 256×256 局部块 vs MoNuSeg 1000×1000 视野）、核密度与标注裁剪上不同，应重点比较方法排序和相对增量。
4. **实例级一致性尚不能下结论。** MoNuSeg 现有汇总未含 AJI/PQ，而 PanNuke 显示 AJI 提升、PQ 略降的分化。若需实例级跨数据集验证，应对 MoNuSeg 使用真实实例 ID 和相同 AJI/PQ 口径补算，或统一使用 PanNuke 的实例评测协议。

### 7.4 跨数据集一致性结论

两数据集上，Our SAM-Hybrid 均稳定表现为 **Dice、IoU、Recall 上升，Precision 下降**，且 SAM-AMG 均明显劣于两种基于 StarDist 的方案。这说明核心行为具有跨数据集可复现性。但 PanNuke 实例级结果揭示了 AJI 提升而 PQ 略降的结构性代价，因此现有证据支持像素级与 AJI 层面的泛化，尚不足以支持 PQ 层面全面超越 StarDist。

## 8. 错误模式与局限性

### 8.1 主要错误模式

1. **SAM 补漏带来假阳性与边界外溢。** Precision 在 8/8 器官均下降，Colon 与 Pancreatic 最明显（−12.75、−12.81 个百分点），说明 H/E 阈值与候选筛选仍不能完全剔除背景纹理、间质或相邻核外溢。
2. **实例分离质量是 PQ 限制因素。** Overall DQ 基本持平甚至略升，但 SQ 下降约 1.00 个百分点；新增 SAM 区域容易与已有 StarDist 实例粘连，降低匹配实例的边界纯度。
3. **混合框架继承 StarDist 错误。** Hybrid 保留 StarDist 实例 ID，仅对 StarDist 空洞区域增加 SAM 实例，因此无法修复已发生的错误合并、错误分裂或误检，只能在漏检区域补强。
4. **困难样本拉低器官均值。** Dice 落后的 2 张样本均来自 Colon，其中 `PanNuke_Colon_0709` Dice 下降约 9.71 个百分点；AJI 落后的 7 张样本分布于 Breast、Colon、Kidney、Pancreatic、Liver，说明补漏具有样本依赖性。

### 8.2 局限性

- 每器官仅 5 张样本，器官均值受单张困难样本影响较大；本报告为描述性统计，未做配对显著性检验或置信区间估计。
- PanNuke 子集 Dead 类为 0，无法评估该类别；本次也未单独评测 5 类标签的分类准确性。
- PanNuke 的 Y 掩膜为二值前景，实例级评测依赖独立实例 `.npy`；结论覆盖空间分割与匹配，不覆盖类别判定。
- SAM-AMG 采用固定零样本配置，未针对病理核尺度、密度或染色调参，其作用主要是说明通用 SAM 的直接使用局限。
- MoNuSeg 与 PanNuke 的图像尺寸、组织来源与样本规模不同，跨数据集结论应视为方向性验证，不能替代统一采集条件下的外部测试。

## 9. 结论与建议

### 9.1 最终结论

1. 在 PanNuke 8 器官 40 例上，**Our SAM-Hybrid 像素级泛化能力明确优于 StarDist**：Dice 0.8207 对 0.7762，IoU 0.7000 对 0.6399，Recall 0.8085 对 0.6876，Dice 在 38/40 张胜出。
2. **AJI 改善**：0.6348 对 0.6076，33/40 张胜出；但 **PQ 略低**：0.6169 对 0.6221，说明实例边界与分割质量尚未同步提升。
3. **8/8 器官平均 Dice 提升**；Lung 增益最大、Stomach 综合最佳、Kidney/Liver 实例级同向改善；Colon 和 Pancreatic 是主要风险器官。
4. **与 MoNuSeg 方向一致**：两数据集均表现为 Dice/IoU/Recall 提升、Precision 下降，SAM-AMG 均显著落后；PanNuke 增益更大，符合多器官异质性和更低 StarDist 召回带来的更大补漏空间。
5. 当前方法适合定位为 **StarDist 漏检增强器**，而非已全面替代 StarDist 的实例分割器；优势在召回和 AJI，短板在精确率、SQ 与 PQ。

### 9.2 后续改进建议

1. **增加候选精筛器**：利用 H/E 染色统计、核形态、面积、圆度、边界梯度与邻域关系，对 SAM 新增候选做二级分类，重点针对 Colon、Pancreatic 假阳性。
2. **改进实例后处理**：对新增 SAM 区域进行分水岭、连通域拆分、与 StarDist 实例的重叠约束和边界细化，直接优化 SQ 与 PQ。
3. **补做 MoNuSeg 实例级评测**：在相同 AJI/PQ 口径下重算 MoNuSeg，完成真正的双数据集实例级一致性验证。
4. **进行分层统计**：报告每器官 5 例的均值、标准差、最差样本与配对检验，并增加按类别、核密度和尺度分层的分析。
5. **扩大样本与外部验证**：增加 PanNuke fold 或其他多器官数据，验证当前阈值与后处理是否具有跨中心稳定性。

## 10. 产物索引

| 产物 | 路径 |
|---|---|
| 汇总 JSON | `D:\pathology-agent\outputs\pannuke\comparison\pannuke_summary.json` |
| 逐样本指标 CSV | `D:\pathology-agent\outputs\pannuke\comparison\pannuke_metrics.csv` |
| 补充统计 JSON | `D:\pathology-agent\outputs\pannuke\comparison\pannuke_extra_analysis.json` |
| 总体对比图 | `D:\pathology-agent\outputs\pannuke\comparison\pannuke_overall_comparison.png` |
| 八器官对比图 | `D:\pathology-agent\outputs\pannuke\comparison\pannuke_by_organ.png` |
| 八器官代表样本可视化 | `D:\pathology-agent\outputs\pannuke\comparison\visual_comparisons\` |
| StarDist 预测 | `D:\pathology-agent\outputs\pannuke\sota_stardist\` |
| SAM-AMG 预测 | `D:\pathology-agent\outputs\pannuke\sam_amg\` |
| Our SAM-Hybrid 预测 | `D:\pathology-agent\outputs\pannuke\sam_ours\` |

八器官代表样本对比图：`visual_comparisons\Breast_compare.png`、`Colon_compare.png`、`Kidney_compare.png`、`Liver_compare.png`、`Lung_compare.png`、`Pancreatic_compare.png`、`Prostate_compare.png`、`Stomach_compare.png`。

![总体三方法对比](pannuke_overall_comparison.png)

![八器官分器官对比](pannuke_by_organ.png)

