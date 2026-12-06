# 金融论文精读

面向实证金融论文的 Codex skill。从一篇论文生成带编号的中文 Obsidian Markdown 研读笔记，以及可以离线阅读、编辑并保存副本的中文 HTML 逻辑图。

## 使用

把本仓库克隆到 Codex 的个人 skills 目录（通常是 `~/.codex/skills`），随后开启新会话。渲染器使用 Python 3.10+ 标准库。

在 Codex 中传入论文 PDF，然后发出如下请求：

> 用 $finance-paper-reader 精读这篇论文。交付中文 Obsidian 笔记和可编辑 HTML 逻辑图，保留原刊表、列、式与页码定位。

笔记使用 paper-note CSS 类、原题、作者、日期、标签及链接属性。打开 HTML 后，先看总览，再按研究问题切换分图。点击证据位置可展开对应的依据。“编辑文字”进入编辑模式，“保存 HTML 副本”下载修改后的独立文件。编辑副本只影响该 HTML。需要同时更新两份交付物时，应修改共用证据记录并重新生成。

## 两篇试跑论文

| 类型 | 公共示例 | 检查重点 |
|---|---|---|
| 公司金融 | [原论文](https://doi.org/10.1093/rfs/hhaf048) · [笔记](examples/rendered/leaky-director.md) · [逻辑图](examples/rendered/leaky-director.html) · [证据记录](examples/leaky-director.json) | 竞争者网络密度与焦点企业自身连接，基准关联、内生性、泄露机制与适用边界 |
| 资产定价 | [原论文](https://doi.org/10.1016/j.jfineco.2013.10.005) · [笔记](examples/rendered/betting-against-beta.md) · [逻辑图](examples/rendered/betting-against-beta.html) · [证据记录](examples/betting-against-beta.json) | 组合如何构造、相对什么基准、月度 Alpha 与年化夏普、融资约束证据的边界 |

从 GitHub 下载逻辑图 HTML 到电脑后，在浏览器中打开。

从仓库根目录复现两组示例：

```sh
python scripts/render.py examples/leaky-director.json demo
python scripts/render.py examples/betting-against-beta.json demo
```

渲染器执行内容结构和证据编号检查。数值与论文解释由阅读者回到原文核验。示例为独立撰写的中文研读，引用论文定位。

代码与项目文档采用 [MIT 许可证](LICENSE)。
