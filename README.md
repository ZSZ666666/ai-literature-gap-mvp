# 选题罗盘 · AI 文献缺口与选题工作台

面向研究生的本地文献分析 MVP：上传一批 PDF/DOCX/TXT，抽取带页码/段落的证据，聚类研究缺口，生成 9 字段选题卡，导出 Markdown/Word。

> **公网页面是静态交互原型（模拟数据），不是真实解析后端。**
> 交互原型：<https://zsz666666.github.io/ai-literature-gap-mvp/>
>
> **WorkBuddy 备用入口（服务端部署，GitHub 跨境访问不稳定时使用）**：<https://topic-compass-63830.app.workbuddy.host/?sharecode=I2FUCSDIK7>
>
> 真实 `mvp/` v0.4 需要本地运行 Python 服务；GitHub Pages 不能运行 Python 后端。

## 功能

- PDF / DOCX / TXT 本地解析，保留文献、页码、段落
- A/B/C 三类研究缺口：作者局限、方法/数据/样本空白、结论矛盾
- 缺口勾选/合并/删除/撤销；重生成覆盖确认
- 3–5 张选题卡，9 字段可编辑；导出 Markdown / Word
- 方向选填；10 篇示例一键跑通；本地数据不上传外部服务
- 自动化测试：API + 12 篇真实文本型 PDF + Headless Chrome UI

## 快速开始（真实 MVP）

要求：Python 3.9+；PyMuPDF、python-docx。

```bash
cd mvp
python3 -m pip install -r requirements.txt
python3 app.py
```

打开 <http://127.0.0.1:8000>。

- 方向可以留空；点“先看示例（推荐）”约 30 秒看到缺口和选题卡。
- 也可以上传自己的 10–30 篇文本型 PDF/Word，点“开始解析”→ 下一步自动生成缺口。
- 数据保存在 `mvp/data/`，不调用外部 API/LLM。

## 测试

```bash
python3 tests/run_tests.py
```

- 测试报告：`tests/report.md`
- 原始结果：`tests/results.json`
- 最近结果：**36 PASS / 0 FAIL / 3 BLOCKED**
  - BLOCKED：导师/同门选题卡 rubric、2–3 名同门新手可用性、Edge/Word/对比度兼容性

测试脚本会在临时目录启动隔离服务，不修改 `mvp/data/`。

## 项目文档

- [需求确认清单](01-需求确认清单.md)
- [产品形态说明书](02-产品形态说明书.md)
- [竞品分析报告](03-竞品分析报告.md)
- [PRD](04-PRD.md)
- [试用脚本](05-试用脚本.md)
- [开发计划](06-开发计划.md)
- [测试报告](tests/report.md)
- [版本记录](CHANGELOG.md)
- [决策台账](dialog.md)

## 目录

```text
mvp/            # 本地 MVP：app.py / engine.py / static/index.html / samples/
tests/          # run_tests.py 自动化测试 + report.md 测试报告
prototype.html  # 静态交互原型（GitHub Pages 公网页面）
index.html      # GitHub Pages 落地页
versions/       # 版本快照
```

## 数据与版权

- `mvp/data/` 是本地演示/测试数据，包含从公开论文中提取的文本与少量 PDF；版权归原作者，仅用于课程测试，不作商业使用。
- `AI就业文献PDF.zip`（154MB）不进 Git 仓库；Release 页面：<https://github.com/ZSZ666666/ai-literature-gap-mvp/releases/tag/v0.4>。154MB 附件需维护者在**本机终端**上传：`gh release upload v0.4 "AI就业文献PDF.zip"`；上传前 Release 暂无 zip 附件。
- 公开前已清除本机绝对路径；仓库中不含 API Key、`.env`、私钥等敏感信息。
- 本项目未附加开源许可证；如要复用代码，请先联系作者。

## 部署

- 公网静态原型（GitHub Pages）：<https://zsz666666.github.io/ai-literature-gap-mvp/>
- **WorkBuddy 备用入口（服务端部署）**：<https://topic-compass-63830.app.workbuddy.host/?sharecode=I2FUCSDIK7>
  - 用途：GitHub 仓库/Pages 因跨境网络访问不稳定时使用；部署在 WorkBuddy 服务端。
- GitHub 仓库：<https://github.com/ZSZ666666/ai-literature-gap-mvp>
- Release：<https://github.com/ZSZ666666/ai-literature-gap-mvp/releases/tag/v0.4>
- 说明：Pages 只托管静态原型；真实 `mvp/` 后端请本地运行。154MB zip 资产需本机执行上面的 `gh release upload`。

## 已知限制

- 确定性引擎，不是 LLM；缺口/选题文案偏模板化。
- 扫描版 PDF 无文字层会提示“无可分析正文”；旧版 `.doc` 不支持（请另存为 `.docx`/PDF）。
- Word 导出为兼容 HTML 的 `.doc`，Word/WPS 可打开，但排版简化。
- 单用户本地运行；没有账号、项目列表、云端持久化。
- 公网页面仅为静态原型；真实后端需本地 Python 环境或另行部署到支持 Python 的托管平台。
