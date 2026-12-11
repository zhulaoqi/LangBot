# SQL 迭代

启动进程不会建表，也不会执行 Alembic。库结构只通过这个目录里的脚本人工执行。

命名：`VYYYYMMDDHHMM__短说明.sql`，按文件名顺序在 PostgreSQL 上执行一次。已经执行过的脚本不要再改，下一次需求新增一个文件。

空库先执行一次基线脚本，它会建好当前程序要用的全部表：

```bash
psql -h 测试库地址 -p 5432 -U yiyan -d langbot -f sql/V202612111627__baseline_schema.sql
```

机器人、模型、流水线、知识库这些业务数据在 Web 后台维护，不写进这个目录。只有表结构变化才新增一个 SQL 文件。

PostgreSQL 上如果启用了租户行级权限，脚本需要写入 `metadata` 表的 `oss_workspace_uuid`。没有这条记录时，进程只告警，不会自动补。
