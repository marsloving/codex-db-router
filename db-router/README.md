# 数据库路由开发

上游基线：e18a20d6eb6f5ede32a69fb56e3fe276d5e9d914，Rust 1.95.0。
独立worktree位于WSL，原开发助手安装不变。功能实现尚未开始。

fixture供开发及评估使用，包含参考SQL与答案；禁止挂入被测程序可见目录。runtime-data为可重建运行输入，仅复制三个SQLite与生产元数据；不包含benchmark和参考SQL。

验证：`python3 db-router/fixture/validate.py --no-report`。
开发容器使用dev/Dockerfile，挂载源码/workspace/codex、独立构建缓存/build、只读运行数据/data及报告/reports；被测运行时须进一步隔离源码和评估答案，不能直接在拥有源码挂载的构建容器中声称已满足答案隔离。
所有凭证只在运行时独立提供，禁止写入镜像、报告及Git。

进度及限制记录在reports和docs/db-router中，尚未完成原版构建、主模型鉴权或Sqwish推理。
