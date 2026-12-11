![omaguard logo](readme/assets/omaguard.png)

A wireguard wrapper client for omarchy

[한국어](readme/README.kr.md) · [日本語](readme/README.jp.md) · [简体中文](readme/README.zh-CN.md) · [繁體中文](readme/README.zh-TW.md) · [Español](readme/README.es.md) · [Português (Brasil)](readme/README.pt-BR.md) · [Dansk](readme/README.da.md)

## Install

Run this command to install and enable Omaguard from GitHub.

```sh
omarchy plugin add https://github.com/jwwhangbo/omaguard.git --enable
```

### Requirements

Omaguard needs the Omarchy shell, Python, Polkit with Omarchy’s desktop authentication agent, and the Arch `wireguard-tools` package. If a profile uses `DNS =`, `wg-quick` requires a working `resolvconf` provider. On Arch, one option is `openresolv`. If `wireguard-tools` is missing, left-click or right-click the bar icon to open the installation prompt. Select **Install wireguard-tools** to launch the installer in a terminal.

```sh
omarchy pkg add wireguard-tools
```

## Features

- **Quick connect from the bar.** Left-click the Omaguard icon to connect or disconnect a saved tunnel. Right-click to open the tunnel details.
- **Tunnel profile management.** Import a readable `.conf` file with **+**, or choose **From /etc/wireguard** to browse system profiles with administrator approval. The filename becomes the interface name. Use **−** to remove the selected profile. Omaguard disconnects an active tunnel before removing its saved copy. **Refresh** reloads saved profiles and checks live status.
- **Optional active tunnel count.** Turn on **Show active count** from the gear menu in the details popup, or run `omarchy bar set jwwhangbo.omaguard showActiveCount true --json`.
- **Live traffic and handshake metrics.** Choose **Install helper** in the traffic panel to enable metrics with administrator approval. The open details pane shows the selected tunnel’s latest handshake and charts its last 60 seconds of traffic, combined across all peers.

<div align="center">
    <img src="readme/assets/quick-connect-panel.png" width="48%" alt="quick connect panel"/>
    <img src="readme/assets/popup-panel.png" width="48%" alt="popup panel"/>
</div>

Omaguard stores imported configs and their keys in `${XDG_DATA_HOME:-$HOME/.local/share}/omaguard/profiles/`, with owner-only permissions. Connect and disconnect request administrator authorization even with the metrics helper installed. Omaguard passes an approved config to `wg-quick` through a root-owned copy under `/run/omaguard/`, which is used for teardown as well. Hook warnings can be remembered per exact config. Only activate profiles that came from a trusted source.

## Existing tunnels and startup

Active `wg-quick@NAME.service` instances appear in both menus. Connect and Disconnect use systemd for these profiles. For another running WireGuard interface, choose its config and select **Pair tunnel**. Pairing keeps the interface online and stores its teardown config. Use the config that brought the interface up.

**Connect automatically on boot** enables or disables `wg-quick@NAME.service`. The switch changes the next boot independently of the current connection. When enabling an imported profile, Omaguard installs a root-only copy at `/etc/wireguard/NAME.conf` if needed. A different existing system config is preserved. Disabling boot leaves the system config available for later use.

## Update & Removal

Update a plugin installed from GitHub

```sh
omarchy plugin update jwwhangbo.omaguard
```

Disconnect active Omaguard tunnels before disabling or removing the plugin so `wg-quick` can undo their routes and run teardown hooks.

Remove the widget from the bar

```sh
omarchy plugin disable jwwhangbo.omaguard
```

Uninstall the plugin

```sh
omarchy plugin remove jwwhangbo.omaguard
```

Saved profiles are still in the data directory and can be removed there after backing up any configs you want to keep.

If you installed the optional system helper, remove it and its Polkit action together.

```sh
sudo rm /usr/local/libexec/omaguard-metrics /usr/share/polkit-1/actions/io.github.jwwhangbo.omaguard.metrics.policy
```

## Artwork

The bundled SVG is supplied for non-commercial use and tinted to the current bar theme at render time. It is separate from the source code license. “WireGuard” and the “WireGuard” logo are registered trademarks of Jason A. Donenfeld. Omaguard is independently developed.
