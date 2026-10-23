# Codex 核心源码与接口调研分析

版本：V1修订版｜调研日期：2026-10-22｜缓存与部署关系同步：2026-10-23｜性质：只读源码调研与实施建议

依据：《基于 Codex 的企业数据库查询优化技术方案 V2》（2026-10-23修订：WSL开发用CLI修改独立源码，Docker编译运行改造版CLI，Docker操作能力先验证）。本报告与方案分开：方案定义目标和规则，本报告说明源码事实、接口契约、建议改动位置及未验证事项。

## 1. 结论先行

本项目由WSL中已安装的Codex CLI充当开发助手，修改另一份独立源码；改造版CLI在Docker内编译和运行。可以保留被改造项目的主模型调用、鉴权机制、执行循环、工具调度和响应处理，仅新增数据库上下文扩展、Sqwish客户端及数据库查询工具。当前官方源码已经提供主模型请求前的异步上下文扩展点，优先使用 `TurnInputContributor`，不需要为选表分别改写Standard/Lite请求序列化。

建议第一版新增一个Rust扩展模块，提供三类能力：前置选表和上下文注入、共用SQL执行工具、必要时按指定表补充结构。业务主流程仍是“先自动选表，后调用Codex主模型”，补结构工具不承担初次路由。

Sqwish正式OpenAPI确认 `/v1/decide` 的决策数组在契约层为1–128项；本测试集60张表不超过该上限。模型自身可能允许更少，Token和账户限制仍另行检查，不能只看128就保证请求成功。

当前旧版讨论中的 `core/src/codex.rs` 已不存在，执行循环位于 `core/src/session/turn.rs`。所有结论绑定下列提交，不能直接套用到用户尚未提供的本地版本。

## 2. 调研基线、范围和证据等级

| 项目 | 本次实际情况 |
|---|---|
| 官方仓库 | https://github.com/openai/codex |
| 调研提交 | `61f34c35af77777db4d77d0ea2aeb8547a6b4523` |
| 提交时间 | 2026-10-22T10:38:19Z；北京时间2026-10-22 18:38:19 |
| 获取方式 | 官方仓库浅克隆，已核对HEAD，工作树干净 |
| 用户开发仓库 | 未提供；本次副本只是调研快照，不是用户实际部署版本 |
| 已读方案 | V2的2026-10-23部署修订版；历史与本次同步版本的SHA-256见附录 |
| 测试集 | 三库、60表、526字段、1,950行；沿用已生成数据 |
| 本次未做 | 不改Codex源码，不创建项目功能分支，不编译Rust，不调用付费模型，不执行主模型端到端测试 |

证据标记：

- **源码已核实**：直接阅读固定提交的实现，可通过末尾C系列链接复核。
- **接口已核实**：直接阅读Sqwish官方文档和下载的OpenAPI。
- **设计建议**：为本项目提出的模块和接口，尚不存在于原版Codex。
- **待联调**：需要构建、实际凭证、用户环境或模型返回验证。

这里的克隆只是只读调研行为。项目原始基线标签、开发分支、构建记录和远程备份仍应在用户实际仓库建立，不能把本次克隆当作已经完成项目Git流程。

### 2.1 开发助手与被测程序：系统位置和边界

| 部分 | 运行位置 | 作用 |
|---|---|---|
| 开发用Codex CLI | WSL，用户已有安装 | 修改源码、运行Git、发出docker命令并读取编译与测试结果 |
| 被改造项目源码 | WSL独立Git目录 | 保存Codex开源副本、方案和测试；不覆盖开发助手安装文件 |
| 开发测试容器 | Docker管理的Linux环境 | 提供与源码版本匹配的Rust工具链、编译、运行改造版CLI |
| 改造版Codex CLI | 容器内明确的构建产物 | 被测程序，包含本报告建议的路由扩展及SQL工具 |
| 元数据、SQLite和报告 | WSL持久目录，挂载至容器 | 数据运行时只读；报告目录允许容器写入并供WSL读取 |
| 模型服务 | 外部云服务 | 开发助手和被测程序分别调用自己的模型链路；被测路由另调用Sqwish |

“改造Codex”指开发助手修改另一份源码，不是运行中的CLI改写自身二进制。Docker引擎具体使用Docker Desktop集成还是WSL内独立Engine仍待核实，不假设引擎必须位于用户WSL发行版中。

```mermaid
flowchart TD
  subgraph W["WSL"]
    A["开发用Codex CLI"]
    P["独立Git源码与持久文件"]
    A -->|"修改、提交"| P
  end
  A -->|"docker exec：命令、输出、退出码"| B
  subgraph D["Docker开发测试容器"]
    B["编译和验证命令"]
    C["改造版Codex CLI及扩展"]
    B --> C
  end
  P -->|"bind mount"| D
  C --> S["Sqwish API"]
  C --> O["Codex主模型服务"]
```

此处表示计划关系，尚未在用户电脑执行。开发用CLI的模型费用和Token不计入被测查询实验；容器内改造版CLI的主模型、Sqwish和重试用量才进入两组对照。

### 2.2 实施前置条件：先确认能进入容器执行并读取结果

必须由WSL开发用CLI自己的命令执行能力完成检查，而不只是用户在普通终端里执行成功。验证它能连接引擎、列容器、在确认的测试容器里执行命令，并获得标准输出、错误与退出码。

```bash
# CONTAINER_NAME需替换为已确认且支持sh的Linux测试容器名。
docker version
docker ps
docker exec CONTAINER_NAME sh -lc 'printf "CODEX_DOCKER_OK\n"; uname -s; pwd'
# 预期返回退出码7，确认开发助手能识别非零结果。
docker exec CONTAINER_NAME sh -lc 'exit 7'
```

这些是待执行步骤，不是已成功的测试记录。首次检查不修改已有容器文件，不停止或重建业务容器。没有合适容器时先准备专用开发测试容器；连接或权限失败时优先检查实际Docker配置、执行策略和错误，不能通过改项目代码解决引擎连接问题。

随后验证bind mount：在专用WSL测试目录创建唯一标记，容器读取；容器将结果写回专用报告目录，开发用CLI能读取；结束只清理本次测试文件。源码目录可读写挂载，SQLite及元数据运行时只读，输出目录单独可写。开发用CLI不需要容器内再次安装开发助手，也不需要把宿主Docker socket挂入被测容器。

### 2.3 容器内构建与可验证闭环

建议映射WSL项目目录到容器 `/workspace/codex`。挂载后源码修改立即可见，但已经运行的改造版CLI不会自动更新；需要重新编译并停止旧的被测进程，再运行新的构建产物。Dockerfile只COPY源码无法实时同步，适合固定部署镜像，不替代开发阶段挂载。

