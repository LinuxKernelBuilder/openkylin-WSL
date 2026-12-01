# Actions 运行手册

在仓库的 Actions 页选择 **Build and test WSL**。手动入口按版本、架构、配置和输入来源生成实际矩阵，空组合会退出。PR 验证和手动运行使用标准 GitHub 托管运行器。功能是否在当前提交通过，以该提交的 Jobs 和产物为准。

## 从输入到候选版

| 事件 | 运行内容 | 可核验的结果 |
| --- | --- | --- |
| 提交 PR 或合并 master | ShellCheck、actionlint、CLI 检查、原生 Linux 构建、打包后账户测试、Windows x64 实装 | 各作业日志、镜像、软件包及许可证清单、构建信息、Windows 报告 |
| 每六小时或手动检查上游 | 验证两个套件、三个 pocket 的签名及索引摘要，读取官方发行目录、关联 RootFS 预发布资产、微软 WSL 发版和内核提交 | upstream-state 快照。与上次成功观察相比有变化时构建受影响的套件 |
| 每周 | 从相同未压缩镜像对比三个压缩等级，固定两个线程，每档三次取中位数。另生成仓库运行及下载报告 | benchmark.json、engineering-report |
| 每月 | 分别对固定上游输入和 Nile 软件包配方独立构建两次，使用提交时间统一归档时间戳，比较摘要及 tar 成员 | repeat.json、packages-repeat.json，含变化类别与前 30 个路径 |
| 候选标签 `wsl-vX.Y.Z-rc.N` | 在环境审批后，核对 Windows 测试摘要、已知较新的安全仓库版本、Critical 匹配、签名与证明，复验草稿附件 | 公开的 prerelease、公开下载地址、摘要复核及新 Windows 运行器实装 |
| 正式标签 `wsl-vX.Y.Z` | 选择该版本编号最高的公开 RC，核对该 RC 成功运行记录、签名、同一源码提交与文件摘要，复用已实测镜像，更新 Manifest 地址并重新签名 | 正式版草稿，由维护者审阅并公开 |
| 默认分支构建失败 | 归类签名、网络、依赖、软件包及磁盘错误，按工作流复用已有故障工单 | 原始失败状态、Job Summary、指向本次运行的 Issue |

计划任务由 GitHub 在默认分支上运行。仅推送 PR 分支不会启用定时任务。上游快照只记录新版本或索引变化，更新固定镜像摘要需要维护者核对来源。每周 Dependabot 可为 Actions 和构建器基础镜像建议更新。

## 权限与启用条件

- 普通构建只需读取仓库，故障工单工作流仅处理本仓库默认分支的失败事件。它使用 GitHub 事件中的编号和运行链接，不下载或执行失败作业的代码。
- **Pages** 的工程报告可直接从 Actions 下载。要公开网站，仓库维护者须在 Settings → Pages 选择 GitHub Actions，再设置仓库变量 `ENABLE_ENGINEERING_PAGES=true`。站点从 GitHub API 列出真实运行记录和已公开的 Release。尚无发行版时显示空状态。
- **发布** 使用 `release` 环境。在仓库 Environments 中配置至少一名 required reviewer。工作流先核对环境保护规则和默认分支提交历史。仓库设置独立于本 PR，仍须核实。分发前需审核上游许可证、漏洞匹配和缺少公告覆盖的软件包。
- **上游触发** 可由同仓库的手动 API 调度或定时观察启动。关联 RootFS 项目保持原有发布接口。设计中的组织级共享工作流、GitHub App、Projects 和自托管机器需另行部署。
- **复现与性能** 应对照 runner 类型、镜像输入、压缩设置、包版本和提交。周期测量记录实际数据。首次基线及托管环境波动不足以推导长期性能提升。
- **安全报告** 使用 Gitleaks 检查工作树，使用 Grype 检查候选版 SBOM。软件包版权报告区分可解析标签、需阅读版权文件及未找到声明。扫描报告和许可证标签都需要人工判读。

## 核验已公开的发行附件

在装有 Cosign 3、GitHub CLI 和 GNU sha256sum 的 Linux 环境中，从 Releases 页面选定实际存在的标签，下载该版本的全部附件。在附件目录运行以下命令，输入与下载页相同的标签。先按工作流身份验签，再核对文件及镜像来源。

```bash
read -rp 'Release tag: ' tag
repo=LinuxKernelBuilder/openkylin-WSL
cosign verify-blob --bundle SHA256SUMS.sigstore.json \
  --certificate-identity "https://github.com/$repo/.github/workflows/release.yml@refs/tags/$tag" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com SHA256SUMS
sha256sum --check --strict SHA256SUMS
gh attestation verify openkylin-huanghe-amd64.wsl --repo "$repo" \
  --signer-workflow "$repo/.github/workflows/release.yml" --source-ref "refs/tags/$tag"
```

## 50 项方案的落地范围

| 编号 | 实现或边界 |
| --- | --- |
| 01–03 | 监控发行目录、签名软件包索引和 TLS 下载。安全 pocket 单独纳入对比 |
| 04–05 | 允许指定 HTTPS 镜像，固定资产有校验门禁。安全索引变更可触发构建，输出逐包版本差异和已签名索引日期。最快镜像自动排名和公告到补丁的逐条关联待实现 |
| 06–08 | 比较微软 WSL 发版、内核提交及上游 RootFS 资产。Dependabot 维护 Actions、Docker 的更新 PR；新的发行版和 RootFS 指纹需另行审阅 |
| 09–13 | 根据输入选择受维护组合、原生双架构、并行构建以及按套件触发。纯文档 PR 运行静态检查、单元测试和敏感信息扫描 |
| 14–18 | 复用固定摘要 RootFS，清理 APT 缓存、身份和运行状态；月度比较字节差异。固定摘要的 keyring、修复包和 RootFS 可用 Actions Cache，复用前重新验算。通用 APT 二进制包缓存、GHCR 组织工具链、可复现发行保证待验证 |
| 19–23 | ShellCheck、actionlint、CLI 拒绝用例、chroot 及打包后容器测试，安装运行并卸载测试包。未引入的静态检查工具不计入通过项目 |
| 24–26 | Windows x64 实际安装、systemd PID 1 及瞬态服务验证。Windows ARM64 使用独立托管机探测 WSL 2 系统内核，成功才进行实装测试，无法启动将写明 UNAVAILABLE。跨发行版升级路径待验证 |
| 27–30 | 记录构建耗时、体积、包数、压缩对比、连续重启和运行报告。历史稳定版基准、GPU、长时间压力以及磁盘和网络吞吐尚缺覆盖 |
| 31–34 | 候选版漏洞匹配报告、工作树敏感信息扫描、CycloneDX SBOM、逐包版权声明线索 |
| 35–38 | 标签工作流申请 GitHub 签名来源证明，固定 Action 提交，生成 SHA-256 清单。标签工作流使用 Cosign 对清单进行无密钥签名并按工作流身份验证 Sigstore bundle。本 PR 不触发标签签名 |
| 39–43 | 定时按变化验证、PR Testing 产物、标签候选、环境门禁、GitHub 自动变更说明及公开 RC。Stable 草稿复用同一提交的已验签 RC 镜像，公开发布由维护者审核 |
| 44–45 | 生成静态工程报告和带实际 SHA-256 的官方格式 manifest，仅列经过门禁的候选架构 |
| 46–50 | 失败分类、同类工单复用、Dependabot 更新 PR、构建产物自动过期和周报。尚未部署通用自动修复、主动删除仓库缓存或组织级统计 |
