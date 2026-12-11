![Omaguard](assets/omaguard.png)

Omarchy용 WireGuard 터널 클라이언트 플러그인

[English](../README.md) · **한국어** · [日本語](README.jp.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · [Dansk](README.da.md)

## 설치

다음 명령어를 실행하면 Omaguard를 설치하고 활성화할 수 있습니다.

```sh
omarchy plugin add https://github.com/jwwhangbo/omaguard.git --enable
```

### 필수 구성 요소

Omaguard를 사용하려면 `wireguard-tools`가 필요합니다. 설치되어 있지 않으면 바 아이콘을 왼쪽 또는 오른쪽 클릭하고 **wireguard-tools 설치**를 선택하거나 아래 명령을 실행하세요.

```sh
omarchy pkg add wireguard-tools
```

WireGuard 설정에 `DNS =`로 시작하는 줄이 있으면 `wg-quick`이 `resolvconf` 명령으로 해당 DNS 설정을 적용합니다. 이 명령이 없으면 `openresolv`를 설치하세요. 시스템에서 `systemd-resolved`를 사용 중이라면 대신 `systemd-resolvconf`를 설치하세요.

## 기능

- **빠른 연결 패널** Omaguard 아이콘을 왼쪽 클릭하면 저장된 터널을 빠르게 연결하거나 연결을 끊을 수 있습니다. 오른쪽 클릭하면 세부 정보가 열립니다.
- **터널 프로필 관리.** **+**로 읽을 수 있는 `.conf` 파일을 가져오거나 **/etc/wireguard에서 가져오기**을 선택해 관리자 승인 후 시스템 프로필을 찾아보세요. 파일 이름이 인터페이스 이름이 됩니다. **−**로 선택한 프로필을 삭제할 수 있습니다. 연결 중이면 먼저 연결을 끊습니다. **새로고침**은 저장된 프로필을 다시 불러오고 현재 연결 상태를 확인합니다.
- **연결된 터널 수 표시.** 세부 정보의 톱니바퀴 메뉴에서 **연결된 터널 수 표시**를 켜거나 `omarchy bar set jwwhangbo.omaguard showActiveCount true --json`을 실행하세요.
- **실시간 트래픽과 핸드셰이크.** 트래픽 패널에서 **도우미 설치**를 선택하고 관리자 승인을 받으세요. 세부 정보에는 선택한 터널의 마지막 핸드셰이크와 모든 피어의 트래픽을 합산한 최근 60초 그래프가 표시됩니다.

<div align="center">
    <img src="assets/quick-connect-panel.png" width="48%" alt="빠른 연결 패널"/>
    <img src="assets/popup-panel.png" width="48%" alt="터널 세부 정보"/>
</div>

Omaguard는 가져온 설정과 키를 `${XDG_DATA_HOME:-$HOME/.local/share}/omaguard/profiles/`에 소유자만 접근할 수 있도록 저장합니다. 도우미를 설치한 뒤에도 연결과 연결 해제에는 관리자 승인이 필요합니다. Omaguard는 승인된 설정을 `/run/omaguard/`에 root 소유 복사본으로 만든 뒤 `wg-quick`에 전달하며, 연결 해제에도 같은 복사본을 사용합니다. 훅 경고에 대한 선택은 해당 설정 내용에 한해 저장할 수 있습니다. 신뢰할 수 있는 출처의 프로필만 활성화하세요.

## 기존 터널 및 부팅

활성 상태인 `wg-quick@NAME.service` 인스턴스는 두 메뉴 모두에 표시되며, 연결과 해제는 systemd를 사용합니다. 다른 WireGuard 인터페이스가 실행 중이면 해당 설정을 선택하고 **터널 페어링**을 선택하세요. 페어링은 인터페이스를 계속 연결된 상태로 두고 연결 해제에 필요한 설정을 저장합니다. 인터페이스를 시작할 때 쓴 설정을 사용하세요.

**부팅 시 자동 연결**은 `wg-quick@NAME.service`를 활성화하거나 비활성화합니다. 현재 연결과 별개로 다음 부팅에 적용됩니다. 가져온 프로필을 활성화할 때 필요하면 `/etc/wireguard/NAME.conf`에 root만 읽을 수 있는 복사본을 설치합니다. 기존 시스템 설정이 다르면 보존하며, 자동 연결을 꺼도 나중에 사용할 수 있도록 시스템 설정을 남겨 둡니다.

## 업데이트 및 제거

GitHub에서 설치한 플러그인 업데이트

```sh
omarchy plugin update jwwhangbo.omaguard
```

플러그인을 비활성화하거나 제거하기 전에 활성 터널의 연결을 끊으세요. 그러면 `wg-quick`이 경로를 정리하고 종료 훅을 실행할 수 있습니다.

바에서 위젯 숨기기

```sh
omarchy plugin disable jwwhangbo.omaguard
```

플러그인 제거

```sh
omarchy plugin remove jwwhangbo.omaguard
```

저장된 프로필은 데이터 디렉터리에 남습니다. 필요한 설정을 백업한 뒤 해당 디렉터리에서 삭제할 수 있습니다.

선택 사항인 시스템 도우미를 설치했다면 해당 도우미와 Polkit 작업을 함께 제거하세요.

```sh
sudo rm /usr/local/libexec/omaguard-metrics /usr/share/polkit-1/actions/io.github.jwwhangbo.omaguard.metrics.policy
```

## 로고

포함된 SVG는 비상업적 용도로 제공되며 표시할 때 현재 바 테마의 색이 적용됩니다. 소스 코드 라이선스와는 별도로 제공됩니다. “WireGuard”와 “WireGuard” 로고는 Jason A. Donenfeld의 등록 상표입니다. Omaguard는 독립적으로 개발됩니다.