Rust工具链读取项目 `rust-toolchain.toml`，本次固定源码为1.99.1（C33）。以下示例仅在开发容器已准备好后执行，未在用户电脑运行：

```bash
docker exec -w /workspace/codex/codex-rs CONTAINER_NAME cargo build -p codex-cli
docker exec -w /workspace/codex/codex-rs CONTAINER_NAME cargo run -p codex-cli --bin codex -- --version
```

工具链、编译依赖、缓存和目录所有权需在容器内配置；运行需明确二进制或cargo目标，不能只调用不确定来源的codex。记录源码SHA、未提交改动、构建标记和运行路径，以确认实际验证的是修改后的代码。

执行闭环：WSL开发助手改文件 → docker exec容器构建/测试 → 采集输出与退出码 → 结果写入持久报告 → 助手分析并修正 → 小步Git提交。长时间命令还需支持继续读取输出、判断完成与清理本次被测进程；自动化实验优先使用codex exec等非交互入口，不依赖只观看TUI。

容器中的Codex鉴权与Sqwish配置单独验证。开发助手可访问主模型不表示容器内被测程序也可访问；不要复制密钥进镜像或把整个开发助手配置可写共享给被测程序。Windows、WSL与容器的代理及出站访问分别确认。

本地验证通过后，再将固定提交的构建产物制作成服务器部署镜像；服务器无需WSL和开发助手，挂载持久数据、配置和日志，先通过SSH使用。源码接口设计不因迁移改变，路径、凭证和网络配置随环境调整。

## 3. 与技术方案一致的固定规则

1. 快速模型暂用Sqwish云端API，主模型继续走Codex现有访问方式。
2. 每张表一个Binary判断，同一请求共享问题和目录。
3. 初选严格读取 `probabilities["yes"] > 0.8`；0.8本身不入选，不使用p_top替代。
4. 从原始候选表出发，双向加入直接关联的一层表，不递归，不搜索最短路径。
5. 这些表的完整字段和已知关联交给主模型；初版不另设字段筛选模型。
6. 先接入Codex；仅两组对照，用同一项目提交和同一工具，通过路由开关切换。
7. WSL开发用CLI负责修改独立源码，Docker内编译运行改造版CLI；先验证开发助手操作Docker，再开始项目功能改造。
8. 本报告中的扩展模块、db_router配置和数据库工具名均为拟新增内容，不是原版已有功能。

## 4. 主调用链：用户问题如何到达主模型

以下为本提交已核实的关键路径，省略与数据库无关的模块：

| 顺序 | 文件与符号 | 已核实行为 | 对项目的意义 |
|---|---|---|---|
| 1 | `exec/src/lib.rs`：`run_main`、`InProcessAppServerClient::start` | codex exec启动进程内app-server，通过线程和回合请求工作 | 在app-server注册扩展可覆盖该执行入口，不应只改TUI |
| 2 | `app-server/src/request_processors/turn_processor.rs`：`turn_start` / `turn_start_inner` | 接收并处理回合开始请求 | 属于输入入口，不建议在这里直接塞进数据库业务逻辑 |
| 3 | `core/src/session/handlers.rs`：`submission_loop` | 将 `Op::TurnInput` 交给 `turn_input::handle` | 核查输入是否进入统一Core路径 |
| 4 | `core/src/session/turn.rs`：`run_turn` | 准备回合环境、工具、输入、上下文，并循环处理主模型与工具输出 | 是数据库上下文必须赶在其正常生成请求前准备好的位置 |
| 5 | 同文件：`build_skills_and_plugins` → `build_extension_turn_input_items` | 依次await已注册的TurnInputContributor，收集上下文片段 | 已有的异步前置路由接入点 |
| 6 | 同文件：`run_sampling_request` → `build_prompt` | 从历史构造输入，加入工具定义和指令，创建Prompt；内部有重试循环 | 不在这个重试循环内重复收费选表 |
| 7 | `core/src/client.rs`：`ModelClientSession::stream` | 发起正常模型请求，使用现有提供商与传输 | 保留原有主模型鉴权与连接管理 |
| 8 | 同文件：`build_responses_request` | 根据use_responses_lite组织标准/Lite请求内容 | 在上游准备数据库上下文，两个分支均可复用 |
| 9 | `core/src/tools/router.rs`、`tools/spec_plan.rs` | 模型工具调用映射到已注册可执行工具 | SQL查询工具接这里，结果回到原有执行循环 |

证据：C01–C06、C10–C14。

重要时间边界：`run_turn` 在输入扩展之前可能执行自动压缩，而压缩自身也可能调用模型。因此“前置路由”准确地指在当前业务问题的正常生成请求之前，不表示在整个进程中任何模型调用之前。也不要让数据库路由自动作用于压缩、内部审查和后台任务。

## 5. 优先接入点：TurnInputContributor

### 5.1 为什么适合本项目

源码接口 `TurnInputContributor::contribute` 接收：

| 输入 | 可用信息或用途 |
|---|---|
| `TurnInputContext` | 当前turn_id、user_input、环境列表、step_store |
| `session_store` | 会话级共享服务或缓存 |
| `thread_store` | 线程级状态，例如路由配置、元数据版本、必要历史摘要 |
| `turn_store` | 本轮选表结果、错误状态、实际调用记录与幂等缓存 |
| `ExtensionMetrics`（可选） | 扩展可用指标接口；Sqwish专属指标仍需自己定义 |
| 返回值 | 异步返回上下文片段列表，由Core转换为ResponseItem |

Core在 `build_extension_turn_input_items` 中await该接口，并在后续 `run_turn` 中将片段写入对话，再进入正常采样。主模型无需先决定调用选表工具，就能收到结构，符合用户确定的前置路由方式。证据：C04–C08。

建议扩展实现流程：

```text
加载配置与元数据 → 判断是否为本项目数据库任务
→ 路由关闭：生成完整Schema上下文
→ 路由开启：组装Binary决策 → 请求Sqwish → 校验响应 → 严格阈值筛选
→ 从原始候选集合双向扩一层 → 生成表字段和关联上下文
→ 缓存本轮结果、记录日志 → 返回片段 → Core继续主模型调用
```

本轮API失败或空选表，不要直接返回空片段后假装路由成功。该trait返回片段而非业务Result，扩展内部必须先形成 `RouteOutcome`（成功、回退、澄清或错误），再决定返回何种可见内容并记录状态。这个行为需要新增实现。

### 5.2 注册位置与改动范围

主要注册点为 `app-server/src/extensions.rs::thread_extensions`，这里已集中安装skills、notes、MCP等扩展。新增 `codex_db_router::install(...)` 可参照现有扩展的注册方式。

