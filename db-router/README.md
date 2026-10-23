# 企业数据库路由原型

独立源码工作目录：/home/marsloving/projects/codex-db-router，分支feature/db-router。上游基线e18a20d6eb6f5ede32a69fb56e3fe276d5e9d914，Rust 1.95.0；改造版包版本0.163.0-db-router.1。开发助手安装和原仓库中的events.jsonl均保持原样。

已实现前置批量Binary选表、严格P(yes)>0.8、原始候选集合双向一层关联扩展、完整字段上下文、db_query与db_schema、只读授权、真实SQL中断、结果预算和显式回退。数据库实验模式仅向工具路由注册这两个原生工具；Codex可通过自身Code Mode包装调用它们。

已通过Docker命令/退出码/双向挂载检查、原版与改造版构建、9项Rust回归测试、扩展全部目标Clippy和5项用量统计测试。gpt-6.1-sol已在独立运行容器成功执行查询；Sqwish已真实完成60表决策。正式15题每组3次对照已完成，两组各45/45正确；另有2次额度拒绝保留并补跑。主模型输入Token减少62.8%，耗时中位37.39→40.26秒，当前未提速。完整结果见[实施报告](../docs/db-router/EXECUTION_REPORT.md)，原始数据见reports下suite报告。

## 构建与验证

开发容器名codex-db-router-dev，源码挂载/workspace/codex、数据只读挂载/data、报告挂载/reports、缓存分别挂载/cache/cargo与/build。以宿主UID/GID 1001运行。dev/Dockerfile固定Rust基础镜像摘要，并安装格式化和检查组件。

```bash
python3 db-router/dev/check_docker.py
docker exec codex-db-router-dev python3 /workspace/codex/db-router/dev/prepare_v8.py
python3 db-router/dev/build_current.py
docker exec codex-db-router-dev cargo test --locked -p codex-db-router --profile dev-small -j 2
python3 -B -m unittest discover -s db-router/dev -p test_metrics.py
python3 db-router/dev/run_case.py --case Q01 --group baseline
python3 db-router/dev/run_case.py --case Q01 --group optimized
python3 db-router/dev/run_suite.py --repetitions 3 --jobs 2
```

运行包包含codex及codex-code-mode-host。后者使用官方CI同样的OpenAI Codex V8沙箱构建产物，并核对仓库可信清单及文件SHA-256；直接使用rusty_v8默认下载源会缺少sandbox变体。prepare_v8.py保存产物到忽略的缓存目录。

源码占位版本0.0.0会收到不包含gpt-6.1-sol的模型目录，实际生成返回400；同鉴权的0.163.0/0.164.0目录包含该模型。改造版明确采用带db-router标识的版本，继续使用上游模型、鉴权和请求路径。已实测gpt-6.1-sol生成与SQL调用成功。

## 运行与实验约定

config.example.toml中enabled启用数据库实验能力；routing_enabled=false为A组完整Schema，true为B组路由。B组API失败、空选表或响应校验失败会记录原因并回退完整Schema。预算不足时返回明确错误，不静默截断结构。

用户凭证仅在本机db-router/.env及单次运行的独立CODEX_HOME中提供，均不进入Git。每个运行容器只挂载构建产物、runtime-data、独立运行配置和报告；不挂载源码、fixture、参考SQL或答案。参考答案仅由宿主评估器读取。评估会核对最终结果确实来自成功且未截断的SQL工具输出。

benchmark.json为原生成器数据；benchmark_eval.json在保持参考SQL和预期结果不变的前提下，明确自然语言业务范围与输出列，保留original_question。差异及冻结口径见fixture/EVALUATION_NOTES.md。原始题Q01的零成交区域歧义试跑记录仍保留。15题是开发回归集，不能证明未见问题上的泛化能力。

逐次模型用量保存原始usage，区分缺失和明确的0，按response_id去重；缓存比例按Token加权。失败连接及终止事件的用量记为未知，coverage包含这些观测通知；它们不等于已确认服务端计费请求。Sqwish费用使用返回的十进制金额，不将主模型订阅登录当作逐次API账单。

首版要求每个独立问题新开线程。多轮、resume、压缩后结构替换及生产授权尚未验收。上下文当前使用字节预算及真实Token观测，未实现按任意模型剩余窗口进行精确预检；60表实测上下文可用，不代表任意大目录已通过。服务器迁移需要独立验证配置、挂载与网络。
