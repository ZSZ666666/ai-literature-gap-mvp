# 版本变更记录

> 上半部分是「当前版本对照表」，每次版本变更同步更新；下半部分是变更记录，只追加、旧记录不删改。

## 当前版本对照表

| 文件         | 当前版本 | 最后更新       | 上一版快照 |
| ---------- | ---- | ---------- | ----- |
| 01-需求确认清单.md | v0.1 | 2026-11-29 15:11 | — |
| 02-产品形态说明书.md | v0.1 | 2026-11-29 15:28 | — |
| 03-竞品分析报告.md | v0.1 | 2026-11-29 15:50 | — |
| 04-PRD.md | v0.3 | 2026-12-05 23:48 | versions/04-PRD_v0.2_1205.md |
| prototype.html | v0.1 | 2026-11-29 16:13 | — |
| 05-试用脚本.md | v0.3 | 2026-12-06 00:01 | versions/05-试用脚本_v0.2_1205.md |
| 06-开发计划.md | v0.1 | 2026-11-29 16:25 | — |
| mvp/ | v0.4 | 2026-12-06 00:01 | versions/app_v0.3_1205.py；versions/engine_v0.3_final_1205.py；versions/index_v0.3_1205.html；versions/VERSION_v0.3_1205；新增示例快照 versions/sample_05..10_v0.4_1205.txt |
| tests/run_tests.py | v0.2 | 2026-12-06 00:01 | versions/run_tests_v0.1_1205.py |
| tests/report.md | v0.2 | 2026-12-06 00:01 | versions/report_v0.1_1205.md |
| README.md | v0.1 | 2026-12-06 09:02 | — |
| index.html | v0.1 | 2026-12-06 09:02 | — |
| .gitignore | v0.1 | 2026-12-06 09:02 | — |
| .nojekyll | v0.1 | 2026-12-06 09:02 | — |

## 变更记录格式

## v<号> — YYYY-MM-DD HH:MM

- 变更文件：
- 变更原因：
- 对应 dialog.md 记录：
- 回滚方法：从 versions/ 复制 <文件名>*v<上一版本号>*<MMDD> 回项目根，去掉版本与日期后缀

## 记录区

（新记录追加在下方）  

## v0.1 — 2026-11-29 15:11

- 变更文件：01-需求确认清单.md
- 变更原因：完成 3 轮需求访谈，形成首版需求确认清单
- 对应 dialog.md 记录：2026-11-29 15:10 需求确认（第 3 轮）
- 回滚方法：首版，无上一版快照；后续修改前先将 v0.1 复制到 `versions/01-需求确认清单_v0.1_1129.md`

## v0.1（02-产品形态说明书.md）— 2026-11-29 15:28

- 变更文件：02-产品形态说明书.md
- 变更原因：用户选定「引导式证据工作台」形态，形成首版产品形态说明书
- 对应 dialog.md 记录：2026-11-29 15:27 产品形态选定
- 回滚方法：首版，无上一版快照；后续修改前先将 v0.1 复制到 `versions/02-产品形态说明书_v0.1_1129.md`

## v0.1（03-竞品分析报告.md）— 2026-11-29 15:50

- 变更文件：03-竞品分析报告.md
- 变更原因：完成竞品检索、能力矩阵、定位图与机会分析，形成首版竞品分析报告
- 对应 dialog.md 记录：2026-11-29 15:50 竞品分析完成
- 回滚方法：首版，无上一版快照；后续修改前先将 v0.1 复制到 `versions/03-竞品分析报告_v0.1_1129.md`

## v0.1（04-PRD.md）— 2026-11-29 15:55

- 变更文件：04-PRD.md
- 变更原因：首版 PRD（评审稿）
- 对应 dialog.md 记录：2026-11-29 15:54 PRD 阶段启动
- 回滚方法：v0.1 已快照到 `versions/04-PRD_v0.1_1129.md`

## v0.2（04-PRD.md）— 2026-11-29 16:03

- 变更文件：04-PRD.md
- 变更原因：按独立评审 8 P0/19 P1/7 P2 修订；处理全部【待确认】；MVP-A/MVP-B 范围基线；证据锚点/测试集/页面/数据/验收/风险等修订
- 对应 dialog.md 记录：2026-11-29 16:03 PRD 独立评审完成
- 回滚方法：从 `versions/` 复制 `04-PRD_v0.1_1129.md` 回项目根并改名为 `04-PRD.md`

