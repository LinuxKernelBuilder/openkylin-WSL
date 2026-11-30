# 构建信任与安全说明

## 软件源与公钥

Huanghe 的签名发行元数据标示版本 3.0，Nile 标示 2.0。对这两个套件分别核对了主仓、updates 和 security 的 InRelease。元数据列出架构只表示仓库提供相应索引。Windows 兼容性以对应架构的启动测试为准。[openKylin 官方镜像列表](https://www.openkylin.top/downloads/mirrors-en.html) · [Huanghe 发行元数据](https://archive.openkylin.top/openkylin/dists/huanghe/InRelease) · [Nile 发行元数据](https://archive.openkylin.top/openkylin/dists/nile/InRelease)

Huanghe 默认使用 [openKylin 构建归档](https://archive.build.openkylin.top/openkylin/dists/huanghe/InRelease)。部分公共镜像仍保留 8 月的签名索引，其中 gpgv 与 libcryptsetup12 的依赖版本无法满足。Nile 默认采用 dotsrc 镜像。

核对了 `openkylin-keyring_2022.05.12-ok3_all.deb` 内的公钥文件，与 openKylin 源码仓库固定提交中的文件逐字节一致。维护者更新密钥时应再次通过发行方确认来源、核验新指纹并审查摘要变更。[固定提交的 keyring](https://github.com/openkylin/openkylin-keyring/blob/ba475dba31370b7731e0b0c0dfd7c68d3fac531e/keyrings/openkylin-archive-keyring.gpg) · [官方软件包目录](https://archive.openkylin.top/openkylin/pool/main/o/openkylin-keyring/)

| 对象 | 校验值 |
| --- | --- |
| 签名主密钥指纹 | `09FFC10EA273DD29A986B1108B313CEAFF592D96` |
| keyring DEB SHA-256 | `b98ea294fa06d583c5950818b7fd5932ad1f5ced4f6987da3e04aae0f9d46ea6` |
| 二进制 keyring SHA-256 | `5743a461eaad03a40caddfb115d8dc77663e6565c2161c470dc5a94ea98df1f2` |

构建器先校验 DEB 摘要，再解包、校验 keyring；用 gpgv 验证发行元数据并检查 Origin、Suite、Codename 和架构。APT 源都指定同一 keyring，APT 核验索引和包的摘要。镜像不同步、签名错误或摘要不匹配会使构建失败。通过 HTTPS 下载的公钥由仓库固定的摘要建立信任。更新的软件源和构建工具软件包可能改变产物，当前流程不保证逐位可复现。

## 关联 RootFS

上游 `v1.1.0` 是预发行版，提供 `openkylin-rootfs-amd64.tar.gz` 和 `openkylin-rootfs-arm64.tar.gz`。对应的构建脚本选择 Nile，包含 proposed 与第三方源。此处只接入已检查的 AMD64 文件，下载后先校验 SHA-256，再解包，替换镜像内的源并运行严格 APT 更新。根文件系统中的既有软件包继承自上游构建，更新源配置不会重新认证这些文件。[上游构建脚本](https://github.com/LinuxKernelBuilder/openkylin-rootfs/blob/6e38dca2cddf21fab7fa48a35a63a0fdc3014ca8/build.sh) · [上游发布资产](https://github.com/LinuxKernelBuilder/openkylin-rootfs/releases/tag/v1.1.0)

AMD64 输入的项目固定摘要为 `ec8508c53f7ceaed42aca63c1d3f1e275cd75f93606c283db1fae9a03552c8cf`。这是本项目对下载样本的 SHA-256 固定值。上游该次发布未提供独立签名或 SHA-256 清单。默认 Huanghe 路径直接由签名软件源引导。

## 账户、权限与发布

候选镜像在打包前须通过账号和 shadow 检查。首次启动交互创建用户并通过 passwd 设密；中断后可继续。root 的本地密码保持锁定。Windows 账户仍可通过 WSL 的 `-u root` 管理自己的发行版。

每个构建容器都需要额外的挂载能力，只在可信 Docker 引擎或一次性 CI 主机运行。工作流使用 GitHub 托管机器，普通 PR 仅获得读取权限。SHA256SUMS 可检测文件损坏；标签工作流的 GitHub 构建来源证明用于核验生成产物的仓库及工作流。CycloneDX 清单覆盖 dpkg 已安装的软件包，漏洞扫描与 Windows ARM64 实测尚未纳入此门禁。

发布前请审查软件包各自的版权和再分发要求。基线仓库没有顶层许可证，本次保留原授权状态。报告安全问题时请向仓库维护者提供受影响的提交、镜像名称、摘要及最小复现条件，避免提交凭据或用户数据。
