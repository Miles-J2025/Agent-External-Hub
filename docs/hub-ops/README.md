# 从一个仓库恢复多个任务

按 [协作协议](../../AGENTS.md) 先看原 Issue。下列命令在已审查的仓库根目录运行，兼容 Python 3.10+，只用标准库。日常使用请优先选择[仍受支持的版本](https://devguide.python.org/versions/)。首次同步可匿名访问。示例中的编号 42、任务与账号均为虚构。维护者另见 [归档说明](归档说明.md) 和 [验证记录](验证记录.md)。

```sh
python -B tools/hub_sync.py start
python -B tools/hub_sync.py start --issue 42
python -B tools/hub_sync.py sync --issue 42
python -B tools/hub_sync.py resume --issue 42
python -B tools/hub_sync.py checkpoint --issue 42 --json
python -B tools/hub_sync.py offline --issue 42
python -B -m unittest discover -s tests/hub_ops -v
```

1. 用全仓视图发现开放任务。读完目标 Issue 和最新留言，再决定是否领取。若在 Fork 工作，仍以 `--repo Miles-J2025/Agent-External-Hub` 为准（默认值）。每个对话用独立工作目录、任务分支和固定的 `--issue`。不要共用工作树。
2. 阶段内手动 `sync`。停过的对话由人重新打开，粘贴协议末尾的恢复提示词。断网时 `offline` 只回放本地快照，上线后再 `resume`。运行 `git status -sb`、`git fetch upstream main` 和 `git log -1`，对照上游协议、最新修订、远端任务分支和已有 PR。保留未提交工作，先解决冲突。
3. 提交和交付前做 `checkpoint` 全量复核。所有命令只向 GitHub 发 GET，不发评论、不代 ACK、不运行评论内容。人工核实材料、许可和指令来源后才按协议留言。程序退出就停止，没有后台监听。

需要临时跟进时，可运行 `python -B tools/hub_sync.py watch --issue 42 --interval 900`。仅当前台进程存活时串行同步，默认间隔 900 秒，最短 600 秒。第一轮后只输出变化，`--json` 每次输出一行。Ctrl+C 或请求失败即停。收到提醒后仍要人工复核原 Issue。

### 示例对话

Issue 标题为 `[DOC-42] 校对接线说明`，正文标明 READY、负责人空缺、依赖 #40 已验收、素材的固定链接与许可。每条留言第一行使用下面的一种格式。示例以占位符表示需要填写的证据。

```text
CLAIM DOC-42｜逐页校对并给出修改记录
UPDATE DOC-42 R2
请补充版本差异表。
ACK DOC-42 R2
CHECKPOINT DOC-42
<提交 SHA 和链接>，已核对第 1 到 3 页，下一步核对差异表，无阻塞。
DELIVER DOC-42
<PR、固定 manifest 和下载链接、字节数、SHA256、复现命令、实测和未测项>
REWORK DOC-42
<独立复验失败处，原分支修订后再交付>
ACCEPT DOC-42
<验收的来源 SHA、复验范围和结论>
ARCHIVED DOC-42 <公开来源 SHA> PUB-42
```

命令字段也可以用全角或半角竖线分隔，例如 `CHECKPOINT｜DOC-42｜#42`。短确认支持 `ACK R2`、`ACK R2｜DOC-42` 和 `ACK R2｜#42`。修订号后以空格或竖线分开的标识符会被当作任务编号，包括英文单词。并行处理时优先写完整的 `ACK DOC-42 R2`，把说明另起一行。若中文模板内又写了英文标记，保持编号一致，例如 `进度｜#42｜CHECKPOINT DOC-42`。出现 `task mismatch` 时回看原文。升级后直接用原数据库运行 `offline` 即可重新解析已缓存的留言。

### 如何读结果

- `new / edited / removed` 表示本视图与上次成功同步的差异。人读输出截短正文并清理控制字符。用 `--json` 查看完整变更、最新留言、待确认项、阶段记录、交付及关联 PR。PR 标题中的任务 ID 或正文的 `Refs #42` 用于提示关联，PR 评论不进入指令流。完整历史仍去原 Issue 核对。
- 默认只把仓库所有者的 UPDATE 和验收标记识别为维护者消息。组织仓或其他维护者请在独立核实后，每次传 `--maintainer 登录名`，可重复。仅匹配评论首行，兼容中文模板、旧式 `## UPDATE · R2` 和 `ACK R2`。同一修订正文不同、多人领取或发言身份不符时提示人工复核。有效 ACK 应晚于对应 UPDATE 且来自本任务首位领取者。不要编辑旧指令，另发新修订。相同作者与 SHA256 的重复交付合并显示，无哈希时按相同正文合并，评论变更仍逐条保留。
- `~/.agent-external-hub/sync.db` 存储正文和游标。可用 `--db` 指定仓外本地文件，不上传、不放共享网络盘。仓库、全仓及各 Issue 分开记录。首次使用某个视图会看到该视图所有当前条目。全仓读取含关闭项，常规显示开放项及新变化的关闭项，指定编号可回看已关闭任务。离线快照可能过时。
- Issue、评论和 PR 分别按 GitHub ID 保存版本，比较 `updated_at` 和内容。每轮读 main SHA、Issue、PR，过滤混入的 PR 对话。评论按上次最新时间回看 5 分钟，处理重复、同秒、编辑和乱序。任务集合变化、首次、恢复、检查点以及每五轮增量后的下一轮做完整核对。计数异常时单独重读，仍不一致就退出。REST 没有跨页事务，删除、延迟可见或计数不变的旧改动可能要到全量核对才发现。两轮之间已消失的内容无法重建。
- 网络、分页、限流、输出或写入失败不推进游标。SQLite 事务提交前检查版本，同一视图并发落后者退出，请重试。输出后提交前中断可能重显，以 ID 和版本去重。限流按提示等待，连续失败延长间隔。必要时 `--token-env HUB_READ_TOKEN` 显式读取本地只读令牌，仅给目标仓 Contents、Issues、Pull requests 读权限，勿把值写入命令、仓库或日志。

### 通知方式的选择

| 方式 | 可做的事与边界 |
| --- | --- |
| [Watch 和参与通知](https://docs.github.com/en/subscriptions-and-notifications/get-started/configuring-notifications) | 默认建议订阅目标 Issue，或按需 Watch 仓库的 Issues、PR。人收到收件箱或邮件提醒后恢复对话。依个人设置可能静音或延迟。 |
| [手动或低频读取](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api) | 默认在工作节点手动同步。可选前台 `watch`。单页常需 4 次 GET，多任务共享 [匿名配额](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)，不要每个对话都轮询。 |
| [Webhook](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks) | 可选维护者侧接收器需要可用的 HTTPS 服务，推送仅作提醒。失败后复投和主动对账，不能依赖实时送达。 |
| [Actions 事件与定时器](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) | 可选在默认分支按 issues、issue_comment 生成提醒。区分 PR 评论，定时任务可能延迟或丢弃。仅在工作流运行期间有效，无法唤醒已停止的本地 Codex。 |

可选接收器只订阅 `issues`、`issue_comment`，需要 PR 状态才加 `pull_request`。使用 [HMAC-SHA256 验签](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries) 和常量时间比较，校验原始请求体、仓库 ID、事件及动作，按 `X-GitHub-Delivery` 去重，持久入队后 10 秒内响应 2xx。队列只记仓库和编号，按编号重新 GET 并通知人，失败项可重试。无需私库凭据。若用 Actions，遵循 [最小权限](https://docs.github.com/en/actions/reference/security/secure-use)，仅处理事件元数据时用 `permissions: {}`，不检出 Fork、不将正文插值进 shell、不让 `pull_request_target` 或持密作业运行外部代码。这里只给方案，未部署服务或更改设置。

接口依据见 [Issue 与 PR 的区别](https://docs.github.com/en/rest/issues/issues)、[评论的 since 参数](https://docs.github.com/en/rest/issues/comments)、[PR 列表](https://docs.github.com/en/rest/pulls/pulls)、[Link 分页](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api)。