## v0.1（prototype.html）— 2026-11-29 16:13

- 变更文件：prototype.html
- 变更原因：按 04-PRD v0.2 的 MVP-A 范围制作交互原型（模拟数据、文件只列清单、主流程可体验、无死按钮）
- 对应 dialog.md 记录：2026-11-29 16:03 原型/试用阶段启动
- 回滚方法：首版，无上一版快照；后续修改前先将 v0.1 复制到 `versions/prototype_v0.1_1129.html`

## v0.1（05-试用脚本.md）— 2026-11-29 16:13

- 变更文件：05-试用脚本.md
- 变更原因：为原型试用编写日常任务、观察点、访谈问题与问题记录表
- 对应 dialog.md 记录：2026-11-29 16:03 原型/试用阶段启动
- 回滚方法：首版，无上一版快照；后续修改前先将 v0.1 复制到 `versions/05-试用脚本_v0.1_1129.md`

## v0.1（06-开发计划.md）— 2026-11-29 16:25

- 变更文件：06-开发计划.md
- 变更原因：为 MVP 开发编制范围/架构/里程碑/三权分立/验收口径
- 对应 dialog.md 记录：2026-11-29 16:22 MVP 开发阶段启动
- 回滚方法：首版，无上一版快照；后续修改前先将 v0.1 复制到 `versions/06-开发计划_v0.1_1129.md`

## v0.1（mvp/）— 2026-11-29 16:44

- 变更文件：mvp/（app.py、engine.py、static/index.html、samples/、VERSION、requirements.txt）
- 变更原因：实现本地 MVP：PDF/DOCX/TXT → 证据 → 缺口 → 选题卡 → 导出；主会话降级实现（独立 Dev agent 被会话安全校验拦截）
- 对应 dialog.md 记录：2026-11-29 16:44 Dev agent 阻断 / MVP 实现
- 回滚方法：首版，无上一版快照；后续修改前先将 v0.1 复制到 `versions/mvp_v0.1_1129/`

## v0.2（mvp/）— 2026-12-05 23:05

- 变更文件：mvp/engine.py、mvp/app.py、mvp/static/index.html、mvp/VERSION
- 变更原因：修复 2026-12-05 核查清单第 1–5 条：①短句被误判为章节标题并整句丢弃（证据丢失）；②缺口标题/关键词破碎；③缺口重生成无覆盖确认且清空选题卡；④缺口删除/合并无撤销；⑤文件列表无移除/清空。附带同步解析后客户端旧缺口/旧卡状态
- 对应 dialog.md 记录：2026-12-05 22:54 用户要求先修 1–5；2026-12-05 23:05 修复完成/Dev 自测
- 回滚方法：从 versions/ 复制 `app_v0.1_1205.py` 回 `mvp/app.py`、`engine_v0.1_1205.py` 回 `mvp/engine.py`、`index_v0.1_1205.html` 回 `mvp/static/index.html`、`VERSION_v0.1_1205` 回 `mvp/VERSION`

## v0.3（mvp/）— 2026-12-05 23:33

- 变更文件：mvp/app.py、mvp/engine.py、mvp/static/index.html、mvp/VERSION
- 变更原因：按用户 2026-12-05 23:19 的范围变更，方向改为选填并优化首次使用体验：①前后端取消方向必填拦截；②第 1 步只保留方向，学科/语言/文献类型收进“更多设置”；③“先看示例”一键跑完创建→示例→解析→缺口→选题卡，直接落到第 4 步；④第 2 步“下一步”自动生成缺口并进入第 3 步；⑤未完成步骤禁用而非弹 toast；⑥“重新开始”加确认；⑦去掉顶栏 blur 与平滑滚动；⑧卡片保存提示改为“导出会自动保存”；⑨Dev 自测发现并修正缺口标题回退时使用带文件 ID 的存储名（改用原文件名，并清理年份/断词）
- 对应 dialog.md 记录：2026-12-05 23:19 用户输入/范围变更；2026-12-05 23:33 实现/Dev 自测
- 回滚方法：从 versions/ 复制 `app_v0.2_1205.py` 回 `mvp/app.py`、`engine_v0.2_1205.py` 回 `mvp/engine.py`、`index_v0.2_1205.html` 回 `mvp/static/index.html`、`VERSION_v0.2_1205` 回 `mvp/VERSION`；`versions/engine_v0.3_1205.py` 为 v0.3 开发中（标题修正前）中间快照，仅用于追溯，不是上一版

