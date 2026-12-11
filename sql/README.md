# SQL 迭代

启动进程不会建表，也不会执行 Alembic。库结构只通过这个目录里的脚本人工执行。

命名：`VYYYYMMDDHHMM__短说明.sql`，按文件名顺序在 PostgreSQL 上执行一次。已经执行过的脚本不要再改，下一次需求新增一个文件。

执行示例：

```bash
psql "postgresql://USER:PASSWORD@HOST:5432/langbot" -f sql/V202612111610__example.sql
```

PostgreSQL 上如果启用了租户行级权限，脚本需要写入 `metadata` 表的 `oss_workspace_uuid`。没有这条记录时，进程只告警，不会自动补。
