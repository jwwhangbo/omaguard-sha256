![Omaguard](assets/omaguard.png)

在 Omarchy 状态栏中管理 WireGuard 隧道的客户端

[English](../README.md) · [한국어](README.kr.md) · [日本語](README.jp.md) · **简体中文** · [繁體中文](README.zh-TW.md) · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · [Dansk](README.da.md)

## 安装

运行以下命令，从 GitHub 安装并启用 Omaguard。

```sh
omarchy plugin add https://github.com/jwwhangbo/omaguard.git --enable
```

### 依赖项

Omaguard 需要 `wireguard-tools`。如果尚未安装，可用左键或右键单击状态栏图标并选择 **安装 wireguard-tools**，也可以运行以下命令。

```sh
omarchy pkg add wireguard-tools
```

如果 WireGuard 配置中有一行以 `DNS =` 开头，`wg-quick` 会使用 `resolvconf` 命令应用该 DNS 设置。如果没有这个命令，请安装 `openresolv`。如果系统使用 `systemd-resolved`，请改为安装 `systemd-resolvconf`。

## 功能

- **在状态栏快速连接。** 左键点击 Omaguard 图标可连接或断开已保存的隧道。右键点击可查看隧道详情。
- **管理隧道配置。** 点击 **+** 导入可读取的 `.conf` 文件，或选择**从 /etc/wireguard 导入**，经管理员授权后浏览系统配置。文件名将用作接口名称。点击 **−** 删除所选配置，若隧道仍处于连接状态则先断开。**刷新**会重新加载已保存的配置并检查当前连接状态。
- **可选的活动隧道计数。** 在详情面板的齿轮菜单中启用**显示已连接的隧道数量**，也可以运行 `omarchy bar set jwwhangbo.omaguard showActiveCount true --json`。
- **实时流量和握手统计。** 在流量面板中选择**安装助手**，并完成管理员授权。详情面板显示所选隧道的最近一次握手，并绘制最近 60 秒所有对端的合计流量。

<div align="center">
    <img src="assets/quick-connect-panel.png" width="48%" alt="快速连接面板"/>
    <img src="assets/popup-panel.png" width="48%" alt="隧道详情"/>
</div>

Omaguard 将导入的配置和密钥保存在 `${XDG_DATA_HOME:-$HOME/.local/share}/omaguard/profiles/`，仅所有者可访问。安装统计助手后，连接和断开仍需管理员授权。Omaguard 将获准的配置复制到 `/run/omaguard/`，以 root 为所有者，并将此副本交给 `wg-quick`，断开时也使用同一份副本。对于内容完全相同的配置，可以记住钩子警告的选择。请只启用来源可信的配置。

## 现有隧道与开机连接

正在运行的 `wg-quick@NAME.service` 实例会出现在两个菜单中，并通过 systemd 连接或断开。对于其他正在运行的 WireGuard 接口，选择其配置并点击**配对隧道**。配对会保持现有连接并保存断开时使用的配置。请使用启动该接口时的配置。

**开机时自动连接**会启用或禁用 `wg-quick@NAME.service`，设置从下次开机起生效，独立于当前连接。启用导入的配置时，Omaguard 会按需在 `/etc/wireguard/NAME.conf` 创建仅 root 可访问的副本。若已有不同的系统配置，则保留原配置。关闭开机连接后，仍可在以后使用该系统配置。

## 更新与卸载

更新从 GitHub 安装的插件

```sh
omarchy plugin update jwwhangbo.omaguard
```

禁用或卸载插件前，请先断开活动隧道，让 `wg-quick` 清理路由并执行断开钩子。

从状态栏移除小组件

```sh
omarchy plugin disable jwwhangbo.omaguard
```

卸载插件

```sh
omarchy plugin remove jwwhangbo.omaguard
```

已保存的配置仍在数据目录中。备份所需配置后，可以从该目录删除。

如果安装了可选的系统助手，请一并移除助手及其 Polkit 操作。

```sh
sudo rm /usr/local/libexec/omaguard-metrics /usr/share/polkit-1/actions/io.github.jwwhangbo.omaguard.metrics.policy
```

## 美术资源

随附的 SVG 供非商业用途使用，显示时会按状态栏当前主题着色。它采用独立于源码许可证的使用条款。“WireGuard”及其标志是 Jason A. Donenfeld 的注册商标。Omaguard 是独立开发的。
