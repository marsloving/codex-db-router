# 两份调研文档与当前实现的差距核对

核对日期：2026-10-28。核对代码为feature/db-router分支47d4fc6d39，正式对照实验代码为571aa9c461。此次只做文件与实现审查，没有新增模型调用，也没有修复下述功能。

## 核对依据及限制

依据为enterprise_database_query_plan_v2.md（技术方案，简称T）和codex_core_source_interface_research_v1.md（接口调研，简称I）的需求与设计条款，以及当前源码、测试脚本、报告与Git历史。不能用后来追加的“单题原型范围”作为删减原要求的依据。

用户原目录的两份MD已在实施中被同步更新，Git最早收录于ccb6846179，内容已经含实施审查修订。在本次已检查的位置没有找到用户最初交付、尚未修改的独立原件。因此本表是“现存可追溯需求条款对当前实现的核对”，不是经过原始文件哈希认证的逐字原件diff；不能保证列举了最初文本的每个细节变更。这一追溯缺口本身需要披露。

I§6.4明确允许第一阶段15题各开新线程先验证独立问题，T§9又要求多轮携带必要背景。两者可以按阶段实施；文档没有要求在代码里永久禁止第二轮。此前将独立线程评测直接解释成用户需求不含多轮，或反过来声称独立线程评测本身完全违背文档，都不准确。

## 12项主要差距

以下按功能或验收项归类，不表示12个都已经复现为运行故障。未实现、未验证与计量口径不同分别说明。

| 编号 | 文档要求或设计 | 当前实现 | 分类与影响 |
|---|---|---|---|
| D01 | T§4.1/§9、I§6.4：结合必要历史理解追问，按轮维护合适结构；独立线程只是第一阶段评测安排 | lib.rs:187–192明确拒绝同线程另一个turn；路由只拼当前user_input文本，无limited_history。首轮即使没有成功SQL，后轮也可被阻断 | 功能缺失且新增硬限制。真实连续使用受阻，已由交互日志复现 |
| D02 | I§6.3–6.4：resume、重启、压缩后重建目录和范围；处理中断及同轮新输入，不把进程内缓存当持久状态 | TurnCache/ThreadState只在内存，未实现专门的数据库恢复协议、旧Schema替换/去重和完整多轮中断验证 | 生命周期功能未补齐/未验收；不能保证恢复会话后结构与SQL允许范围一致 |
| D03 | T§4.5、I§6.2：提交前控制模型可用上下文预算；超预算明确处理 | 主要检查结构JSON字节上限。没有按当前模型剩余窗口扣除历史、系统/工具及输出/推理预留；context_upper_bound_tokens直接记字符串字节长度，并非精确Token | 预算实现不完整；60表通过不能证明更大目录或长会话可用 |
| D04 | T§4.1/§4.5：超过接口决策数/请求大小/Token限制时分批，记录额外请求与费用 | router::request限制1–128表，超过直接报错；请求体超过1MiB报错，没有分批合并策略，实验模式转完整结构回退 | 分批能力缺失；60表本次不触发，但不能推广为任意大目录支持 |
| D05 | T§9、I§11：快速模型端点可配置，为以后替换服务保留上层接口 | 配置虽有sqwish_base_url，RouterClient::new却要求它精确等于https://api.sqwish.ai；更换本地/自建端点不能直接工作 | 可替换性受限。这是代码目的地址白名单选择，不是已经完成的可插拔服务适配 |
| D06 | T§4.1、I§7：快速模型输入包括必要背景、数据库简介及表目录 | 实际context只有query和tables；表用途/别名/row_grain保留，但没有把库级简介、excludes等组成独立数据库目录，也没有历史背景 | 输入内容少于设计；跨库业务歧义与追问支持不足，历史部分同时见D01 |
| D07 | T§8、I§12.3/§12.6：记录主模型各次请求耗时，首Token如可得，并分清路由、本地处理与解释 | 已记录用量和响应完成时刻；未持久化每次实际发请求起点及逐请求TTFT/连接/排队分段。后来通过rollout重建的是边界区间，不能等同精确请求或纯推理时间 | 观测不完整；目前无法把网络等待、服务端处理与初始化继续精确拆开 |
| D08 | T§2/§5/§8、I§12.5：外传范围及去重信息量、扩展前后字段/规模、实际缓存设置与可得前缀指纹 | 有选表概率、表集合、结构字节、请求指纹及Token缓存统计，但没有完整的两服务外传去重指标报表、前后字段数专门汇总，也没有系统记录prompt_cache_key/缓存设置/主模型输入前缀指纹 | 评估指标只完成一部分。Sqwish请求指纹不能冒充主模型缓存前缀指纹 |
| D09 | I§12.6：端到端从用户问题被接受起，包含前置路由 | run_case.py从docker run前计时，直到容器退出；每题新容器、新CLI和新CODEX_HOME，把冷启动/初始化/退出一并算入主报告完整查询耗时 | 测量口径不同。独立新线程符合文档，但不必等于每题重启进程；已补做时间拆解，尚无常驻服务正式对照 |
| D10 | T§8/§11、I§6.4：15题开发集之外，新增未用于调参问题及多轮回归 | 正式实验只有明确口径后的同一15题，各组3次；无新增留出题、无多轮完整回归 | 验证缺失。90/90只证明当前开发集有效查询正确，不证明泛化或连续对话 |
| D11 | I§6.1及主调用链设计：共用上下文入口，但Standard和Lite两个请求路径仍需实测；所用入口和恢复也要验证 | 注册在共用app-server扩展入口，真实成功路径包含gpt-6.1-sol的Code Mode；未提供分别切换Standard/Lite的数据库集成验收矩阵，交互入口也晚于正式实验新增 | 验证缺失。复用上游代码不等于两种路径和TUI全功能均已验收 |
| D12 | T§8：先取得基线再确定验收阈值，随后正式比较；T§2为速度与成本收益验证目标 | 未找到正式对照前冻结的效果验收阈值。结果为Token下降62.8%，中位耗时增加7.7%，主模型订阅逐次金额未知 | 验收流程未补齐/收益未全部取得。不能宣称提速或总费用下降，也不能把缺账单本身说成违背文档 |