`ExtensionRegistryBuilder::turn_input_contributor` 注册上下文能力，`tool_contributor` 注册SQL工具，线程生命周期和配置回调初始化共享状态。它是编译进Rust宿主的扩展，不是安装一个Python包就自动获得的CLI插件。证据：C07–C09、C15、C30–C32。

`cli/src/main.rs` 的debug prompt命令自己构建另一份扩展注册表，源码注释明确它绕开app-server。如果要用该命令验收数据库上下文，需同步注册本扩展，或明确它暂不支持本项目；只改这里反而不会覆盖真实exec链路。证据：C01、C16。

### 5.3 当前版本缺少此接口时怎么办

用户实际分支若较旧、没有上述扩展API，需对照其版本在run_turn的输入准备阶段新增一次调用，然后将结构以受控ResponseItem加入Prompt输入。不能按本报告的行号硬改。此为兼容备选，不是第二条并行开发路线；先比较用户提交再确定。

## 6. 上下文注入、保留与多轮问题

### 6.1 数据库Schema应进入输入内容

`Prompt` 的 `input` 保存对话内容；`tools`保存工具参数定义。这两者不是一回事。数据库表结构放入上下文片段，不应把60张表都变成独立SQL工具来达到相同目的。证据：C10。

`build_prompt` 取当前输入及工具可见定义；`build_responses_request` 统一接收Prompt，再区分标准请求的tools字段和Lite的AdditionalTools项。因此没有必要为数据库筛选分别维护Standard与Lite两份逻辑；仍需测试两种请求实际均含所需结构。证据：C11–C12。

### 6.2 已发现的截断陷阱

`context-fragments/src/additional_context.rs` 中通用AdditionalContext片段会按 `MAX_ADDITIONAL_CONTEXT_VALUE_TOKENS = 1_000` 截断内容。直接把完整Schema塞进该片段会损失结构，也可能让完整Schema组名不副实。

建议新增专用 `DatabaseSchemaFragment`，实现 `ContextualUserFragment` 并提供明确的大小检查、内容分类和标记；超预算明确失败、分段或请求补充，不静默截掉JSON中间内容。该trait允许生产者提供精确内容，但大小边界需生产者自行负责。证据：C17–C18。

### 6.3 后续工具调用与重试

输入扩展返回的片段会通过 `record_conversation_items` 写入历史，随正常后续请求继续使用。不要在每次SQL执行后或每次HTTP/WS重试时再向Sqwish发相同选表请求。使用本轮输入指纹和元数据版本标识结果，对同一输入去重；有新的用户补充或新的元数据时才重新判断。证据：C04、C13、C19。

`turn_store/thread_store` 是进程内扩展状态，不等于可恢复的持久化数据库。resume、进程重启和压缩后的恢复需要另外实现。恢复时重新装载目录与上下文，不假设内存缓存仍在。证据：C20。

### 6.4 多轮追问不能宣称已经解决

`TurnInputContext` 直接提供本次输入，没有整个对话历史字段。要支持“那华南地区呢”这样的追问，扩展需在thread_store维护必要历史背景，或在Core以受控方式补充上下文；不能把完整对话全部外发给快速模型。还要处理同轮插入的新输入和中断。

当前输入扩展注入内容会留在历史里，不能自然实现“替换本轮Schema并删除旧Schema”。若每轮都附加完整内容，将累积上下文。第一阶段15题各开新线程，先验证独立问题；多轮去重、增量或请求级替换单独验收。这个安排不改变两组对照数量。

## 7. Sqwish API契约：本次已核实

正式契约来源：https://docs.sqwish.ai/openapi.json ，下载SHA-256见附录；info.version为0.1.0。没有调用付费推理。

| 项目 | 接口已核实结论 |
|---|---|
| 路径 | `POST https://api.sqwish.ai/v1/decide` |
| 鉴权 | Bearer Sqwish API key；与Codex主模型凭证分开 |
| 模型 | 明确请求kettei-core，记录实际model和fallback |
| context | 可为字符串、对象或数组，适合问题及表目录 |
| decisions | 数组，契约1–128个；选定模型可能有更小上限 |
| 每项必填 | id、question；本项目还显式指定kind=binary与yes/no说明 |
| id | 字符串长度1–128；本项目采用稳定table_001映射 |
| 返回定位 | `decisions[decision_id].probabilities.yes` |
| usage | 包含input_tokens、decisions和tokenizer信息，按返回契约保存 |
| charge | 返回时按其原始精确金额格式保存，不能把USD小数字符串当整数分 |
| 幂等 | 相同请求体重试使用相同Idempotency-Key；已成功响应保留24小时用于重放 |
| fallback | 请求none可避免静默切模型；该字段在正式契约中存在 |

另据官方API行为说明：JSON请求体上限1 MiB，超过65,536计费输入Token会被预先拒绝；格式化后模型仍可能因自身窗口拒绝。模型和账户实时限制要在接入时读取或实测，不能由本次静态调研保证。

本次以实际60张表生成批量请求，紧凑UTF-8 JSON为 **29,722字节**，包含问题、数据库简介、表用途、别名和每行含义，以及60个Binary问题；小于1 MiB且数量未超过128。仅证明静态数量与字节约束满足，不证明模型可用、Token限额足够、速度或准确率合格。

### 7.1 推荐请求形状

```json
{
  "model": "kettei-core",
  "fallback": "none",
  "context": {
    "query": "2026年9月各商品销售额是多少？",
    "tables": {
      "crm_sales.orders": {
        "description": "销售订单，包含下单日期和订单状态",
        "row_grain": "一行一张订单"
      }
    }
  },
  "decisions": [{
    "id": "table_001",
    "kind": "binary",
    "question": "根据表目录，crm_sales.orders是否有助于回答用户问题？",
    "outcomes": {
      "yes": "能提供所需指标、筛选、分组或关联信息。",
      "no": "无关或仅主题相近，没有显示能提供所需信息。"
    }
  }]
}
```

本报告建议Rust直接调用原生HTTP；现有Python SDK示例仍适合解释接口，不要求在Codex进程中引入Python解释器或Python SDK。

### 7.2 响应校验与阈值

检查请求id与返回decision id集合一致、不缺项；每项kind应为binary，yes/no是有限数值、均位于[0,1]、总和在浮点容差内等于1。不能将漏项或格式错误默认为no，也不能擅自把缺失概率补0。

入选条件只有 `p_yes > 0.8`；0.8不入选。不用p_top或top替代指定yes概率。不对原始返回概率先四舍五入，否则边界可能改变。空结果显式走方案规定回退，不降低阈值。

