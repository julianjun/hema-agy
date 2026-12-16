# 接管已有目录（adopt）细则

`rh init` 在目录非空时只做**扫描与分类**，结果写入：

- `.research/adoption_plan.json`（机器可读）
- `research/ADOPTION_PLAN.md`（给人看）

## 分类规则

| 类别 | 典型对象 | 动作 | 理由 |
|---|---|---|---|
| move | 根目录的 `.md/.txt/.pdf/.docx`、图片、零散日志 | 移到 `research/notes/legacy/` 或 `research/figures/legacy/` | 纯文档，移动不影响代码 |
| register | `*.pt *.pth *.ckpt *.safetensors *.h5 *.onnx`、`data/` `datasets/` 等 | **不动**，登记到 `.research/artifacts.json` | 大文件/数据，移动会破坏路径，删除不可逆 |
| import | `outputs/ runs/ logs/ wandb/ lightning_logs/` 等运行输出目录 | **不动**，登记为 `legacy` 实验（尝试读取其中的 metrics） | 让历史实验出现在账本和看板里 |
| review | 根目录 `.py/.sh`、配置文件、嵌套 git 仓库 | 不动，生成一个给 Sol 的整理任务 | 代码移动会破坏 import 和相对路径，必须人工把关 |

## 执行与回滚

```bash
rh init --apply-plan       # 人类在终端执行；git 仓库内使用 git mv
rh init --undo-adoption    # 按 adoption_log 反向移动（登记与 legacy 记录保留）
rh init --rescan           # 目录又被弄乱后重新扫描
```

## 接管后常见的第二步

1. `rh exp list`：确认 legacy 实验都在；对有价值的旧实验补 `rh exp close … --conclusion`（写下当时得出的结论）。
2. 为 review 任务（Sol）写清楚“哪些脚本是训练入口、哪些是临时脚本”，再批准。
3. 把旧笔记里**仍然有效**的结论提炼进 `research/shared.md`，其余留在 legacy。
