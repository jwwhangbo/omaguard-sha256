![Omaguard](assets/omaguard.png)

Cliente para administrar túneles WireGuard desde la barra de Omarchy

[English](../README.md) · [한국어](README.kr.md) · [日本語](README.jp.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · **Español** · [Português (Brasil)](README.pt-BR.md) · [Dansk](README.da.md)

## Instalación

Ejecuta este comando para instalar y habilitar Omaguard desde GitHub.

```sh
omarchy plugin add https://github.com/jwwhangbo/omaguard.git --enable
```

### Requisitos

Omaguard requiere el shell de Omarchy, Python, Polkit con el agente de autenticación del escritorio de Omarchy y el paquete `wireguard-tools` de Arch. Si un perfil incluye `DNS =`, `wg-quick` necesita un proveedor de `resolvconf` que funcione. En Arch puedes usar `openresolv`. Si falta `wireguard-tools`, haz clic izquierdo o derecho en el icono de la barra para abrir el aviso de instalación. Selecciona **Instalar wireguard-tools** para iniciar el instalador en una terminal.

```sh
omarchy pkg add wireguard-tools
```

## Funciones

- **Conexión rápida desde la barra.** Haz clic izquierdo en el icono de Omaguard para conectar o desconectar un túnel guardado. Haz clic derecho para abrir los detalles.
- **Administración de perfiles.** Usa **+** para importar un archivo `.conf` legible o selecciona **Desde /etc/wireguard** para explorar los perfiles del sistema con autorización de administrador. El nombre del archivo se convierte en el nombre de la interfaz. Usa **−** para eliminar el perfil seleccionado. Omaguard desconecta el túnel activo antes de eliminar su copia. **Actualizar** vuelve a cargar los perfiles y comprueba su estado actual.
- **Contador opcional de túneles activos.** Activa **Mostrar cantidad de túneles activos** en el menú del engranaje del panel de detalles o ejecuta `omarchy bar set jwwhangbo.omaguard showActiveCount true --json`.
- **Métricas de tráfico y handshake en tiempo real.** Selecciona **Instalar asistente** en el panel de tráfico y autoriza la instalación como administrador. El panel de detalles muestra el último handshake del túnel seleccionado y una gráfica con los últimos 60 segundos de tráfico, sumado entre todos los pares.

<div align="center">
    <img src="assets/quick-connect-panel.png" width="48%" alt="Panel de conexión rápida"/>
    <img src="assets/popup-panel.png" width="48%" alt="Detalles del túnel"/>
</div>

Omaguard guarda las configuraciones importadas y sus claves en `${XDG_DATA_HOME:-$HOME/.local/share}/omaguard/profiles/`, con acceso exclusivo para su propietario. Conectar y desconectar requiere autorización de administrador incluso con el asistente instalado. Omaguard entrega a `wg-quick` una copia de la configuración aprobada en `/run/omaguard/`, propiedad de root, y usa esa misma copia al desconectar. Puedes guardar tu respuesta a los avisos sobre scripts para una configuración exacta. Activa solo perfiles de fuentes de confianza.

## Túneles existentes y conexión al iniciar

Las instancias activas de `wg-quick@NAME.service` aparecen en ambos menús. Para estos perfiles, Omaguard usa systemd para conectar y desconectar. Si otra interfaz WireGuard ya está activa, elige su configuración y selecciona **Vincular túnel**. Al vincularla, la interfaz sigue conectada y se guarda la configuración para desconectarla más adelante. Usa la configuración con la que se inició la interfaz.

**Conectar automáticamente al iniciar el sistema** habilita o deshabilita `wg-quick@NAME.service`. Se aplica al siguiente arranque, independientemente de la conexión actual. Al habilitar un perfil importado, Omaguard crea, si hace falta, una copia accesible solo por root en `/etc/wireguard/NAME.conf`. Si ya existe una configuración del sistema diferente, la conserva. Al desactivar la conexión automática, la configuración queda disponible para usarla más adelante.

## Actualización y desinstalación

Actualiza el complemento instalado desde GitHub

```sh
omarchy plugin update jwwhangbo.omaguard
```

Desconecta los túneles activos antes de deshabilitar o desinstalar el complemento para que `wg-quick` pueda limpiar las rutas y ejecutar los scripts de desconexión.

Quita el widget de la barra

```sh
omarchy plugin disable jwwhangbo.omaguard
```

Desinstala el complemento

```sh
omarchy plugin remove jwwhangbo.omaguard
```

Los perfiles quedan en el directorio de datos. Puedes eliminarlos de allí después de respaldar las configuraciones que quieras conservar.

Si instalaste el asistente opcional del sistema, elimina tanto el asistente como su acción de Polkit.

```sh
sudo rm /usr/local/libexec/omaguard-metrics /usr/share/polkit-1/actions/io.github.jwwhangbo.omaguard.metrics.policy
```

## Recursos gráficos

El SVG incluido está disponible para uso no comercial y adopta el color del tema actual de la barra al mostrarse. Sus condiciones de uso son independientes de la licencia del código fuente. “WireGuard” y su logotipo son marcas registradas de Jason A. Donenfeld. Omaguard se desarrolla de forma independiente.
