# Omaguard

Manage WireGuard tunnels from the Omarchy bar.

## Install

Omaguard needs the Omarchy shell, Python, Polkit with Omarchy’s desktop authentication agent, and the Arch `wireguard-tools` package. If a profile uses `DNS =`, `wg-quick` requires a working `resolvconf` provider. On Arch, one option is `openresolv`. If `wireguard-tools` is missing, either click on the bar icon offers to install it in a terminal.

```sh
omarchy pkg add wireguard-tools
```

For a local checkout, copy the project files into `~/.config/omarchy/plugins/jwwhangbo.omaguard/` and enable the widget.

```sh
omarchy plugin validate ~/.config/omarchy/plugins/jwwhangbo.omaguard
omarchy bar put jwwhangbo.omaguard --section right
```

## Use

- Left-click the bar icon to toggle saved tunnels from the quick dropdown. Right-click to open the details popup.
- Use **+** to import a `.conf`. Its filename sets the interface name. You can choose a readable file or use **From /etc/wireguard** to browse system profiles with administrator approval.
- Use **−** to remove the selected profile. Omaguard disconnects an active tunnel before removing its copy. **Refresh** rereads saved profiles and live status.
- Open the gear in the details popup to find **Show active count**, or run `omarchy bar set jwwhangbo.omaguard showActiveCount true --json`.
- Select **Install helper** in the traffic panel for live handshake and transfer metrics. The optional helper requires administrator approval to install. When the details pane is open, it reads counters for the selected active tunnel and the chart plots the last 60 seconds. Multiple-peer traffic is summed.

Omaguard stores imported configs and their keys in `${XDG_DATA_HOME:-$HOME/.local/share}/omaguard/profiles/`, with owner-only permissions. Connect and disconnect request administrator authorization even with the metrics helper installed. Omaguard passes an approved config to `wg-quick` through a root-owned copy under `/run/omaguard/`, which is used for teardown as well. Hook warnings can be remembered per exact config. Only activate profiles that came from a trusted source.

## Existing tunnels and startup

Active `wg-quick@NAME.service` instances appear in both menus. Connect and Disconnect use systemd for these profiles. For another running WireGuard interface, choose its config and select **Pair tunnel**. Pairing keeps the interface online and stores its teardown config. Use the config that brought the interface up.

**Connect automatically on boot** enables or disables `wg-quick@NAME.service`. The switch changes the next boot independently of the current connection. When enabling an imported profile, Omaguard installs a root-only copy at `/etc/wireguard/NAME.conf` if needed. A different existing system config is preserved. Disabling boot leaves the system config available for later use.

## Remove

Disconnect active Omaguard tunnels before disabling the plugin, so `wg-quick` can undo their routes and run teardown hooks. Run `omarchy plugin disable jwwhangbo.omaguard` to remove the widget from the bar, or `omarchy plugin remove jwwhangbo.omaguard` to remove the installed copy. Saved profiles are still in the data directory and can be removed there after backing up any configs you want to keep.

If you installed the optional system helper, remove it and its Polkit action together.

```sh
sudo rm /usr/local/libexec/omaguard-metrics /usr/share/polkit-1/actions/io.github.jwwhangbo.omaguard.metrics.policy
```

## Artwork

The bundled SVG is supplied for non-commercial use and tinted to the current bar theme at render time. It is separate from the source code license. “WireGuard” and the “WireGuard” logo are registered trademarks of Jason A. Donenfeld. Omaguard is independently developed.
