![Omaguard](assets/omaguard.png)

在 Omarchy 狀態列中管理 WireGuard 通道的用戶端

[English](../README.md) · [한국어](README.kr.md) · [日本語](README.jp.md) · [简体中文](README.zh-CN.md) · **繁體中文** · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · [Dansk](README.da.md)

## 安裝

執行下列指令，從 GitHub 安裝並啟用 Omaguard。

```sh
omarchy plugin add https://github.com/jwwhangbo/omaguard.git --enable
```

### 相依項目

Omaguard 需要 `wireguard-tools`。若尚未安裝，請用左鍵或右鍵點選狀態列圖示，再選取 **安裝 wireguard-tools**，也可以執行下列指令。

```sh
omarchy pkg add wireguard-tools
```

如果 WireGuard 設定檔中有一行以 `DNS =` 開頭，`wg-quick` 會使用 `resolvconf` 指令套用該 DNS 設定。若沒有這個指令，請安裝 `openresolv`。如果系統使用 `systemd-resolved`，請改為安裝 `systemd-resolvconf`。

## 功能

- **從狀態列快速連線。** 按 Omaguard 圖示左鍵可連線或中斷已儲存的通道。按右鍵可開啟詳細資料。
- **管理通道設定檔。** 按 **+** 匯入可讀取的 `.conf` 檔案，或選取**從 /etc/wireguard 匯入**，取得管理員授權後瀏覽系統設定檔。檔案名稱會成為介面名稱。按 **−** 移除選取的設定檔，若通道仍在連線中，Omaguard 會先中斷連線。**重新整理**會重新載入已儲存的設定檔並檢查目前狀態。
- **選擇顯示已連線的通道數量。** 在詳細資料面板的齒輪選單中開啟**顯示已連線的通道數量**，或執行 `omarchy bar set jwwhangbo.omaguard showActiveCount true --json`。
- **即時流量和交握統計。** 在流量面板選取**安裝輔助程式**並取得管理員授權。詳細資料面板會顯示所選通道最近一次交握，以及所有對等端合計的最近 60 秒流量。

<div align="center">
    <img src="assets/quick-connect-panel.png" width="48%" alt="快速連線面板"/>
    <img src="assets/popup-panel.png" width="48%" alt="通道詳細資料"/>
</div>

Omaguard 將匯入的設定與金鑰存放於 `${XDG_DATA_HOME:-$HOME/.local/share}/omaguard/profiles/`，只有擁有者可存取。安裝輔助程式後，連線與中斷連線仍需要管理員授權。Omaguard 將獲准的設定複製到 `/run/omaguard/`，以 root 為擁有者，再將副本交給 `wg-quick`。中斷連線也會使用同一份副本。只有設定內容完全相同時，才會沿用先前對掛鉤警告的選擇。請只啟用來源可信的設定檔。

## 現有通道與開機連線

執行中的 `wg-quick@NAME.service` 會出現在兩個選單中，並透過 systemd 連線或中斷。若是其他執行中的 WireGuard 介面，請選取其設定後按下**配對通道**。配對會保持既有連線並儲存中斷時所需的設定。請使用啟動該介面時的設定。

**開機時自動連線**會啟用或停用 `wg-quick@NAME.service`。此設定在下次開機時生效，與目前的連線分開。啟用匯入的設定檔時，Omaguard 會視需要在 `/etc/wireguard/NAME.conf` 建立僅供 root 存取的副本。若有不同的系統設定，會保留原設定。關閉開機連線後，系統設定仍可供日後使用。

## 更新與解除安裝

更新從 GitHub 安裝的外掛程式

```sh
omarchy plugin update jwwhangbo.omaguard
```

停用或解除安裝外掛程式前，請先中斷作用中的通道，讓 `wg-quick` 清理路由並執行中斷掛鉤。

從狀態列移除小工具

```sh
omarchy plugin disable jwwhangbo.omaguard
```

解除安裝外掛程式

```sh
omarchy plugin remove jwwhangbo.omaguard
```

已儲存的設定檔會留在資料目錄。備份要保留的設定後，即可從該目錄刪除。

如果安裝了選用的系統輔助程式，請一併移除輔助程式及其 Polkit 動作。

```sh
sudo rm /usr/local/libexec/omaguard-metrics /usr/share/polkit-1/actions/io.github.jwwhangbo.omaguard.metrics.policy
```

## 圖像素材

隨附的 SVG 供非商業用途使用，顯示時會依狀態列目前的佈景主題著色。素材的使用條件獨立於原始碼授權。「WireGuard」及其標誌是 Jason A. Donenfeld 的註冊商標。Omaguard 為獨立開發。