新增发现：OpenAPI存在temperature，可对概率作变换，可能改变0.8阈值的含义。实验固定其使用方式，记录请求值及返回temperature；第一版可以沿用服务默认，但不同默认或版本变化不得被当成同一实验。若要用1表示引擎原始分数，需要单独记录为实验配置，不悄悄改动现有规则。

### 7.3 HTTP复用与重试

`HttpClientFactory::build_client` 为固定目的地址创建遵守出站策略的客户端。优先从实际Config获取该factory传给扩展，勿绕过代理策略，也勿借用OpenAI Responses的URL、鉴权头或ChatGPT Cookie。SQWISH_API_KEY只能发送到明确的Sqwish目标。证据：C21。

连接超时、总耗时预算、响应体上限及重试次数由新增客户端实现。只对可重试错误或不确定的传输结果重试，尊重Retry-After；结构错误和超限先修正或分批。相同传输重试复用相同幂等键；修改上下文、批次或模型就是新请求。

这是普通HTTP决策接口，不需要将kettei-core伪装成Codex主模型provider，也不需要额外申请OpenAI API key。主模型沿用Codex原有鉴权机制，但容器内改造版CLI仍需配置获授权的登录或凭证及可用配额；WSL开发助手的登录不自动传入容器。

## 8. 元数据与一层关联处理：验证结果

直接使用字典版：`databases[db].tables[table].columns[field]`。模块将全限定名称规范化为 `(database, table)`，避免不同库同名customers混淆。关系集合仍可用列表，双向扫描即可，当前81条关系无需复杂图搜索。

规则只对原始候选集合S判定：若关系任一端在S，补入另一端；不使用不断增长的结果集合触发继续扩展。表去重，但两个仓库角色对应的不同关联边不能因父表相同而丢失。

本次在真实测试元数据上离线验证：只以 `crm_sales.orders` 为候选，扩展后为7表、79字段：

- crm_sales.orders
- crm_sales.customers
- crm_sales.sales_reps
- crm_sales.order_items
- crm_sales.support_tickets
- erp_supply.shipments
- finance.invoices

`crm_sales.regions` 没有加入，因为它需要再从客户或销售人员表走下一层。这证明实现应坚持“一层”，也说明不是所有漏表都能自动补回。把关联关系交给主模型后，主模型发现缺失可再申请指定表。

当前字典版完整文件为356,854字节，表目录文件为15,091字节。这只是现有JSON文件大小，受缩进和重复关系影响，不是实际主模型Token，也不能用二者大小比直接声称成本下降比例。两组用相同格式渲染表和字段、保留同样业务口径，只改变表范围。

## 9. SQL工具接入与执行边界

### 9.1 建议使用原生扩展工具

现有 `ToolContributor::tools` 返回工具执行器；工具执行器提供name、spec和handle。`ext/multi-env-copy-file` 是小型可参考实现，展示参数Schema、参数解析、调用和JsonToolOutput。Core通过tools/spec_plan统一注册扩展工具。证据：C09、C15、C22。

建议新增以下工具，名称和形状均为设计建议：

| 工具 | 参数 | 返回 |
|---|---|---|
| db_query | sql（单条）、可选绑定参数；数据库集合由程序预绑定 | columns、rows、row_count、truncated、elapsed_ms或结构化错误 |
| db_schema | 明确的全限定表名列表 | 指定表结构和已知关系；仅用于信息不足后的补充 |

两组暴露相同工具定义；不在工具描述中塞完整Schema。查询结果通过工具输出进入Codex原有循环，主模型继续解释或修正SQL，无需另写主模型请求客户端。

不建议第一版使用app-server动态工具：它主要把调用交给外部客户端并等待回复，需要额外宿主来接收动态工具事件。MCP同样可承载SQL，但会增加单独服务的配置。已有原生扩展接口可满足当前最小实现。动态工具参考实现见C23，这个结论是本项目的工程选择。

### 9.2 SQL权限与文件读取不是一回事

本项目的SQLite执行器在Docker内改造版Codex进程中运行，直接读取已挂载的SQLite文件。这里的原生工具宿主指被测Codex进程，不是Windows或WSL开发助手。不能因为Docker或Codex存在shell沙箱就认为自定义SQL工具自动具有完整SQL权限约束。执行器自己使用只读文件、固定库名单、预先ATTACH、语句检查、超时、返回行数和字节预算；不能只检查SQL以SELECT开头。

仓库已有sqlx及SQLite相关依赖，但其具体授权回调、查询中断和单语句限制能否满足本项目尚未验证。实现前需要选定驱动；如果新增驱动，检查libsqlite3-sys版本及links冲突。不能声称现有依赖已经提供完整SQL安全执行器。

扩展工具得到的 `ToolCall` 包含参数、turn_id、环境与输出预算，但没有直接的turn_store字段。要让SQL执行器读取本轮选表和允许范围，需要扩展自己维护按turn_id关联的状态；不要在SQL参数里让模型自行指定允许范围。证据：C24。

查询范围初版应与当前已提供结构一致；缺结构时先调用db_schema扩展范围并记录，再执行。两组的授权库集合相同；基线初始可见范围为全部，优化组为筛选加一层结果，补结构调用计入优化组成本。

### 9.3 输出预算

ToolCall提供response_byte_budget，直接工具调用与Code Mode的预算行为不同。工具先限行数和字节，再返回完整可解析的JSON及truncated标志，避免依赖Core在文本中间裁切。证据：C24、C19。

## 10. 建议的新增模块和接口

建议放在拟新增的 `codex-rs/ext/db-router/`，不是新建一套独立主模型应用。

| 模块（拟新增） | 责任 |
|---|---|
| extension.rs | 注册上下文、配置/生命周期、SQL及补结构工具 |
| config.rs | 开关、目录位置、API目标、阈值、超时及预算 |
| metadata.rs | 解析字典版full_schema与简短目录、版本哈希 |
| sqwish.rs | 构造Binary请求、独立鉴权、响应校验、幂等重试 |
| selection.rs | 严格P(yes)>0.8筛选、空集处理与排序 |
| relations.rs | 双向一层扩展、去重、保留字段和角色 |
| context.rs | 专用片段与字段/关系渲染，显式预算处理 |
| sql.rs / tools.rs | 只读执行、参数校验、结构化结果和补结构 |
| telemetry.rs | 选表、上下文和端到端相关记录 |

拟定内部数据契约：

```text
RouteInput:
  turn_id, query, limited_history, metadata_version, authorized_tables
RouteOutcome:
  status, per_table_p_yes, selected_tables, expanded_tables,
  selected_relationships, context_bytes, api_usage, api_charge,
  api_request_id, request_fingerprint, actual_model, timing, error
SchemaContext:
  metadata_version, table_definitions, relationships, business_rules
QueryResult:
  columns, rows, row_count, truncated, elapsed_ms, error
```

