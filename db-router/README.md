# 数据库路由开发

上游基线：e18a20d6eb6f5ede32a69fb56e3fe276d5e9d914，Rust 1.95.0。
独立worktree位于WSL，原开发助手安装不变。功能实现尚未开始；开发环境与Docker挂载检查已通过，原版CLI正在构建。

fixture供开发及评估使用，包含参考SQL与答案；禁止挂入被测程序可见目录。runtime-data为可重建运行输入，仅复制三个SQLite与生产元数据；不包含benchmark和参考SQL。

验证：`python3 db-router/fixture/validate.py --no-report`。
开发容器使用dev/Dockerfile，挂载源码/workspace/codex、独立构建缓存/build、只读运行数据/data及报告/reports；被测运行时须进一步隔离源码和评估答案，不能直接在拥有源码挂载的构建容器中声称已满足答案隔离。
所有凭证只在运行时独立提供，禁止写入镜像、报告及Git。

进度及限制记录在reports和docs/db-router中，原版构建进行中，尚未完成主模型鉴权或Sqwish推理。

容器名：`codex-db-router-dev`，有效Rust为1.95.0，UID/GID=1001。容器与挂载核验：`python3 db-router/dev/check_docker.py`；原版构建及版本验证：`python3 db-router/dev/build_baseline.py`。两者均在WSL项目根目录执行，需有Docker socket访问权限。报告写入db-router/reports，不提交缓存或报告。Dockerfile固定基础镜像digest；Git身份只在各次提交使用-c指定。