## v0.3（04-PRD.md）— 2026-12-05 23:48

- 变更文件：04-PRD.md
- 变更原因：按用户 2026-12-05 23:48 要求同步 mvp v0.3：①方向改选填、留空不阻断；②第 1 步字段收进“更多设置”、示例一键跑通；③第 2 步“下一步”自动生成缺口；④未完成步骤置灰；⑤QA-01 改为“留空可创建”、QA-05 增加一键跑通；⑥版本头/§0.1/§11.1/§17 同步。不修改缺口/证据/导出的质量门槛
- 对应 dialog.md 记录：2026-12-05 23:48 用户要求同步 PRD；2026-12-05 23:48 PRD 同步范围确认
- 回滚方法：从 `versions/` 复制 `04-PRD_v0.2_1205.md` 回项目根并改名为 `04-PRD.md`

## v0.2（05-试用脚本.md）— 2026-12-05 23:54

- 变更文件：05-试用脚本.md
- 变更原因：同步 mvp v0.3 首用流程：启动改为 `mvp/` 本地服务；任务改为示例一键/自己的文献两条路径；观察方向选填、自动缺口、步骤置灰、撤销/移除、重新开始确认；访谈与问题表补充新交互；标注示例 4 篇 vs PRD 10–30 为已知差距
- 对应 dialog.md 记录：2026-12-05 23:54 测试授权/范围确认
- 回滚方法：从 `versions/` 复制 `05-试用脚本_v0.1_1205.md` 回项目根并改名为 `05-试用脚本.md`

## v0.1（tests/run_tests.py）— 2026-12-05 23:56

- 变更文件：tests/run_tests.py（新增）
- 变更原因：新增自动化测试：隔离服务、15 篇 PDF 抽取与文本型筛选、API/证据/缺口/选题卡/导出/异常、Headless Chrome 首用/自动缺口/撤销/重生成/预览；结果写 `tests/results.json`
- 对应 dialog.md 记录：2026-12-05 23:54 测试授权/范围确认；2026-12-05 23:56 自动化测试执行
- 回滚方法：首版，删除 `tests/run_tests.py` 即可回滚（不涉及产品代码）

## v0.1（tests/report.md）— 2026-12-05 23:57

- 变更文件：tests/report.md
- 变更原因：基于 `tests/run_tests.py` 结果填写首份测试报告：35 PASS / 1 FAIL / 3 BLOCKED；FAIL 为 QA-05 示例仅 4 篇（PRD 10–30）；报告标注“主会话代 Test，非独立 Test”，Accept 未做
- 对应 dialog.md 记录：2026-12-05 23:54 测试授权/范围确认；2026-12-05 23:57 测试执行/报告
- 回滚方法：从 `versions/` 复制 `report_v0.0_1205.md` 回 `tests/report.md`（恢复空模板）

## v0.4（mvp/）— 2026-12-06 00:01

- 变更文件：mvp/samples/ 新增 `sample_05_service_tasks.txt`、`sample_06_platform_labor.txt`、`sample_07_sme_adoption.txt`、`sample_08_skill_match.txt`、`sample_09_gender_ai.txt`、`sample_10_region_ai.txt`；mvp/static/index.html（示例 4→10 文案）；mvp/app.py、mvp/engine.py、mvp/VERSION（版本 v0.4）
- 变更原因：测试报告 FAIL-01（QA-05 示例仅 4 篇，PRD 要求 10–30）；补足到 10 篇并回归，QA-05 通过；自动化结果 36 PASS / 0 FAIL / 3 BLOCKED
- 对应 dialog.md 记录：2026-12-06 00:01 QA-05 修复/回归
- 回滚方法：从 versions/ 复制 `app_v0.3_1205.py` 回 `mvp/app.py`、`engine_v0.3_final_1205.py` 回 `mvp/engine.py`、`index_v0.3_1205.html` 回 `mvp/static/index.html`、`VERSION_v0.3_1205` 回 `mvp/VERSION`；移除 v0.4 新增的 sample_05..10（快照在 `versions/sample_*_v0.4_1205.txt`，需要保留时可复制回）

