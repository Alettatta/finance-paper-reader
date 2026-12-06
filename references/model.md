# 证据记录与输出规范

用 UTF-8 JSON 暂存这次阅读的共用内容。保留报告数值的单位和正负号。每份论文独立建一次记录。

| 字段 | 内容 |
|---|---|
| metadata | title 为原题。subtitle 为中文题名。authors 为有序作者列表。year 使用确认的完整日期或四位年份，未知可省略。tags 使用期刊等简短标签。url 为正文的稳定链接，无法确认时省略。 |
| sections | 按笔记逻辑排序。每项含 id、title、claim、evidence（证据 ID 列表）、notes（段落列表），可含 subsections（每项含 title、notes）。title 不写编号，由生成脚本统一编号。 |
| evidence | 每项含 id、loc、kind、statement。loc 写原刊页、章、表、面板、列、行或式。kind 简要说明证据角色。statement 同时出现在两种产物。可用 limit 写代理量、显著性、识别或适用范围的关键限定。 |
| overview | 按论证顺序排列，每项有 section 与交代为何要走向下一步的 transition。最后一项不带 transition。通常 5–8 步。 |
| details | 按实质性阅读问题分组，每组含 title 及 sections（章节 ID 列表）。每个章节进入一个分图。 |
| incomplete | 可选字符串列表。写明缺少的可核实材料及受影响的判断。当存在妨碍核心结论的缺口时标为部分研读。 |
| profile | 新记录使用 corporate-finance、asset-pricing 或 mixed。 |
| reading_checks | 新记录使用七项有序核验。每项含 step（1–7）、question、answer 与 evidence（证据 ID 列表）。问题须对应论文实际内容。 |
| visuals | 每项含 id、label、caption、file、credit。file 是证据记录目录内的 PNG/JPEG 相对路径。credit 写原文定位、来源及裁取或重绘。证据的 visuals 字段列出相关图表 ID。 |

新记录给每条 evidence 加 assessment，明确结论的证据强度。支持主张的现象、会限制主张的反向证据、表文不符等都可通过 assessment 标明。若 loc 提到图表但确实取不到图片，用 visual_gap 写明范围。逐条核对正文中讨论的全部图表，而非只依赖图表号检查。

总览可为每步补 map_label（短标题）与 band（opening、evidence、closing）。整份总览按三层顺序给 band。上层写研究问题与理论，中层呈现实证路径及关键图表，下层给结果、边界和结论。transition 说明下一检验为何必要。

ID 采用 ASCII 小写字母、数字及连字符，以字母开头。为核心事实、预测、数值和限制尽量提供原文定位。使用研究问题式标题。claim 应是可独立阅读的一句中文，并为总览所用。notes 适合记录额外解释或假设小例；在 HTML 中按纯文本显示。原文结论与限定直接写入 evidence，避免仅在一个视图里手动重复。现成例子见仓库 examples。

笔记保留固定 Obsidian 属性：cssclasses、title、authors、year、tags、链接。cssclasses 始终含 paper-note；authors 以单个逗号分隔的列表项呈现以匹配用户样例。正文自动生成一级编号 “1 …” 和二级编号 “3.2 …”。公式按 Obsidian Markdown 语法书写。章节随着论证调整。

用户指定的属性值优先用于自己的笔记。书目核验若发现在线发表日、卷期年份或用户个人归档日期不同，在正文区分这些日期。独立公开示例采用论文可核实的书目信息。

HTML 从总览进入按研究问题分组的分图，可点击证据引用回查论文位置。阅读控件不进入编辑状态；标题、说明、逻辑衔接和证据文字可编辑并保存为可重新打开的 HTML 副本。同一字段在多个位置出现时，编辑会同步当前 HTML 的副本。需要同时改两份产物时，修改共用记录并重新生成。

HTML 把照片嵌入单文件，点击缩略图放大。Markdown 使用相对链接，在 Obsidian 中把笔记连同同名 assets 文件夹一起复制。可在分图的证据项看到完整图表，概览仅选少数缩略图保持主线清楚。