## 有变化，但不能一律当作功能缺陷

| 编号 | 实施中的变化 | 评价及边界 |
|---|---|---|
| A01 | I历史源码快照与实际开发基线不同；使用本机e18a20d6、Rust1.95.0 | 技术方案允许按实际源码核对，不是自动升级上游。需要明确历史行号/工具链不能照搬 |
| A02 | workspace包版本由0.0.0改成0.163.0-db-router.1，并提供codex-code-mode-host及经校验的V8 sandbox构建产物 | 为指定gpt-6.1-sol与Code Mode兼容性做的实现调整；主模型未换、主鉴权和请求协议未另建，但不能说工作区版本完全没改 |
| A03 | 示例base_url/model/api_key_env改为sqwish_base_url/sqwish_model/sqwish_api_key_env；拆分enabled与routing_enabled | 配置示例原本是拟定，拆分符合I§11对数据库能力与路由开关分离的要求。旧示例不能原样当有效配置用 |
| A04 | 元数据移除字段sample_values后再发给主模型 | 原字段设计列有示例，后续审查补充选择默认不外发；两组一致、字段定义与关系保留，但实际“完整结构”不是原JSON逐字全量 |
| A05 | 新增benchmark_eval.json，改写15题自然语言范围及输出列要求 | 属评估输入变更，不能把90/90当作原题原文成绩。原benchmark、参考SQL、required_tables、expected_columns/rows保留且未变；歧义试跑保留 |
| A06 | enabled实验模式仅暴露db_query/db_schema，阻止shell/MCP等业务工具；用固定限额、明确完整结构回退、专用DatabaseFragment和libsqlite3-sys FFI | 文档允许/要求的隔离及实现选择。不是把通用Codex所有功能都保留在数据库模式；PRAGMA/结构探测需改用db_schema，权限拒绝不等于数据库离线 |

补充：前置路由、一次60表Binary、严格P(yes)>0.8、从原始候选双向一层非递归扩展、完整字段和已知关系、共享只读执行器、显式回退、固定主模型及两组同构建对照，均与核心方案一致，不能误报为已经改成另一套架构。每题最多3次SQL、5秒执行、1000行/256KiB等是后续审查确定的工程初值，文档原本要求可配置有限预算，并非用户要求无限查询。

## 仍未完成的后续交付或管理事项

- 部署：T§3.7/§11提出独立部署镜像及服务器迁移。当前仅有开发镜像，运行时bind-mount两个二进制；没有制作包含程序的独立运行镜像，也没有服务器迁移验证。服务器目标本来注明后续，不能描述为本机查询已经失败，但不能宣布整份路线图完成。
- 生产：生产数据库驱动/方言、用户ACL、企业元数据外传策略、本地快速模型、Web/多用户接口原本就是未来范围，不列为本次偷偷删掉的已承诺功能。现有SQL范围控制不等于完整生产ACL。
- Git：独立分支、源码基线标签、小步提交和报告已存在；文档举例的db-query-baseline-v1、db-router-v1标签未建立。没有推送用户授权远端或完成异机备份；不应向上游官方origin擅自推送。两组实验代码仍可由已记录SHA追溯。
- 交互入口：interactive.py是在用户要求手动模拟场景之后新增，默认路由开启、独立配置及持久容器，使用--no-daemon启动Codex。它未修复D01/D02；“有交互界面”不等于“完成真实多轮用户场景”。用户当前反馈和日志已经证明进入后触发限制。
- 原文追溯：不应继续直接覆盖用户原件。此次审查另存报告，不再改写原目录那两份调研MD；应保留需求基线、实施差距与后续修订各自身份。

## 证据入口

- [技术方案](/home/marsloving/projects/codex-db-router/docs/db-router/enterprise_database_query_plan_v2.md)：§4.1、§4.5、§8、§9、§11。
- [接口调研](/home/marsloving/projects/codex-db-router/docs/db-router/codex_core_source_interface_research_v1.md)：§6.1–6.4、§11、§12.3–12.6。
- [线程限制与上下文](/home/marsloving/projects/codex-db-router/codex-rs/ext/db-router/src/lib.rs)：contribute、TurnState、TurnCache；schema_result/query_result。
- [路由及端点](/home/marsloving/projects/codex-db-router/codex-rs/ext/db-router/src/router.rs)：RouterClient::new、request、decide。
- [元数据装载](/home/marsloving/projects/codex-db-router/codex-rs/ext/db-router/src/metadata.rs)：load、render。
- [正式测试入口](/home/marsloving/projects/codex-db-router/db-router/dev/run_case.py)：docker run前开始计时与最终结果验证。
- [交互入口](/home/marsloving/projects/codex-db-router/db-router/dev/interactive.py)：独立配置、默认optimized及--no-daemon。
- [测试题变更说明](/home/marsloving/projects/codex-db-router/db-router/fixture/EVALUATION_NOTES.md)。
- [最终实验报告](/home/marsloving/projects/codex-db-router/docs/db-router/EXECUTION_REPORT.md)、[耗时分析](/home/marsloving/projects/codex-db-router/docs/db-router/TIMING_ANALYSIS.md)。

本核对纠正此前“原型已完成”容易被理解为“全部需求完成”的说法。当前完成的是单题路由查询核心及开发集对照；上述差距不因后来补写实施范围而消失。