## v0.3（05-试用脚本.md）— 2026-12-06 00:01

- 变更文件：05-试用脚本.md
- 变更原因：示例补足到 10 篇后同步：产品版本改为 mvp v0.4；健康检查/示例数量说明改为 10 篇；版本迭代说明改为当前 v0.4
- 对应 dialog.md 记录：2026-12-06 00:01 QA-05 修复/回归
- 回滚方法：从 versions/ 复制 `05-试用脚本_v0.2_1205.md` 回项目根并改名为 `05-试用脚本.md`

## v0.2（tests/run_tests.py）— 2026-12-06 00:01

- 变更文件：tests/run_tests.py
- 变更原因：适配 v0.4：健康检查/导出/目标版本改 v0.4；示例解析断言 4→10；UI 示例解析等待“成功 10”
- 对应 dialog.md 记录：2026-12-06 00:01 QA-05 修复/回归
- 回滚方法：从 versions/ 复制 `run_tests_v0.1_1205.py` 回 `tests/run_tests.py`

## v0.2（tests/report.md）— 2026-12-06 00:01

- 变更文件：tests/report.md
- 变更原因：基于 v0.4 回归结果更新：36 PASS / 0 FAIL / 3 BLOCKED；QA-05 改为 PASS（示例 10 篇）；结论改为“自动化项全部通过，3 项 BLOCKED 需补测/人工验收”；仍未做 Accept
- 对应 dialog.md 记录：2026-12-06 00:01 QA-05 修复/回归
- 回滚方法：从 versions/ 复制 `report_v0.1_1205.md` 回 `tests/report.md`

## v0.1（GitHub Pages 部署包）— 2026-12-06 09:02

- 变更文件：README.md、index.html、.gitignore、.nojekyll；mvp/data/ 脱敏；CHANGELOG/dialog 部署记录
- 变更原因：按用户选择，公开 GitHub 仓库 + GitHub Pages 静态原型；zip 154MB 放 Release；全部课程文档公开；真实 v0.4 后端不公网运行（Pages 不能跑 Python）
- 仓库：<https://github.com/ZSZ666666/ai-literature-gap-mvp>（public，远程 main `0b81d03c8cd7c97c0e58a6a761b8351254678af5`）
- 页面：<https://zsz666666.github.io/ai-literature-gap-mvp/>（Pages API status=built）
- Release：<https://github.com/ZSZ666666/ai-literature-gap-mvp/releases/tag/v0.4>；154MB zip 资产需本机执行 `gh release upload v0.4 "AI就业文献PDF.zip"`（沙箱代理阻断 uploads.github.com）
- 备注：`git push` 在本会话被代理 408/502 阻断，改用 GitHub Git Data API 上传；本地 git commit `fb7e14d` 与远程 main 未对齐，远程为准；`mvp/data` 已脱敏（无 `/Users/`、无 API Key/.env/私钥）；公开仓库含真实论文数据，版权归原作者
- 回滚方法：GitHub 删除仓库/关闭 Pages；本地删除 README.md、index.html、.gitignore、.nojekyll；mvp/data 脱敏不可逆（原始绝对路径前缀为项目根目录，已从公开文件清除）

## v0.1（公开仓库脱敏修正）— 2026-12-06 09:35

- 变更文件：CHANGELOG.md、dialog.md
- 变更原因：发现部署记录的回滚说明含本机绝对路径；已替换为“项目根目录（已脱敏）”。为清除公开历史中的该路径，远程 main 重建为单根提交 `b0e0473688b1fd4165f2ee95bf6385edb68eb0a8`，旧提交不可达；Pages 重建 built
- 对应 dialog.md 记录：2026-12-06 09:35 公开仓库脱敏修正
- 回滚方法：保留当前根提交；如需回退部署，删除仓库/关闭 Pages；本机路径不再出现在公开文件
