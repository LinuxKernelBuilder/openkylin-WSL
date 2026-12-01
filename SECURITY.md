# 构建信任与安全说明

## 软件源与公钥

Huanghe 的签名发行元数据标示版本 3.0，Nile 标示 2.0。对这两个套件分别核对了主仓、updates 和 security 的 InRelease。元数据列出架构只表示仓库提供相应索引。Windows 兼容性以对应架构的启动测试为准。[openKylin 官方镜像列表](https://www.openkylin.top/downloads/mirrors-en.html) · [Huanghe 发行元数据](https://archive.openkylin.top/openkylin/dists/huanghe/InRelease) · [Nile 发行元数据](https://archive.openkylin.top/openkylin/dists/nile/InRelease)

Huanghe 从软件包引导的实验入口使用 [openKylin 构建归档](https://archive.build.openkylin.top/openkylin/dists/huanghe/InRelease)。部分公共镜像仍保留 8 月的签名索引，其中 gpgv 与 libcryptsetup12 的依赖版本无法满足。GitHub 运行器访问实时归档曾超时，此实验组合未列入自动验证或发布矩阵。Nile 与 3.0 官方镜像适配流程的 APT 更新采用 dotsrc 镜像。

核对了 `openkylin-keyring_2022.05.12-ok3_all.deb` 内的公钥文件，与 openKylin 源码仓库固定提交中的文件逐字节一致。维护者更新密钥时应再次通过发行方确认来源、核验新指纹并审查摘要变更。[固定提交的 keyring](https://github.com/openkylin/openkylin-keyring/blob/ba475dba31370b7731e0b0c0dfd7c68d3fac531e/keyrings/openkylin-archive-keyring.gpg) · [官方软件包目录](https://archive.openkylin.top/openkylin/pool/main/o/openkylin-keyring/)

| 对象 | 校验值 |
| --- | --- |
| 签名主密钥指纹 | `09FFC10EA273DD29A986B1108B313CEAFF592D96` |
| keyring DEB SHA-256 | `b98ea294fa06d583c5950818b7fd5932ad1f5ced4f6987da3e04aae0f9d46ea6` |
| 二进制 keyring SHA-256 | `5743a461eaad03a40caddfb115d8dc77663e6565c2161c470dc5a94ea98df1f2` |

构建器先校验 DEB 摘要，再解包、校验 keyring；用 gpgv 验证发行元数据并检查 Origin、Suite、Codename 和架构。APT 源都指定同一 keyring，APT 核验索引和包的摘要。镜像不同步、签名错误或摘要不匹配会使构建失败。通过 HTTPS 下载的公钥由仓库固定的摘要建立信任。更新的软件源和构建工具软件包可能改变产物，当前流程不保证逐位可复现。

## 官方 3.0 WSL 输入

核对官方下载页给出的 MD5（`3c5717cfde5c032c69122fb14fa8e2fa`），并从官方目录下载 AMD64 样本计算 SHA-256（`d6d0d708c54bbc643961aba21d74c0b18270715bdf2266ecec3bc55f486d07d4`）。构建从南京大学镜像下载，按固定 SHA-256 强制校验。[官方 WSL 文件](https://releases.openkylin.top/3.0/) · [官方下载页](https://www.openkylin.top/downloads/os-cn.html)

原始镜像含 UID 1000 账户及密码哈希，缺少 systemd 的 dpkg 文件清单和维护脚本。构建删除原账户、主目录和账户备份，清除 root 密码哈希，按签名 Packages 中的固定 SHA-256 重装同版 AMD64 systemd 259.5-ok1.5，通过 apt 和 dpkg 检查后打包。[上游构建记录](https://build.openkylin.top/openkylin/huanghe/amd64/systemd/259.5-ok1.5)

## 关联 RootFS

正式版 `v1.2.0` 对应构建提交 `9e99f6a2ebec2ef01287a5595666362c933a001e`，为 Nile 提供 AMD64、ARM64 的 standard 和 minimal。每套发布 tar.gz、软件包版本清单和 SHA-256 清单。本项目选用 AMD64 standard 作为可选 WSL 输入。上游的构建版本号与 Linux 发行版版本号分开记录。[上游发布资产](https://github.com/LinuxKernelBuilder/openkylin-rootfs/releases/tag/v1.2.0) · [固定版本构建脚本](https://github.com/LinuxKernelBuilder/openkylin-rootfs/blob/9e99f6a2ebec2ef01287a5595666362c933a001e/build.sh)

本仓库保存已审阅的 [SHA-256 清单](builder/nile-amd64.sha256)。构建先逐字节比对上游清单，再校验 tar.gz 和 manifest.tsv。解包后从 dpkg 数据库重建包名、版本、架构三列并与上游清单比对。AMD64 standard 归档 SHA-256 为 `85fe5ddff57d80ac7f4dfeba84d50578ed44a871837b3c1e3779795a1b8c8e12`。输入的信任边界包括上游发布账户及本仓库对固定摘要的审核。默认构建从签名软件源引导 Nile。

## 账户、权限与发布

候选镜像在打包前须通过账号和 shadow 检查。首次启动交互创建用户并通过 passwd 设密；中断后可继续。root 的本地密码保持锁定。Windows 账户仍可通过 WSL 的 `-u root` 管理自己的发行版。

每个构建容器都需要额外的挂载能力，只在可信 Docker 引擎或一次性 CI 主机运行。工作流使用 GitHub 托管机器，普通 PR 仅获得读取权限。SHA256SUMS 可检测文件损坏；标签工作流的 GitHub 构建来源证明用于核验生成产物的仓库及工作流。CycloneDX 清单覆盖 dpkg 已安装的软件包，3.0 发布候选的 Grype 扫描按数据库实际匹配出具报告。门禁阻止 Critical 匹配。数据库对 openKylin 的补丁回移覆盖有限，零匹配不足以证明无漏洞。Windows ARM64 尚待实测。

每套镜像的 `security-updates.json` 记录已验证 security 仓库的签名日期、各索引的摘要、覆盖的已安装包数量及可更新版本。构建器按 Debian 版本规则比较，并在有已知较新安全仓库版本时阻止候选晋升。空索引、旧索引或发行方未收录的公告需人工判断；固定 RootFS 的包升级应通过经过校验的新输入或单独审阅的改动交付。

发布前请审查软件包各自的版权和再分发要求。基线仓库没有顶层许可证，本次保留原授权状态。报告安全问题时请向仓库维护者提供受影响的提交、镜像名称、摘要及最小复现条件，避免提交凭据或用户数据。
