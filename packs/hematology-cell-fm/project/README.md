# hema-agy

[课题看板](snapshot/BOARD.md) · [交接索引](snapshot/README.md) · [课题章程](snapshot/research/charter.md) · [协作要求](AGENTS.md)

本仓库用于独立开发。课题由服务器上的 `rh init` 创建，当前工作以快照中的有效记录为准。没有任务时保持空白。历史提交中的方案、批准和运行记录不适用于新课题。

## 开发与只读预览

从仓库根目录运行以下命令。运行环境为 Linux、Bash 和 Python 3.9 以上版本。

```bash
./bin/cloud status
./bin/cloud check
./bin/cloud size
./bin/cloud dash --port 8766
```

`src/`、`scripts/` 和 `configs/` 中保留了可供开发参考的实现和配置。它们与服务器上新课题的空目录相互独立。通用资料在 `misc/` 和 `atlas/`，按需使用 `./bin/cloud atlas search "patch pooling" --top 5` 检索。项目文献和通用资料分别计数。

## 本地课题与 GitHub 同步

在服务器的框架仓库中运行以下命令。新课题无需预先填写研究方向、下载数据、创建文献库或运行实验。

```bash
project="$HOME/home/hema-agy"
./bin/rh --project "$project" status
./bin/cloud refresh --project "$project"
./bin/cloud check
git status -sb
```

刷新只重建 `snapshot/`。导出器从课题读取活动记录。原始图像、权重、凭据和审批历史留在服务器。课题具备自己的顶会数据库后，可以给刷新命令加 `--atlas` 重建通用检索库。开发代码通过 Git 提交，课题快照和交接稿由服务器的 `rh hub` 配置同步。

云端复核时，以当前分支的快照为准。按委托将交接稿提交到 [review/](review/)，由研究员转交。服务器保留审批权。更多约定见[接力说明](../../../docs/RELAY.md)。
