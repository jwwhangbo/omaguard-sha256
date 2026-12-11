![Omaguard](assets/omaguard.png)

Klient til at administrere WireGuard-tunneller fra Omarchy-bjælken

[English](../README.md) · [한국어](README.kr.md) · [日本語](README.jp.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · **Dansk**

## Installation

Kør denne kommando for at installere og aktivere Omaguard fra GitHub.

```sh
omarchy plugin add https://github.com/jwwhangbo/omaguard.git --enable
```

### Krav

Omaguard kræver `wireguard-tools`. Hvis pakken mangler, kan du venstre- eller højreklikke på ikonet på bjælken og vælge **Installér wireguard-tools** eller køre kommandoen nedenfor.

```sh
omarchy pkg add wireguard-tools
```

Hvis din WireGuard-konfiguration har en linje, der starter med `DNS =`, bruger `wg-quick` kommandoen `resolvconf` til at anvende DNS-indstillingerne. Installér `openresolv`, hvis kommandoen mangler. Hvis dit system bruger `systemd-resolved`, skal du i stedet installere `systemd-resolvconf`.

## Funktioner

- **Hurtig forbindelse fra bjælken.** Venstreklik på Omaguard-ikonet for at tilslutte en gemt tunnel eller afbryde forbindelsen. Højreklik for at åbne tunnellens detaljer.
- **Administration af tunnelprofiler.** Brug **+** til at importere en læsbar `.conf`-fil, eller vælg **Fra /etc/wireguard** for at gennemse systemprofilerne med administratorgodkendelse. Filnavnet bliver grænsefladens navn. Brug **−** til at fjerne den valgte profil. Omaguard afbryder en aktiv tunnelforbindelse, før kopien fjernes. **Opdatér** genindlæser gemte profiler og kontrollerer deres aktuelle status.
- **Valgfri visning af antallet af aktive tunneller.** Slå **Vis antal aktive tunneller** til i tandhjulsmenuen i detaljepanelet, eller kør `omarchy bar set jwwhangbo.omaguard showActiveCount true --json`.
- **Trafik- og håndtryksstatistik i realtid.** Vælg **Installér hjælpeprogram** i trafikpanelet, og godkend installationen som administrator. Detaljepanelet viser det seneste håndtryk for den valgte tunnel og en graf over trafikken for de seneste 60 sekunder, lagt sammen for alle modparter.

<div align="center">
    <img src="assets/quick-connect-panel.png" width="48%" alt="Panel til hurtig forbindelse"/>
    <img src="assets/popup-panel.png" width="48%" alt="Tunneldetaljer"/>
</div>

Omaguard gemmer importerede konfigurationer og deres nøgler i `${XDG_DATA_HOME:-$HOME/.local/share}/omaguard/profiles/`, hvor kun ejeren har adgang. Tilslutning og afbrydelse kræver administratorgodkendelse, også når hjælpeprogrammet er installeret. Omaguard giver `wg-quick` en root-ejet kopi af den godkendte konfiguration i `/run/omaguard/` og bruger også kopien til nedlukning. Svar på advarsler om hooks kan gemmes for den nøjagtige konfiguration. Aktivér kun profiler fra kilder, du stoler på.

## Eksisterende tunneller og systemstart

Aktive forekomster af `wg-quick@NAME.service` vises i begge menuer. For disse profiler bruger Omaguard systemd til at oprette og afbryde forbindelsen. Hvis en anden WireGuard-grænseflade allerede kører, skal du vælge dens konfiguration og vælge **Tilknyt tunnel**. Tilknytningen holder grænsefladen tilsluttet og gemmer den konfiguration, der skal bruges ved nedlukning. Brug den konfiguration, som startede grænsefladen.

**Tilslut automatisk ved systemstart** aktiverer eller deaktiverer `wg-quick@NAME.service`. Ændringen gælder ved næste opstart uanset den aktuelle forbindelse. Når en importeret profil aktiveres, opretter Omaguard om nødvendigt en kopi i `/etc/wireguard/NAME.conf`, som kun root har adgang til. En eksisterende systemkonfiguration med andet indhold bevares. Når automatisk tilslutning slås fra, kan systemkonfigurationen stadig bruges senere.

## Opdatering og afinstallation

Opdatér et plugin installeret fra GitHub

```sh
omarchy plugin update jwwhangbo.omaguard
```

Afbryd aktive Omaguard-tunneller, før du deaktiverer eller afinstallerer pluginnet, så `wg-quick` kan fjerne ruterne og køre nedlukningshooks.

Fjern widgetten fra bjælken

```sh
omarchy plugin disable jwwhangbo.omaguard
```

Afinstallér pluginnet

```sh
omarchy plugin remove jwwhangbo.omaguard
```

Gemte profiler bliver liggende i datamappen. Du kan fjerne dem derfra, efter at du har sikkerhedskopieret de konfigurationer, du vil beholde.

Hvis du har installeret det valgfrie systemhjælpeprogram, skal du fjerne både programmet og den tilhørende Polkit-handling.

```sh
sudo rm /usr/local/libexec/omaguard-metrics /usr/share/polkit-1/actions/io.github.jwwhangbo.omaguard.metrics.policy
```

## Grafik

Den medfølgende SVG er til ikke-kommerciel brug og får farven fra bjælkens aktuelle tema, når den vises. Den har særskilte brugsvilkår i forhold til kildekoden. »WireGuard« og dets logo er registrerede varemærker tilhørende Jason A. Donenfeld. Omaguard udvikles uafhængigt.
