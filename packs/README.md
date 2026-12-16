# 可选领域包

默认安装只启用通用技能和经验。对已经初始化的课题，在课题目录运行 `rh pack list` 查看名称，`rh pack apply <名称>` 启用。安装时也可传 `--scope project --pack <名称>`。所有引用都按课题隔离。重复应用保留人工改写的文件。

每个包独占一个小写短横线目录。目录名与 `pack.json` 的 name 一致。给出 title、version、description、depends_on、leak_terms、docs 和 venues。依赖按顺序应用，不允许循环。每个包附 README.md。docs 只能列出包内相对路径，复制到课题的 research/packs/ 对应目录。可选的 desk.json 也须列入 docs，包含 title、description 和 sections。每节使用 title、caption、description、rows。每行使用 title、text，可附 detail 和 https 链接 url。看板把这些材料折叠显示，草案写清未运行状态。

领域经验放入 playbook/，格式见仓库的经验库说明。leak_terms 列入可能污染其他课题的专用词、别名和缩写。提升到共享库前同时检查正文、标签、来源和元数据。已经安装的领域包条目不允许直接提升。去掉领域名也成立、在两类任务有证据支持的经验才适合另写通用版本。venue 政策中的 pain_evidence 只为判断实际后果提供依据。借鉴算法另查独立白名单。

建包时先在临时课题安装两次，核对本地配置及复制文件不变。运行 `rh playbook lint` 和完整测试。通用层无需加载包，旧课题已有材料仍由课题保存。
