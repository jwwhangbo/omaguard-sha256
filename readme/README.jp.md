![Omaguard](assets/omaguard.png)

Omarchy のバーから WireGuard トンネルを管理するクライアント

[English](../README.md) · [한국어](README.kr.md) · **日本語** · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · [Dansk](README.da.md)

## インストール

次のコマンドを実行して、GitHub から Omaguard をインストールし、有効にします。

```sh
omarchy plugin add https://github.com/jwwhangbo/omaguard.git --enable
```

### 動作要件

Omaguard には `wireguard-tools` が必要です。未インストールの場合は、バーのアイコンを左クリックまたは右クリックして **wireguard-tools をインストール** を選ぶか、次のコマンドを実行してください。

```sh
omarchy pkg add wireguard-tools
```

WireGuard の設定に `DNS =` で始まる行がある場合、`wg-quick` は `resolvconf` コマンドでその DNS 設定を適用します。コマンドが見つからなければ、`openresolv` をインストールしてください。`systemd-resolved` を使っている場合は、代わりに `systemd-resolvconf` をインストールしてください。

## 機能

- **バーからすばやく接続。** Omaguard アイコンを左クリックすると、保存済みトンネルの接続や切断ができます。右クリックすると詳細が開きます。
- **トンネルプロファイルの管理。** **+** で読み取り可能な `.conf` ファイルを取り込むか、**/etc/wireguard からインポート**を選び、管理者の承認を得てシステムのプロファイルを参照します。ファイル名がインターフェース名になります。**−** で選択したプロファイルを削除します。接続中のトンネルは削除前に切断します。**更新**で保存済みプロファイルを読み込み直し、現在の状態を確認できます。
- **接続中のトンネル数を表示。** 詳細画面の歯車メニューから**接続中のトンネル数を表示**をオンにするか、`omarchy bar set jwwhangbo.omaguard showActiveCount true --json` を実行します。
- **通信量とハンドシェイクのリアルタイム統計。** トラフィックパネルで**ヘルパーをインストール**を選び、管理者の承認を受けます。詳細画面には、選択中のトンネルの最終ハンドシェイクと、すべてのピアを合算した過去60秒の通信量が表示されます。

<div align="center">
    <img src="assets/quick-connect-panel.png" width="48%" alt="クイック接続パネル"/>
    <img src="assets/popup-panel.png" width="48%" alt="トンネルの詳細"/>
</div>

取り込んだ設定と鍵は `${XDG_DATA_HOME:-$HOME/.local/share}/omaguard/profiles/` に所有者だけがアクセスできる権限で保存されます。ヘルパーを導入しても、接続と切断には管理者の承認が必要です。Omaguard は承認済みの設定を `/run/omaguard/` に root 所有のコピーとして作成してから `wg-quick` に渡し、切断時にも同じコピーを使用します。フックの警告に対する選択は、設定内容が完全に一致する場合に限り記憶できます。信頼できる入手元のプロファイルだけを有効にしてください。

## 既存のトンネルと起動時の接続

稼働中の `wg-quick@NAME.service` は両方のメニューに表示され、systemd で接続と切断を行います。それ以外の稼働中の WireGuard インターフェースは、設定を選んで**トンネルをペアリング**を実行します。ペアリングは接続を維持したまま切断用の設定を保存します。インターフェースを起動したときの設定を使ってください。

**起動時に自動接続**で `wg-quick@NAME.service` を有効または無効にできます。これは現在の接続とは独立して次回の起動時に適用されます。取り込んだプロファイルを有効にするときは、必要に応じて `/etc/wireguard/NAME.conf` に root 専用のコピーを作成します。内容の異なるシステム設定は保持され、自動接続をオフにしても設定は後で使えるよう残ります。

## 更新とアンインストール

GitHub からインストールしたプラグインを更新する

```sh
omarchy plugin update jwwhangbo.omaguard
```

プラグインを無効化またはアンインストールする前に、稼働中のトンネルを切断してください。切断すると、`wg-quick` がルートを解除し、切断フックを実行できます。

バーからウィジェットを外す

```sh
omarchy plugin disable jwwhangbo.omaguard
```

プラグインをアンインストールする

```sh
omarchy plugin remove jwwhangbo.omaguard
```

保存済みプロファイルはデータディレクトリに残ります。必要な設定をバックアップしてから、そこで削除できます。

オプションのシステムヘルパーを導入した場合は、ヘルパーとその Polkit アクションをまとめて削除します。

```sh
sudo rm /usr/local/libexec/omaguard-metrics /usr/share/polkit-1/actions/io.github.jwwhangbo.omaguard.metrics.policy
```

## 画像素材

同梱の SVG は非商用利用向けで、表示時に現在のバーのテーマ色が適用されます。素材にはソースコードとは別の利用条件が適用されます。「WireGuard」とそのロゴは Jason A. Donenfeld の登録商標です。Omaguard は独立して開発されています。
