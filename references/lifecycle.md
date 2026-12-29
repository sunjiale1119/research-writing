# Skill 生命周期管理

生命周期模块负责管理已收录子 Skill 的版本、健康状态、故障转移和回滚。它运行在主控调度器旁边，不会替用户修改论文内容。

## 版本锁定

`shared/sources.lock.json` 记录上游仓库、Commit、入口路径、许可证和入口指纹。`shared/files.json` 记录每个收录文件的 Git blob 指纹和 SHA-256。`shared/package.json` 锁定本地核心程序。`python scripts/dispatch.py check` 会同时核对这些记录。

## 健康检查

```text
python scripts/dispatch.py lifecycle health
python scripts/dispatch.py lifecycle status
```

检查包括入口是否存在、入口指纹、Skill 元数据、文件数、来源文件和依赖登记。结构检查通过后才会进入调度。健康状态保存在被忽略的 `.lifecycle/state.json` 中，因此不会把用户项目材料提交到仓库。

## 故障转移

可以停用一个入口，下一次 `plan` 会根据 `shared/lifecycle.json` 选择健康备用入口。

```text
python scripts/dispatch.py lifecycle fail --skill 32 --reason "统计入口暂不可用"
python scripts/dispatch.py plan --task "检查这篇论文的统计分析"
python scripts/dispatch.py lifecycle recover --skill 32
```

故障转移只使用预先登记且通过健康检查的备用入口。没有兼容备用入口时，系统会停止并报告原因，不会静默换用未知技能。故障转移记录会写进计划的 `failover` 字段。

## 更新和回滚

检查上游 `main` 分支的候选版本并安装更新。

```text
python scripts/dispatch.py lifecycle update --skill 01 --dry-run
python scripts/dispatch.py lifecycle update --skill 01
python scripts/dispatch.py lifecycle rollback
```

更新前会创建本地快照，更新入口、来源锁定、文件指纹和版本号，然后重新运行 `dispatch check`。检查失败时自动恢复快照，并把入口标为失败状态。成功更新会自动增加补丁版本号，例如从 `0.11.0` 到 `0.11.1`。

离线测试或内部镜像可以传入上游仓库根目录。

```text
python scripts/dispatch.py lifecycle update --skill 01 --source-dir ../upstream-copy
```

`--source-dir` 必须包含来源锁定中记录的 `upstream_entry` 路径。更新会拒绝越界路径和缺少入口的目录。

## 边界

生命周期检查可以发现文件损坏、版本漂移、依赖缺失和更新失败。它不能判断一段学术论证是否正确，也不能替代人工评估。上游更新默认要求工作区干净。需要在独立测试副本中更新时，可以显式使用 `--allow-dirty`。
