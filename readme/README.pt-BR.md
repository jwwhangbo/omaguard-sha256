![Omaguard](assets/omaguard.png)

Cliente para gerenciar túneis WireGuard pela barra do Omarchy

[English](../README.md) · [한국어](README.kr.md) · [日本語](README.jp.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [Español](README.es.md) · **Português (Brasil)** · [Dansk](README.da.md)

## Instalação

Execute este comando para instalar e habilitar o Omaguard a partir do GitHub.

```sh
omarchy plugin add https://github.com/jwwhangbo/omaguard.git --enable
```

### Requisitos

O Omaguard precisa do shell do Omarchy, do Python, do Polkit com o agente de autenticação do ambiente gráfico do Omarchy e do pacote `wireguard-tools` do Arch. Se um perfil incluir `DNS =`, o `wg-quick` precisa de um provedor `resolvconf` funcional. No Arch, uma opção é o `openresolv`. Se o `wireguard-tools` não estiver instalado, clique com o botão esquerdo ou direito no ícone da barra para abrir o aviso de instalação. Selecione **Instalar wireguard-tools** para abrir o instalador no terminal.

```sh
omarchy pkg add wireguard-tools
```

## Recursos

- **Conexão rápida pela barra.** Clique com o botão esquerdo no ícone do Omaguard para conectar ou desconectar um túnel salvo. Clique com o botão direito para abrir os detalhes.
- **Gerenciamento de perfis de túnel.** Use **+** para importar um arquivo `.conf` legível ou selecione **De /etc/wireguard** para navegar pelos perfis do sistema com autorização de administrador. O nome do arquivo se torna o nome da interface. Use **−** para remover o perfil selecionado. O Omaguard desconecta um túnel ativo antes de remover sua cópia. **Atualizar** recarrega os perfis salvos e verifica o estado atual.
- **Contagem opcional de túneis ativos.** Ative **Mostrar número de túneis ativos** no menu da engrenagem no painel de detalhes ou execute `omarchy bar set jwwhangbo.omaguard showActiveCount true --json`.
- **Métricas de tráfego e handshake em tempo real.** Selecione **Instalar auxiliar** no painel de tráfego e autorize a instalação como administrador. O painel de detalhes mostra o último handshake do túnel selecionado e um gráfico com os últimos 60 segundos de tráfego, somado entre todos os pares.

<div align="center">
    <img src="assets/quick-connect-panel.png" width="48%" alt="Painel de conexão rápida"/>
    <img src="assets/popup-panel.png" width="48%" alt="Detalhes do túnel"/>
</div>

O Omaguard salva as configurações importadas e suas chaves em `${XDG_DATA_HOME:-$HOME/.local/share}/omaguard/profiles/`, com acesso exclusivo ao proprietário. A conexão e a desconexão exigem autorização de administrador mesmo com o auxiliar instalado. O Omaguard fornece ao `wg-quick` uma cópia da configuração aprovada em `/run/omaguard/`, de propriedade do root, e usa a mesma cópia ao desconectar. Você pode salvar sua resposta aos avisos de scripts para uma configuração específica. Ative apenas perfis de fontes confiáveis.

## Túneis existentes e conexão na inicialização

As instâncias ativas de `wg-quick@NAME.service` aparecem nos dois menus. Para esses perfis, o Omaguard usa o systemd para conectar e desconectar. Se outra interface WireGuard estiver ativa, escolha a configuração dela e selecione **Vincular túnel**. A vinculação mantém a interface conectada e salva a configuração para desconectá-la depois. Use a configuração com que a interface foi iniciada.

**Conectar automaticamente na inicialização** habilita ou desabilita `wg-quick@NAME.service`. A opção vale para a próxima inicialização, independentemente da conexão atual. Ao habilitar um perfil importado, o Omaguard cria, se necessário, uma cópia acessível apenas ao root em `/etc/wireguard/NAME.conf`. Se já houver uma configuração de sistema diferente, ela é preservada. Desativar a conexão automática mantém a configuração do sistema disponível para uso posterior.

## Atualização e remoção

Atualize o plug-in instalado pelo GitHub

```sh
omarchy plugin update jwwhangbo.omaguard
```

Desconecte os túneis ativos antes de desabilitar ou desinstalar o plug-in para que o `wg-quick` possa limpar as rotas e executar os scripts de desconexão.

Retire o widget da barra

```sh
omarchy plugin disable jwwhangbo.omaguard
```

Desinstale o plug-in

```sh
omarchy plugin remove jwwhangbo.omaguard
```

Os perfis salvos permanecem no diretório de dados. Após fazer backup das configurações que quiser manter, você pode removê-las de lá.

Se você instalou o auxiliar opcional do sistema, remova o auxiliar e a ação correspondente do Polkit.

```sh
sudo rm /usr/local/libexec/omaguard-metrics /usr/share/polkit-1/actions/io.github.jwwhangbo.omaguard.metrics.policy
```

## Arte

O SVG incluído é fornecido para uso não comercial e recebe a cor do tema atual da barra ao ser exibido. Seus termos de uso são independentes da licença do código-fonte. “WireGuard” e seu logotipo são marcas registradas de Jason A. Donenfeld. O Omaguard é desenvolvido de forma independente.
