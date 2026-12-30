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

## 主 Skill 自动更新

主控包自身由 `shared/self-update.json` 锁定仓库、分支、检查间隔和默认开关。执行 `plan`、`progress`、`inspect`、`accept` 或 `run` 前，主控会在检查间隔到期后获取远端候选版本。候选包必须通过自己的 `dispatch check`，并且版本号高于本地版本。相同版本出现不同提交时会停止自动更新，要求维护者先增加版本号。

从 v0.12.4 开始，这次预检结果会附在这些命令的 JSON 输出中，字段名为 `self_update`。其中 `current` 表示已经检查且当前版本最新，`checked-recently` 表示检查间隔尚未到期，`pinned-project` 表示已有 `progress.json` 的项目保留项目版本，`disabled` 表示自动更新被关闭，`unavailable` 表示远端检查暂时不可用。更新成功时，主控会重新执行原命令，并把 `updated` 结果带到最终输出中。

自动更新从 v0.12.0 引入。更早安装包没有自动更新代码，需要先通过 Git 拉取或重新安装一次 v0.12.0。自动更新不是后台常驻服务，也不会在只加载 `SKILL.md` 的对话中自行运行。WorkBuddy 需要实际执行 `scripts/dispatch.py` 的支持命令，预检才会发生。

安全更新流程会先检查本地包、创建 `.lifecycle/self-updates/` 快照、安装候选文件、重新执行 `dispatch check`，失败时恢复快照并继续使用旧版本。网络错误、版本倒退或本地包有未提交改动时会记录状态并保留当前版本。已有 `progress.json` 的进行中项目保持项目记录的版本，不在交接中途更新。Git 克隆安装会保留 Git 提交，直接下载安装会按受管文件集更新。

用户可以在个人安装目录运行下面的命令。

```text
python scripts/dispatch.py self-update status
python scripts/dispatch.py self-update disable
python scripts/dispatch.py self-update enable
python scripts/dispatch.py self-update check --force
python scripts/dispatch.py self-update update --force
python scripts/dispatch.py self-update rollback
```

也可以在单次命令中设置 `RESEARCH_WRITING_AUTO_UPDATE=0`，跳过自动预检。关闭状态写在被忽略的 `.lifecycle/self-update.json`，更新包时会保留。自动更新不会覆盖论文项目目录，论文项目应放在 Skill 包之外。

## 边界

生命周期检查可以发现文件损坏、版本漂移、依赖缺失和更新失败。它不能判断一段学术论证是否正确，也不能替代人工评估。上游更新默认要求工作区干净。需要在独立测试副本中更新时，可以显式使用 `--allow-dirty`。