这些不是Sqwish返回字段的原样集合，是本项目适配层的内部结构。Sqwish只提供决策结果；关联扩展、SQL执行和Schema渲染均由项目自行实现。

## 11. 配置接入与拟修改文件

原版源码目前没有db_router配置。推荐新增强类型配置并进入现有配置解析、有效Config和schema生成链；不能在config.toml写一个未知字段就认为已启用功能。

```toml
# 拟新增配置示例，仅在实现后生效。
[db_router]
enabled = true
metadata_path = "/absolute/path/full_schema_by_name.json"
base_url = "https://api.sqwish.ai"
model = "kettei-core"
api_key_env = "SQWISH_API_KEY"
threshold = 0.8
```

比较运算固定为严格大于，threshold只配置数值。关闭路由仅关闭选表API与范围筛选，数据库上下文装载和查询工具仍启用；两个行为不能共用一个总开关。非数据库任务如何启用此模式应在实施中明确，第一版可以只在显式数据库实验配置下运行，避免所有编程问题都调用Sqwish。

| 文件/目录 | 建议动作 | 状态 |
|---|---|---|
| codex-rs/ext/db-router/* | 新增模块、测试及Cargo定义 | 拟新增 |
| codex-rs/Cargo.toml | workspace成员和依赖 | 确认现有结构，尚未改 |
| codex-rs/app-server/Cargo.toml | 添加扩展依赖 | 拟改 |
| codex-rs/app-server/src/extensions.rs | 在thread_extensions注册扩展 | 已核实入口 |
| codex-rs/config/src/config_toml.rs及相关类型 | 新增解析配置 | 已核实配置层 |
| codex-rs/core/src/config/mod.rs | 生成有效配置、默认和相应初始化 | 已核实配置层 |
| 配置schema及相关测试 | 更新生成物与解析测试 | 实施时通过现有生成命令处理 |
| 项目Dockerfile、开发容器启动配置（按需Compose）及验证脚本 | 源码/数据/报告挂载、工具链、明确构建和运行入口 | 拟新增，先完成Docker操作检查 |
| codex-rs/cli/src/main.rs及Cargo依赖 | 如需debug prompt命令，额外注册扩展 | 按使用范围决定 |
| Codex已有model client、auth、HTTP/WS序列化 | 默认复用，不为Sqwish改写 | 无预定业务改动 |

配置schema生成入口 `just write-config-schema` 已在根justfile核实。不要直接手改生成JSON再遗漏类型定义。证据：C25–C27。

## 12. 观测与两组对照（含OpenAI主模型缓存命中）

### 12.1 数据来源与逐次采集位置

需要观察主模型实际缓存复用，而不是根据响应快慢或prompt_cache_key猜测命中。

已核实的字段映射：

```text
OpenAI响应 usage.input_tokens                         → TokenUsage.input_tokens
OpenAI响应 usage.input_tokens_details.cached_tokens    → TokenUsage.cached_input_tokens
OpenAI响应 usage.input_tokens_details.cache_write_tokens → TokenUsage.cache_write_input_tokens
```

`codex-api/src/sse/responses.rs`负责解析和映射。Core在ResponseEvent::Completed分支接收response_id和usage，调用record_observed_response_completed；record_response_token_usage将每次响应的TokenUsageRecord保存至rollout。TokenUsageContributor还可在usage更新时获取统计。证据：C28–C29、C34–C36。

逐次实验记录优先以response_id对应的完成事件或TokenUsageRecord为准。该记录同时包含单次usage、turn_token_usage和thread_token_usage，汇总时应累加单次usage，不累加后两种累计值；重复回调或同一response_id重放也不能重复计算。未完成请求的usage若可得要单独记录，缺失则标记unknown，不能编造为0。Sqwish usage和charge单独存储，不能混入OpenAI缓存Token。

### 12.2 缓存统计是否可用：区分零命中与未知

本提交解析器允许input_tokens_details为缺失或null，并用默认结构转换，cached_input_tokens因此可能成为0；若details对象存在却缺少必需cached_tokens，反序列化可能失败，不能笼统认为任意字段缺失都等同于0。

仅看转换后的TokenUsage，可能无法区分“服务明确返回cached_tokens=0”和“服务没有提供details”。实现需要在原始usage解析阶段保留字段存在性，或先验证当前后端稳定提供该字段。拟新增 `cache_usage_available` 及原因标记；这不是原版TokenUsage已经提供的字段。

| 可观测情况 | 记录方式 |
|---|---|
| 原始响应明确返回cached_tokens>0 | available=true，cache_hit=true |
| 原始响应明确返回cached_tokens=0 | available=true，cache_hit=false |
| usage/details缺失或null，无法确认缓存统计 | available=false，cache_hit=null，占比为null |
| 概率无关；缓存计数非法或大于输入总量 | 记录统计异常，派生比率为null，保留原始值以排查 |

cache_hit表示本次至少复用了部分输入，不表示整个输入或整个Schema都命中。计数为0也不能单独说明原因。该字段统计整个请求，不能直接定位哪张表或哪段Schema被缓存。

### 12.3 记录字段与计算口径

| 字段 | 含义或计算 |
|---|---|
| input_tokens | 单次主模型请求实际输入Token总量 |
| cached_input_tokens | 服务报告的缓存读取Token数 |
| uncached_input_tokens | 缓存统计可用时，input_tokens减cached_input_tokens；包括未从缓存读取的部分 |
| cache_write_input_tokens | 服务报告的写缓存Token；另行记录，不与前述两项机械相加 |
| cache_usage_available | 是否确认后端提供了缓存读取统计 |
| cache_hit | 可用时判断cached_input_tokens>0，否则null |
| cached_token_ratio | 可用且input_tokens>0时，cached_input_tokens/input_tokens，否则null |
| response_id、request_index | 定位每次主模型响应与同题请求顺序 |
| output_tokens、model、reasoning设置 | 用于解释耗时和费用差异 |
| request_elapsed_ms、time_to_first_token_ms（如有） | 整次主模型请求与首Token等待时间 |

以下是实验记录示例，不是真实测量数据：

```json
{
  "case_id": "Q01",
  "group": "optimized",
  "response_id": "example_response_001",
  "request_index": 1,
  "cache_usage_available": true,
  "input_tokens": 10000,
  "cached_input_tokens": 8000,
  "uncached_input_tokens": 2000,
  "cache_write_input_tokens": null,
  "cache_hit": true,
  "cached_token_ratio": 0.8
}
```

cache_write_input_tokens为null表示该示例没有取得原始写入统计，不代表已经观察到0次写入。日志需保留原始计数可用性；仅在当前后端确实返回相应字段时才报告该指标。

### 12.4 同题与整组汇总

这里统计的是容器内改造版CLI，不包括WSL开发助手自身修改代码或分析日志的模型调用。一次问题可能经过“生成SQL→执行→修正→解释”的多次主模型请求，必须全部计入该题。分别输出逐次记录、每题汇总和每组汇总。

- 缓存Token占比采用加权口径：在缓存统计可用的请求中，SUM(cached_input_tokens)/SUM(input_tokens)，不直接平均各请求百分比。
- 请求命中率：有至少部分缓存复用的请求数/缓存统计可用的请求数。与Token占比是两个指标，分别命名。
- 同时报告统计覆盖率：有缓存统计的请求数/全部主模型请求数。unknown请求不伪装成未命中；不因缺统计而漏报其已知Token或耗时。
- 整题总费用包含快速模型、所有主模型请求及重试；OpenAI费用按实际后端和模型的读/写缓存计费口径估算或读取账单，不能仅凭缓存占比推出省多少钱。
- 主模型缓存读取不减少已占用上下文；上下文优化仍以实际输入内容及Token减少为依据。

### 12.5 两组对照与缓存条件

同一Docker开发测试环境、镜像/工具链版本、编译产物、Git提交、主模型、推理设置、数据、业务口径和工具；每题每组新开线程，不复用另一组对话历史。不能向模型注入参考SQL或expected_rows。

新开线程不等于清空服务端缓存，也不保证第一次请求是冷缓存。缓存可能复用相同的系统指令、工具或其他已有前缀。不要把“首次运行/重复运行”直接标为“零缓存/完全缓存”，应始终依据实际usage分类；实验顺序、重复次数、间隔和时间戳一并记录，两组交替或平衡顺序以减少先后顺序偏差。不引入额外对照组。

两组保持各自内容及表、字段、关系的渲染顺序稳定，并记录实际prompt_cache_key、缓存设置和可取得的前缀指纹。基线与优化输入本来不同，不能要求缓存占比一定相同；报告既给原始结果，也按实际缓存观测说明差异，避免把缓存优势误认为路由优势。不要只为观察而悄悄修改现有Codex缓存策略。

以下是用于说明比较方法的假设数字：

| 组别 | 输入Token | 缓存读取Token | 未缓存Token | 缓存占比 |
|---|---:|---:|---:|---:|
| 完整Schema | 30,000 | 27,000 | 3,000 | 90% |
| 精简Schema | 5,000 | 3,000 | 2,000 | 60% |

精简组占比更低不表示更差；结合输入总量、未缓存量、缓存写入、输出量、准确率、路由额外费用和端到端耗时判断效果。

支持的OpenAI Responses接口还提供prompt_cache_diagnostics，可用于进一步解释未复用原因。但本次源码调研没有确认Codex当前后端、请求构造和解析链已暴露该能力，初版不依赖它。usage缓存计数是首要观测指标。

### 12.6 端到端耗时、日志与验收

从用户问题被接受时开始计端到端时间，包含前置路由。Core的sampling计时在请求阶段才开始，仅使用它会漏掉路由成本；Sqwish timing_ms也不是全部网络往返。记录路由请求、元数据处理、主模型各次请求、工具执行和完整完成时间。

日志记录case_id、group、源码SHA、容器镜像/工具链标记、实际构建产物路径、元数据/测试题哈希、0.8阈值、初选和扩展表、外传字节、实际模型、API调用数、上述缓存指标、Sqwish charge、结果正确性、回退原因、总耗时与usage缺失原因。没有逐次货币账单时，报告可得usage及注明口径的估算。

缓存观测功能的验收要求：

1. 明确返回缓存数时，正确识别部分命中和零命中；输入10000、缓存8000计算为0.8。
2. 缓存统计缺失时显示unknown/null，不能默认未命中；输入0时不除零。
3. 同题多次请求全部计入，response_id重复回调不重复累计，不误加线程累计值。
4. 两组报告同时包含输入总Token、缓存/未缓存Token、命中率、加权占比、统计覆盖率和总耗时。
5. 不将新线程自动视为冷缓存，不将缓存占比当成节省比例，也不声称定位到具体表缓存。

日志不记录密钥。问题、SQL和结构可能敏感；合成数据可受控保存，真实环境按策略脱敏。配置或元数据变化必须记录版本。

本节只确定观测设计并核对源码字段，尚未实现采集改动，也未进行真实主模型缓存实验。

## 13. 本次实际完成的验证

| 检查 | 结果 | 能证明什么 |
|---|---|---|
| 官方仓库HEAD与工作区 | 固定SHA，工作树干净 | 证据指向同一源码版本 |
| 核心调用链和trait阅读 | 已核对表列出的文件与符号 | 有可用异步上下文及工具扩展入口 |
| OpenAPI下载与解析 | 已确认decide请求、响应、数量限制 | 接口形状有正式契约依据 |
| 60表请求静态检查 | 60个不同id，29,722 UTF-8字节 | 满足契约决策数和默认JSON体大小约束 |
| 阈值边界 | 0.81入选，0.80和0.79不入选 | 项目比较逻辑为严格大于 |
| 一层关联离线检查 | orders扩成7表79字段，未扩到regions | 双向且不递归 |
| 用户WSL开发CLI驱动Docker | 未执行 | 不宣称引擎连接、容器命令或输出采集已通过 |
| 用户环境挂载与构建闭环 | 未执行 | 不宣称源码同步、报告写回或容器工具链已通过 |
| Rust编译、原生扩展运行 | 未执行 | 不宣称接口集成已编译通过 |
| Sqwish鉴权推理 | 未执行 | 不宣称60决策实际被当前模型接受或有相应准确率 |
| 缓存观测字段与来源 | 已核对原始解析、TokenUsage及按response_id保存记录；计算示例已离线检查 | 明确现有能力和需新增的字段存在性标记，不代表真实缓存命中已验证 |
| Codex端到端及两组实验 | 未执行 | 不宣称已提速、降本或完成产品功能 |

## 14. 开发顺序与待解决问题

1. 先由WSL开发用Codex CLI执行Docker只读检查：引擎连接、容器内标记、标准输出/错误与退出码；没有合适容器则先准备专用测试容器。
2. 将独立Codex源码放在WSL，对比用户项目SHA与本报告固定提交；建立Git基线和开发分支，不覆盖开发助手安装。
3. 验证源码/数据/报告挂载，准备匹配的容器工具链；由开发助手驱动原版构建和启动，确认结果可读及版本可追踪。
4. 在容器内注册最小扩展，路由关闭时加载完整Schema，接入相同SQL工具；分别验证被测CLI鉴权、SQLite只读执行和基线题，不截断结构。
5. 接入Sqwish HTTP，批量提交60个Binary决策完成首次联调；实现响应解析、超时限流与有限重试，并记录usage/charge。此为联调检查，不是每个查询前重复检查账户或另做60次调用。
6. 实现严格P(yes)>0.8、一层双向扩展和专用片段；验证边界、空集、缺失响应、重复关联、预算及错误处理。
7. 同一容器版本和构建产物运行两组，每题新线程；记录主模型输入/缓存/未缓存Token、覆盖率、端到端耗时、Sqwish费用和所有回退。开发助手费用另算。
8. 再做多轮追问、压缩恢复、结构清理及更大目录；每次改动重新编译被测程序，验证后小步提交。
9. 将固定构建制作成部署镜像，迁移Linux服务器；单独验证挂载、授权鉴权、出站网络、持久日志和远程使用，不把跨环境差异当路由效果。

待验证清单：开发助手Docker权限和执行策略；容器挂载、所有权、工具链及长任务输出；被测CLI独立鉴权与网络；SQLite驱动的只读授权/超时；专用片段识别及恢复；缓存字段存在性和逐响应采集；API实际容量与账户限额；生成SQL的正确率。以上环境与功能验证均未因文档更新而完成。

## 15. 固定提交源码索引

以下链接均固定为本次提交。每项同时标注符号，后续版本行号变化时按符号定位，不用旧行号替代验证。

| 编号 | 固定提交源码 | 定位符号 | 核查主题 |
|---|---|---|---|
| C01 | [codex-rs/exec/src/lib.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/exec/src/lib.rs#L1022) | `InProcessAppServerClient::start` | exec入口复用app-server |
| C02 | [codex-rs/app-server/src/request_processors/turn_processor.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/app-server/src/request_processors/turn_processor.rs#L177) | `async fn turn_start(` | turn/start入口 |
| C03 | [codex-rs/core/src/session/handlers.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/core/src/session/handlers.rs#L443) | `async fn submission_loop(` | Op::TurnInput分发 |
| C04 | [codex-rs/core/src/session/turn.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/core/src/session/turn.rs#L173) | `async fn run_turn(` | 业务回合循环与注入时机 |
| C05 | [codex-rs/core/src/session/turn.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/core/src/session/turn.rs#L1249) | `async fn build_extension_turn_input_items(` | await扩展、返回ResponseItem |
| C06 | [codex-rs/core/src/session/turn.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/core/src/session/turn.rs#L1713) | `async fn run_sampling_request(` | 生成请求与重试循环 |
| C07 | [codex-rs/ext/extension-api/src/contributors.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/ext/extension-api/src/contributors.rs#L291) | `pub trait TurnInputContributor` | 异步前置上下文接口 |
| C08 | [codex-rs/ext/extension-api/src/contributors/turn_input.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/ext/extension-api/src/contributors/turn_input.rs#L21) | `pub struct TurnInputContext` | 本轮输入可用字段 |
| C09 | [codex-rs/ext/extension-api/src/registry.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/ext/extension-api/src/registry.rs#L125) | `pub fn turn_input_contributor` | 注册turn输入及工具能力 |
| C10 | [codex-rs/core/src/client_common.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/core/src/client_common.rs#L23) | `pub struct Prompt` | input与tools区别 |
| C11 | [codex-rs/core/src/session/turn.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/core/src/session/turn.rs#L1672) | `pub(crate) fn build_prompt(` | Prompt构造 |
| C12 | [codex-rs/core/src/client.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/core/src/client.rs#L979) | `pub(crate) fn build_responses_request(` | 标准/Lite请求分支 |
| C13 | [codex-rs/core/src/session/turn.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/core/src/session/turn.rs#L2638) | `async fn try_run_sampling_request(` | client_session.stream及采样计时 |
| C14 | [codex-rs/model-provider/src/auth.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/model-provider/src/auth.rs#L236) | `pub(crate) fn auth_manager_for_provider(` | 沿用主模型鉴权 |
| C15 | [codex-rs/core/src/tools/spec_plan.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/core/src/tools/spec_plan.rs#L121) | `pub(crate) fn build_tool_router(` | 扩展工具进入统一路由 |
| C16 | [codex-rs/cli/src/main.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/cli/src/main.rs#L2154) | `Debug prompt construction bypasses app-server` | debug命令独立扩展表 |
| C17 | [codex-rs/context-fragments/src/additional_context.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/context-fragments/src/additional_context.rs#L8) | `MAX_ADDITIONAL_CONTEXT_VALUE_TOKENS` | 通用附加上下文1000 Token截断 |
| C18 | [codex-rs/context-fragments/src/fragment.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/context-fragments/src/fragment.rs#L56) | `pub trait ContextualUserFragment` | 自定义片段与生产者预算责任 |
| C19 | [codex-rs/core/src/session/mod.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/core/src/session/mod.rs#L3681) | `async fn record_conversation_items(` | 片段进入历史及输出预算 |
| C20 | [codex-rs/ext/extension-api/src/state.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/ext/extension-api/src/state.rs#L49) | `pub struct ExtensionData {` | 进程内扩展状态 |
| C21 | [codex-rs/http-client/src/client_builder.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/http-client/src/client_builder.rs#L63) | `pub fn build_client(` | 固定目标HTTP客户端 |
| C22 | [codex-rs/ext/multi-env-copy-file/src/tool.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/ext/multi-env-copy-file/src/tool.rs#L33) | `ToolExecutor<ToolCall` | 原生工具spec/handle参考 |
| C23 | [codex-rs/core/src/tools/handlers/dynamic.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/core/src/tools/handlers/dynamic.rs#L190) | `async fn request_dynamic_tool(` | 动态工具等待外部回复 |
| C24 | [codex-rs/tools/src/tool_call.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/tools/src/tool_call.rs#L148) | `pub struct ToolCall` | 工具调用输入与预算 |
| C25 | [codex-rs/config/src/config_toml.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/config/src/config_toml.rs#L166) | `pub struct ConfigToml` | TOML配置结构 |
| C26 | [codex-rs/core/src/config/mod.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/core/src/config/mod.rs#L623) | `pub struct Config {` | 有效配置与客户端factory |
| C27 | [justfile](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/justfile#L173) | `write-config-schema:` | 构建、运行与schema生成命令 |
| C28 | [codex-rs/protocol/src/protocol.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/protocol/src/protocol.rs#L2390) | `pub struct TokenUsage {` | 主模型usage字段 |
| C29 | [codex-rs/core/src/session/mod.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/core/src/session/mod.rs#L5178) | `async fn record_token_usage_info(` | TokenUsageContributor回调 |
| C30 | [codex-rs/app-server/src/extensions.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/app-server/src/extensions.rs#L52) | `pub(crate) fn thread_extensions(` | 主要扩展安装点 |
| C31 | [codex-rs/ext/multi-env-copy-file/src/extension.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/ext/multi-env-copy-file/src/extension.rs#L26) | `pub fn install` | 扩展注册小型参考 |
| C32 | [codex-rs/ext/skills/src/extension.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/ext/skills/src/extension.rs#L320) | `TurnInputContributor for SkillsExtension` | 已有输入扩展实现参考 |
| C33 | [codex-rs/rust-toolchain.toml](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/rust-toolchain.toml#L2) | `channel` | 固定Rust工具链1.99.1 |

| C34 | [codex-rs/codex-api/src/sse/responses.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/codex-api/src/sse/responses.rs#L129) | `impl From<ResponseCompletedUsage> for TokenUsage` | 原始usage映射与details缺失默认值 |
| C35 | [codex-rs/core/src/session/mod.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/core/src/session/mod.rs#L5154) | `pub(crate) async fn record_response_token_usage(` | 按response_id保存单次及累计usage |
| C36 | [codex-rs/core/src/session/turn.rs](https://github.com/openai/codex/blob/61f34c35af77777db4d77d0ea2aeb8547a6b4523/codex-rs/core/src/session/turn.rs#L3178) | `ResponseEvent::Completed {` | 主模型完成事件与缓存usage接收 |

## 16. 官方接口资料与复现标识

- [Sqwish Quickstart](https://docs.sqwish.ai/quickstart)
- [Sqwish OpenAPI契约](https://docs.sqwish.ai/openapi.json)
- [Sqwish API行为](https://docs.sqwish.ai/api.md)
- [Sqwish Write a decision](https://docs.sqwish.ai/guides/writing-decisions)
- [Sqwish Interpret results](https://docs.sqwish.ai/guides/interpreting-results)
- [Sqwish Models and fallback](https://docs.sqwish.ai/guides/models-and-fallback)
- [OpenAI Prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching)
- [OpenAI Prompt cache diagnostics](https://developers.openai.com/api/docs/guides/prompt-caching/diagnostics)
- [OpenAI：Codex as a platform](https://developers.openai.com/blog/codex-as-a-platform)

| 输入 | SHA-256 |
|---|---|
| 技术方案V2（最初源码调研时版本，历史记录） | `494e8df5ebc8ab2acb49322382622e51e175a1ad5808b74e6bfec5a88d12a48f` |
| 技术方案V2（本次同步的Docker开发部署版） | `0b540ca5abf8540a45190930ed4090eff3be929241040fcbfe8218d92aa77f6c` |
| 字典版full_schema | `8128530a88e2ca6cc6b04fc6079e9fe3129e2c296f4c150b6745b77b06f8dc0c` |
| Sqwish OpenAPI下载内容 | `a3a78c03eda326c7ec61b95ac1dc8d772a0e2eca449b216f0f2047bd7de1c51f` |

源码版本取Git SHA，文档与元数据取内容哈希。本报告没有提交到用户开发仓库；实施时应与方案一并放入docs目录纳入Git。仅有本次调研快照不等于完成生产开发环境和模型联调。

## 17. 用户实机复核与实施差异（2026-10-23）

本节追加实际环境证据，不追溯改写第2、13、15、16节的历史调研记录。当前源码位于 /home/marsloving/projects/codex，origin为https://github.com/openai/codex.git，HEAD=e18a20d6eb6f5ede32a69fb56e3fe276d5e9d914（2026-10-20）。本地不存在第2节61f34c35对象；不能将历史核验视为当前版本已全部验证。

已逐项查看本地app-server/src/extensions.rs、ext/extension-api/src/contributors.rs及contributors/turn_input.rs、context-fragments/src/fragment.rs和additional_context.rs，并检索core/src/session/turn.rs。TurnInputContributor、thread_extensions、专用片段接口与通用片段1000 Token截断在本地版本中存在，可沿用扩展设计。当前工具链为1.95.0，不能使用历史快照的1.99.1准备本地构建。其他源码结论仍需随实施核对，不宣称已编译。

本地仓库有原有未跟踪events.jsonl，应保持原样。后续使用独立worktree与功能分支，本轮未改功能源码。

当前Docker检查失败，沙箱外docker version仍报需启用WSL集成，/var/run/docker.sock与/mnt/wsl/docker-desktop不存在。因此容器内标记、退出码7、挂载、编译与运行均未通过，必须在恢复集成后继续，不能把Docker客户端占位命令存在当作引擎可用。

本次只读复跑数据验证全部通过，结构和业务数据规模与本报告一致。Sqwish官方OpenAPI重新下载SHA-256=d81415e1eb8e2e9b4a68da2a1f85200adcb1a834ff1d225e9290d19c6d77847b，DecideRequest仍允许1–128项、fallback=none及temperature=1；未调用付费模型。第一版拟显式temperature=1，严格大于0.8规则不变。

补充实施约束详见技术方案第13节：隔离模型可见目录与benchmark答案，关闭实验中可绕过SQL工具的其他能力；固定重试、超时、结果比较和回退口径；普通输入计费扣除缓存读取与缓存写入，不能重复计算写缓存费用。官方缓存依据：https://developers.openai.com/api/docs/guides/prompt-caching 。

本次变更前技术方案SHA-256：0b540ca5abf8540a45190930ed4090eff3be929241040fcbfe8218d92aa77f6c。原第16节哈希继续作为历史快照标识，当前文件哈希由执行记录另行计算。


实机状态更新：再次检查docker version已成功返回Linux客户端及Docker Desktop 4.96.0服务端，WSL集成挂载已出现。先前命令失败是当时的观测，不代表用户没有开启设置；具体瞬时原因尚未确定。沙箱内其他Docker命令访问socket被拒绝，沙箱外docker ps及镜像列表已通过，现有容器为空。已从本地e18a20d6提交建立独立worktree /home/marsloving/projects/codex-db-router，开发分支feature/db-router，原目录events.jsonl保持原样。后续容器、挂载及构建以执行日志为准。


容器实施进展：专用开发镜像codex-db-router-dev:rust-1.95.0已构建，专用容器同名；以UID/GID 1001运行。docker-check.json记录引擎、stdout/stderr、退出码7、双向挂载与/data只读属性全部通过，容器rustc实际为1.95.0，三个SQLite各20表可读。原版CLI构建进行中，尚未通过编译和启动；本次未改功能源码、未调用付费推理。首个本地测试基础提交为ccb6846179，作者使用用户提供的姓名与邮箱，没有修改全局Git配置。
