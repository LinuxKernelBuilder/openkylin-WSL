# openKylin on WSL 2

从 openKylin 签名软件源制作根文件系统，打包为可双击安装的 `.wsl` 和可供 `wsl --import` 使用的 `.tar.gz`。两种扩展名对应相同内容。首次启动时自行创建普通用户和密码，WSL 启用 systemd。

[English guide](docs/README.en.md) · [软件源、签名与安全说明](SECURITY.md) · [各提交的实际测试结果](../../actions/workflows/build.yml)

## 构建范围

| 系统 | 架构 | 输入 | 自动验证 |
| --- | --- | --- | --- |
| 3.0 Huanghe | AMD64 | 签名 APT 软件源，minbase 加 WSL 必需包 | Linux 构建、WSL 2 安装及导入 |
| 3.0 Huanghe | ARM64 | 同上，原生 ARM64 构建机 | Linux 构建；Windows ARM64 待实测 |
| 2.0 Nile | AMD64 | 关联仓库 v1.1.0 固定摘要的 RootFS | Linux 校验、WSL 2 安装及导入 |
| Yangtze | AMD64 | 原有 Multistrap 配置 | 历史入口，独立于新版流程 |

表内列出工作流覆盖的检查。请打开相应提交的 Actions 记录确认是否通过。版本取自签名发行元数据及镜像内 `os-release`。上游提供更多架构的软件包，当前矩阵只列出本项目配置的组合。

## 在 Windows 安装

1. 在 Windows PowerShell 运行 `wsl --version`。原生包要求 WSL 2.4.4 或更高版本，可用 `wsl --update` 更新。
2. 从对应提交的 Actions 产物，或维护者已发布的 Release，下载同一组镜像和 `SHA256SUMS`。在下载目录运行以下命令，把输出与清单中同名文件的 64 位摘要逐字核对。
3. 校验一致后安装，按首次启动提示输入用户名和新密码。以 3.0 AMD64 为例。

```powershell
Get-FileHash .\openkylin-huanghe-amd64.wsl -Algorithm SHA256
Get-Content .\SHA256SUMS
wsl --install --from-file .\openkylin-huanghe-amd64.wsl
wsl -d openKylin
```

账户 UID 为 1000，可使用 `sudo`。进入 Linux 后运行 `id`、`ps -p 1 -o comm=` 和 `sudo apt update` 分别检查默认用户、systemd 和软件源。

### 使用 tar 导入

选择新的发行版名称和存放虚拟磁盘的空目录。导入方式若未自动运行首次初始化，可用 root 调用相同的交互程序。

```powershell
Get-FileHash .\openkylin-huanghe-amd64.tar.gz -Algorithm SHA256
mkdir C:\WSL\openKylin-import
wsl --import openKylin-import C:\WSL\openKylin-import .\openkylin-huanghe-amd64.tar.gz --version 2
wsl -d openKylin-import -u root -- /usr/lib/wsl/openkylin-oobe
```

在支持的 WSL 版本中，运行 `wsl --manage openKylin-import --set-default-user 你的用户名`。旧版可在发行版内以 root 编辑 `/etc/wsl.conf`，保留已有 `[boot]`，添加 `[user]` 段与 `default=你的用户名`。运行 `wsl --terminate openKylin-import` 后重新进入。

## 自行构建

需要 Bash、Docker 和与目标架构相同的 Linux Docker 引擎。Docker Desktop 使用其 Linux 虚拟机。每次构建创建一个容器，所有软件包安装和根文件系统修改都在容器内完成。输出目录必须为新目录。

```bash
./build-wsl.sh --suite huanghe --arch amd64 --output dist-huanghe
./build-wsl.sh --suite nile --arch amd64 --source upstream --output dist-nile
(cd dist-huanghe && sha256sum -c SHA256SUMS)
```

ARM64 原生机器可将第一条的 `--arch` 改为 `arm64`。可用 `--mirror https://mirrors.hust.edu.cn/openkylin` 指定镜像站。所有镜像站使用同一套签名和摘要检查。每套产物包含双格式镜像、SHA-256 清单及 CycloneDX 软件包清单。

## 历史构建

在单独的兼容 Linux 环境内，从仓库根目录按原方式运行 `bash build.sh`，再运行 `sudo tar -cf yangtze-rootfs.tar -C /yangtze-rootfs .`。旧脚本需要 root 权限，会在该环境安装 Multistrap 并写入固定目录。历史软件源、密钥及工具的可用性需自行核实。

## 项目来源

原项目参考 [deepin-docker](https://github.com/BLumia/deepin-docker) 及 [WSL 默认用户设置资料](https://blog.csdn.net/qq_37085158/article/details/131041223)。新版打包遵循[微软自定义 WSL 发行版规范](https://learn.microsoft.com/windows/wsl/build-custom-distro)。
