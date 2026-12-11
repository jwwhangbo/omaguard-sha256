import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "jwwhangbo.omaguard"

  property bool popupOpen: false
  property string mode: "quick"
  property var profiles: []
  property string selection: ""
  property string importFor: ""
  property var systemProfiles: null
  property bool importMenu: false
  property var confirmation: null
  property var editDraft: null
  property var errors: ({})
  property bool helperInstalled: false
  property var toolsAvailable: null
  property bool toolsInstallFailed: false
  property bool showActiveCount: setting("showActiveCount", false) === true
  property string transitionText: ""
  property string lastTransition: ""
  property var queuedRequest: null
  property var request: null
  property var lastMetric: null
  property var samples: []
  property bool metricsFailed: false
  property string metricProfile: ""

  readonly property var selected: profiles.find(profile => profile.name === selection) || null
  readonly property int activeCount: profiles.filter(profile => profile.active).length
  readonly property bool busy: request !== null && request.action !== "list"
  readonly property bool sampling: popupOpen && mode === "details" && helperInstalled && !!selected && selected.active && !selected.external
  readonly property string program: urlPath(Qt.resolvedUrl("backend.py"))
  readonly property color ink: Commons.Color.popups.text
  readonly property color barInk: bar ? bar.barForeground : Commons.Color.foreground
  readonly property real iconExtent: Style.bar.iconSize

  implicitWidth: vertical ? root.barSize : Math.max(Style.bar.iconSlot + (showActiveCount ? countLabel.implicitWidth + Style.space(4) : 0),
    (transitionText || statusLabel.opacity > 0) ? statusLabel.implicitWidth + Style.space(14) : 0)
  implicitHeight: vertical ? Math.max(Style.bar.iconSlot, transitionText ? statusLabel.implicitWidth + Style.space(12) : 0) : button.implicitHeight

  function t(key) { return strings.t(key) }

  function urlPath(url) {
    const value = String(url)
    return value.startsWith("file://") ? decodeURIComponent(value.slice(7)) : ""
  }

  function close() {
    // PopupCard keeps painting during its exit animation.
    popupOpen = false
    editDraft = null
  }

  function showMode(next) {
    if (popupOpen && (mode === next || toolsAvailable !== true)) {
      close()
      return
    }
    confirmation = null
    editDraft = null
    systemProfiles = null
    importMenu = false
    mode = next
    popupOpen = true
    refresh()
  }

  function errorFor(name) {
    return errors["tunnel/" + name] || ""
  }

  function setError(name, error) {
    const updated = Object.assign({}, errors)
    if (error) updated["tunnel/" + name] = error
    else delete updated["tunnel/" + name]
    errors = updated
  }

  function perform(action, name, args) {
    if (request || operation.running) {
      if (request?.action === "list" && action !== "list")
        queuedRequest = { action, name, args }
      return
    }
    const profile = name || ""
    request = { action, name: profile, args }
    if (action !== "list") setError(profile, "")
    const values = args || []
    operation.stdinEnabled = action === "saveProfile"
    operation.command = ["/usr/bin/python", "-B", root.program, action].concat(
      operation.stdinEnabled ? values.slice(0, 3) : values)
    operation.running = true
  }

  function refresh() { perform("list") }

  function installTools() {
    if (toolsAvailable !== false || packageInstaller.running) return
    toolsInstallFailed = false
    packageInstaller.running = true
  }

  function toggle(profile) {
    if (busy || profile.conflict || !toolsAvailable) return
    if (profile.external) {
      if (mode === "quick") showMode("details")
      selection = profile.name
      if (!profile.local) {
        chooseFile(profile.name)
      } else {
        confirmation = { kind: "pair", name: profile.name }
      }
      return
    }
    const action = profile.useService ? (profile.active ? "stop" : "start") : (profile.active ? "down" : "up")
    perform(action, profile.name, [profile.name, "check", ""])
  }

  function approveHooks(mode) {
    const pending = confirmation
    confirmation = null
    const args = pending.action === "saveProfile"
      ? [pending.name, mode, pending.digest, pending.fields]
      : [pending.name, mode, pending.digest]
    perform(pending.action, pending.name, args)
  }

  function applySnapshot(result) {
    if (result.profiles === undefined) return
    profiles = result.profiles
    helperInstalled = result.helper
    toolsAvailable = result.tools
    if (result.selected !== undefined) selection = result.selected
    if (!selected) selection = profiles.length ? profiles[0].name : ""
  }

  function complete(result) {
    const finished = request
    request = null
    if (!finished) return
    if (queuedRequest) {
      const next = queuedRequest
      queuedRequest = null
      Qt.callLater(() => perform(next.action, next.name, next.args))
    }
    if (!result.ok) {
      if (result.error !== "cancelled") setError(finished.name, result.error)
      if (finished.action !== "list") Qt.callLater(refresh)
      return
    }
    if (result.edited) editDraft = null
    applySnapshot(result)
    if (result.editFields && popupOpen && mode === "details" && selection === finished.name)
      editDraft = result.editFields
    if (popupOpen && result.selected && finished.action === "importSystem") {
      importMenu = false
      systemProfiles = null
    }
    if (result.confirmHooks && popupOpen)
      confirmation = { kind: "hooks", action: finished.action, name: finished.name,
        digest: result.digest, fields: finished.args?.[3] }
    if (result.names !== undefined && popupOpen && mode === "details")
      systemProfiles = result.names
    if (result.transition) {
      lastTransition = result.transition
      transitionText = result.transition
      transitionTimer.restart()
      broadcast("refresh")
    }
  }

  function resetMetrics() {
    lastMetric = null
    samples = []
    metricsFailed = false
    if (sampling) readMetrics()
  }

  function readMetrics() {
    if (!sampling || metrics.running) return
    metricProfile = selection
    metrics.command = ["/usr/bin/python", "-B", program, "metrics", metricProfile]
    metrics.running = true
  }

  function applyMetric(metric) {
    if (!sampling || selection !== metricProfile) return
    metricsFailed = !metric.ok
    if (!metric.ok) {
      lastMetric = null
      samples = []
      return
    }
    const previous = lastMetric
    lastMetric = metric
    if (!previous || previous.index !== metric.index || metric.time <= previous.time
        || metric.rx < previous.rx || metric.tx < previous.tx) {
      samples = []
      return
    }
    const elapsed = metric.time - previous.time
    const point = {
      time: metric.time,
      upload: (metric.tx - previous.tx) / elapsed,
      download: (metric.rx - previous.rx) / elapsed
    }
    samples = samples.filter(sample => sample.time >= point.time - 60).concat([point])
  }

  function speed(value) {
    let unit = 0
    while (value >= 1024 && unit < 3) {
      value /= 1024
      unit++
    }
    return t("rate").arg(Commons.I18n.formatNumber(value, unit ? 1 : 0)).arg(["B", "KiB", "MiB", "GiB"][unit])
  }

  function parseReply(text) {
    try { return JSON.parse(text) }
    catch (_) { return { ok: false, error: "operationFailed" } }
  }

  function chooseFile(name) {
    importFor = name || ""
    importMenu = false
    picker.open()
  }

  function changeCount() {
    countSetting.command = ["omarchy", "bar", "set", moduleName, "showActiveCount", String(!showActiveCount), "--json"]
    countSetting.running = true
  }

  Component.onCompleted: refresh()
  onSelectionChanged: { editDraft = null; resetMetrics() }
  onSamplingChanged: if (popupOpen) resetMetrics()

  Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  FileView {
    id: logo
    path: root.urlPath(Qt.resolvedUrl("wireguard.svg"))
    preload: true
    blockLoading: true
    printErrors: false
  }

  Timer { id: transitionTimer; interval: 2000; onTriggered: root.transitionText = "" }
  Timer { interval: 4000; running: true; repeat: true; onTriggered: root.refresh() }
  Timer { interval: 1000; running: root.sampling; repeat: true; onTriggered: root.readMetrics() }

  Process {
    id: operation
    onStarted: {
      if (root.request?.action === "saveProfile") {
        write(root.request.args[3] + "\n")
        stdinEnabled = false
      }
    }
    stdout: StdioCollector { id: resultOutput }
    onExited: root.complete(root.parseReply(resultOutput.text))
  }

  Process {
    id: packageInstaller
    command: ["omarchy", "launch", "tui", "--app-id=jwwhangbo.omaguard.install",
              "omarchy", "pkg", "add", "wireguard-tools"]
    onExited: code => {
      root.toolsInstallFailed = code !== 0
      root.refresh()
    }
  }

  Process {
    id: metrics
    stdout: StdioCollector { id: metricsOutput }
    onExited: root.applyMetric(root.parseReply(metricsOutput.text))
  }

  Process {
    id: countSetting
    onExited: code => { if (code !== 0) root.setError("", "operationFailed") }
  }

  FileDialog {
    id: picker
    title: root.t("chooseFile")
    nameFilters: [root.t("helpFilter")]
    onAccepted: {
      root.mode = "details"
      root.popupOpen = true
      root.perform("import", "", root.importFor ? [root.urlPath(selectedFile), root.importFor] : [root.urlPath(selectedFile)])
    }
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    hasVisualContent: true
    labelVisible: false
    tooltipText: root.t("tooltip")

    onPressed: mouseButton => {
      if (mouseButton === Qt.LeftButton) root.showMode("quick")
      else if (mouseButton === Qt.RightButton) root.showMode("details")
    }
  }

  RowLayout {
    anchors.centerIn: parent
    spacing: Style.space(1)
    rotation: root.vertical ? -90 : 0
    opacity: root.transitionText ? 0 : 1
    Behavior on opacity { NumberAnimation { duration: Style.duration(140); easing.type: Easing.OutCubic } }

    Image {
      Layout.preferredWidth: root.iconExtent
      Layout.preferredHeight: root.iconExtent
      sourceSize: Qt.size(root.iconExtent * 2, root.iconExtent * 2)
      source: {
        const svg = logo.text()
        return svg ? "data:image/svg+xml," + encodeURIComponent(svg.replace(/#88171a/ig, String(root.barInk)).replace(/fill:#000000/ig, "fill:" + root.barInk)) : ""
      }
    }

    Text {
      id: countLabel
      visible: root.showActiveCount
      text: Commons.I18n.formatNumber(root.activeCount)
      textFormat: Text.PlainText
      color: root.barInk
      font.family: Style.font.family
      font.pixelSize: Style.font.body
    }
  }

  Text {
    id: statusLabel
    anchors.centerIn: parent
    rotation: root.vertical ? -90 : 0
    opacity: root.transitionText ? 1 : 0
    text: root.lastTransition ? root.t(root.lastTransition) : ""
    textFormat: Text.PlainText
    color: root.barInk
    font.family: Style.font.family
    font.pixelSize: Style.font.body
    Behavior on opacity { NumberAnimation { duration: Style.duration(140); easing.type: Easing.OutCubic } }
  }

  component Label: Text {
    textFormat: Text.PlainText
    color: root.ink
    font.family: Style.font.family
    font.pixelSize: Style.font.body
  }

  component Heading: Label {
    font.pixelSize: Style.font.subtitle
    font.bold: true
  }

  component Action: Button {
    foreground: root.ink
    focusable: true
    opacity: enabled ? 1 : 0.45
  }

  component Dot: Rectangle {
    property bool active: false
    implicitWidth: Style.space(9)
    implicitHeight: implicitWidth
    radius: width / 2
    color: active ? Commons.Color.accent : "transparent"
    border.color: active ? Commons.Color.accent : root.ink
    border.width: 1
  }

  component ProfileRow: ColumnLayout {
    required property var profile
    property bool quick: false
    spacing: 0

    Action {
      Layout.fillWidth: true
      leftAlign: true
      text: quick ? profile.name + "  ·  " + root.t(profile.external ? "pair" : profile.active ? "disconnect" : "connect") : profile.name
      selected: !quick && root.selection === profile.name
      enabled: !quick || (!root.busy && !profile.conflict && root.toolsAvailable)
      leftPadding: Style.space(27)
      horizontalPadding: Style.space(27)
      onClicked: {
        if (quick) root.toggle(profile)
        else root.selection = profile.name
      }

      Dot {
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: parent.left
        anchors.leftMargin: Style.space(9)
        active: profile.active
      }
    }

    Label {
      Layout.fillWidth: true
      Layout.leftMargin: Style.space(9)
      visible: text !== ""
      text: {
        const error = root.errorFor(profile.name)
        if (quick && error) return root.t(error)
        if (profile.conflict && quick) return root.t("nameInUse")
        return ""
      }
      font.pixelSize: Style.font.body
      color: Commons.Color.urgent
      wrapMode: Text.Wrap
    }
  }

  PopupCard {
    id: popup
    anchorItem: root
    bar: root.bar
    owner: root
    open: root.popupOpen
    // Unmap the closing popup before Hyprland animates its surface.
    visible: open
    triggerMode: root.busy || picker.visible ? "hover" : "click"
    contentWidth: fittedContentWidth(Style.space(root.toolsAvailable !== true ? 360 : root.mode === "quick" ? 320 : 650))
    contentHeight: {
      if (root.toolsAvailable !== true || (root.mode === "quick" && !root.confirmation))
        return fittedContentHeight(paneLoader.item?.implicitHeight || 1)
      return fittedContentHeight(Style.space(root.confirmation ? 235 : 433))
    }

    Loader {
      id: paneLoader
      anchors.fill: parent
      sourceComponent: root.toolsAvailable !== true ? toolsPane : root.confirmation ? confirmPane : root.mode === "quick" ? quickPane : detailsPane
    }
  }

  Component {
    id: toolsPane

    ColumnLayout {
      spacing: Style.space(8)
      Heading {
        Layout.fillWidth: true
        text: root.t(root.toolsAvailable === null ? "checkingTools" : "missingTools")
        wrapMode: Text.Wrap
      }
      Label {
        Layout.fillWidth: true
        visible: root.toolsAvailable === false
        text: root.t(root.toolsInstallFailed ? "toolsInstallFailed" : "noTools")
        wrapMode: Text.Wrap
      }
      Action {
        visible: root.toolsAvailable === false
        enabled: !packageInstaller.running
        text: root.t(packageInstaller.running ? "installingTools" : "installTools")
        bordered: true
        onClicked: root.installTools()
      }
    }
  }

  Component {
    id: quickPane

    ColumnLayout {
      spacing: Style.space(6)
      Heading { text: root.t("tunnels") }
      Label { visible: !root.profiles.length; text: root.t("noProfiles"); opacity: 0.65 }

      Controls.ScrollView {
        id: quickScroll
        visible: root.profiles.length > 0
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.preferredHeight: {
          let height = 0
          let count = 0
          for (const row of quickRows.children) {
            if (row === quickRepeater) continue
            height += row.implicitHeight + (count ? quickRows.spacing : 0)
            if (++count === 5) break
          }
          return height + topPadding + bottomPadding
        }
        clip: true
        contentWidth: availableWidth
        contentHeight: quickRows.implicitHeight

        ColumnLayout {
          id: quickRows
          width: quickScroll.availableWidth
          spacing: Style.space(3)
          Repeater {
            id: quickRepeater
            model: root.profiles
            ProfileRow { required property var modelData; Layout.fillWidth: true; profile: modelData; quick: true }
          }
        }
      }

      Action {
        visible: !root.profiles.length
        text: root.t("details")
        onClicked: root.showMode("details")
      }
    }
  }

  Component {
    id: detailsPane

    RowLayout {
      spacing: Style.space(14)

      ColumnLayout {
        Layout.preferredWidth: popup.contentWidth * 0.29
        Layout.minimumWidth: Style.space(105)
        Layout.fillHeight: true
        spacing: Style.space(6)

        Heading { text: root.t("tunnels") }

        Controls.ScrollView {
          id: profileScroll
          Layout.fillWidth: true
          Layout.fillHeight: true
          clip: true
          contentWidth: availableWidth

          ColumnLayout {
            width: profileScroll.availableWidth
            spacing: Style.space(3)
            Label { visible: !root.profiles.length; text: root.t("noProfiles"); opacity: 0.65 }
            Repeater {
              model: root.profiles
              ProfileRow { required property var modelData; Layout.fillWidth: true; profile: modelData }
            }
          }
        }

        RowLayout {
          spacing: 0
          Action { iconText: "󰐕"; tooltipText: root.t("add"); Accessible.name: root.t("add"); enabled: !root.busy; onClicked: root.importMenu = !root.importMenu }
          Action {
            iconText: "󰍴"
            tooltipText: root.t("remove")
            Accessible.name: root.t("remove")
            enabled: !!root.selected?.local && !root.busy
            onClicked: root.confirmation = { kind: "remove", name: root.selection }
          }
          Action { iconText: "󰑐"; tooltipText: root.t("refresh"); Accessible.name: root.t("refresh"); enabled: !root.busy; onClicked: root.refresh() }
        }
      }

      Rectangle {
        Layout.fillHeight: true
        Layout.preferredWidth: 1
        color: Qt.alpha(root.ink, 0.16)
      }

      ColumnLayout {
        id: details
        property bool settingsExpanded: false
        property int connectionPhraseIndex: 0
        readonly property var connectionPhrases: [
          root.t("phrase1"),
          root.t("phrase2"),
          root.t("phrase3"),
          root.t("phrase4"),
          root.t("phrase5"),
          root.t("phrase6"),
          root.t("phrase7")
        ]
        readonly property string connectionPhrase: connectionPhrases[connectionPhraseIndex % connectionPhrases.length]
        readonly property bool tunnelPhraseActive: root.popupOpen && !root.importMenu && !!root.selected && root.selected.active && !(root.busy && root.request?.name === root.selection)

        onTunnelPhraseActiveChanged: {
          if (!tunnelPhraseActive) {
            connectionPhraseSwap.stop()
            tunnelMeta.opacity = 1.0
          }
        }

        Connections {
          target: root
          function onPopupOpenChanged() {
            if (!root.popupOpen) details.settingsExpanded = false
          }
        }

        Timer {
          id: connectionPhraseTimer
          interval: 2800
          running: details.tunnelPhraseActive
          repeat: true
          onTriggered: connectionPhraseSwap.restart()
        }

        SequentialAnimation {
          id: connectionPhraseSwap
          PropertyAnimation {
            target: tunnelMeta; property: "opacity"
            to: 0.0; duration: Style.duration(150); easing.type: Easing.OutCubic
          }
          ScriptAction {
            script: details.connectionPhraseIndex = (details.connectionPhraseIndex + 1) % details.connectionPhrases.length
          }
          PropertyAnimation {
            target: tunnelMeta; property: "opacity"
            to: 1.0; duration: Style.duration(200); easing.type: Easing.OutCubic
          }
        }

        Layout.fillWidth: true
        Layout.fillHeight: true
        spacing: Style.space(8)

        Controls.ScrollView {
          id: detailScroll
          Layout.fillWidth: true
          Layout.fillHeight: true
          clip: true
          contentWidth: availableWidth

          ColumnLayout {
            width: detailScroll.availableWidth
            spacing: Style.space(8)

            RowLayout {
              Layout.fillWidth: true
              ColumnLayout {
                Layout.fillWidth: true
                spacing: Style.space(2)

                Heading { text: root.importMenu ? root.t("add") : root.selected ? root.selected.name : root.t("select") }

                Text {
                  id: tunnelMeta
                  Layout.fillWidth: true
                  textFormat: Text.PlainText
                  text: {
                    if (root.importMenu || !root.selected) return ""
                    if (root.busy && root.request?.name === root.selection) return root.t("busy").toUpperCase()
                    if (root.selected.active) return details.connectionPhrase.toUpperCase()
                    return root.t("disconnected").toUpperCase()
                  }
                  visible: text !== ""
                  color: Qt.darker(root.ink, 1.4)
                  font.family: Style.font.family
                  font.pixelSize: Style.font.caption
                  font.bold: true
                  font.letterSpacing: 1.2
                  elide: Text.ElideRight
                }
              }
              Action {
                visible: !!root.selected?.local && !root.importMenu
                enabled: !root.busy && !root.selected?.external && !root.selected?.conflict
                iconText: "󰏫"
                tooltipText: root.t("editProfile")
                Accessible.name: root.t("editProfile")
                selected: !!root.editDraft
                onClicked: {
                  if (root.editDraft) return
                  root.perform("editFields", root.selection, [root.selection])
                }
              }
            }
            Label {
              Layout.fillWidth: true
              visible: text !== ""
              text: {
                const code = root.errorFor("") || root.errorFor(root.selection) || (root.selected?.conflict ? "nameInUse" : "")
                return code ? root.t(code) : ""
              }
              wrapMode: Text.Wrap
              color: Commons.Color.urgent
            }
            Label { visible: root.busy; text: root.t("busy"); opacity: 0.65 }

            ColumnLayout {
              visible: root.importMenu
              Layout.fillWidth: true
              Action { text: root.t("chooseFile"); onClicked: root.chooseFile() }
              Action { text: root.t("fromSystem"); enabled: !root.busy; onClicked: root.perform("listSystem") }
              Label { visible: root.systemProfiles !== null && !root.systemProfiles.length; text: root.t("systemEmpty") }
              Repeater {
                model: root.systemProfiles || []
                Action {
                  required property string modelData
                  text: modelData
                  enabled: !root.busy
                  onClicked: root.perform("importSystem", "", [modelData])
                }
              }
              Action {
                text: root.t("cancel")
                onClicked: { root.importMenu = false; root.systemProfiles = null }
              }
            }

            GridLayout {
              visible: !!root.selected && !root.importMenu && !root.editDraft
              columns: 2
              columnSpacing: Style.space(12)
              rowSpacing: Style.space(4)
              Layout.fillWidth: true

              Label { text: root.t("interface"); opacity: 0.68 }
              Label { Layout.fillWidth: true; text: root.selected?.name || "—" }
              Label { text: root.t("addresses"); opacity: 0.68 }
              Label { Layout.fillWidth: true; text: root.selected?.addresses || "—"; wrapMode: Text.WrapAnywhere }
              Label { text: root.t("endpoints"); opacity: 0.68 }
              Label { Layout.fillWidth: true; text: root.selected?.endpoints || "—"; wrapMode: Text.WrapAnywhere }
              Label { text: "AllowedIPs"; opacity: 0.68; Layout.alignment: Qt.AlignTop }
              Label { Layout.fillWidth: true; text: root.selected?.allowedIPs || "—"; wrapMode: Text.WrapAnywhere }
            }


            ColumnLayout {
              visible: !!root.editDraft && !root.importMenu
              enabled: !root.busy
              Layout.fillWidth: true
              spacing: Style.space(6)

              Label { text: root.t("interface") }
              TextField {
                Layout.fillWidth: true
                foreground: root.ink
                readOnly: root.editDraft?.renameable === false
                text: root.editDraft?.name || ""
                Accessible.name: root.t("interface")
                onTextEdited: root.editDraft.name = text
              }

              Label { text: root.t("addresses") }
              TextField {
                Layout.fillWidth: true
                foreground: root.ink
                text: root.editDraft?.addresses || ""
                Accessible.name: root.t("addresses")
                onTextEdited: root.editDraft.addresses = text
              }

              Repeater {
                model: root.editDraft?.peers || []
                ColumnLayout {
                  required property int index
                  required property var modelData
                  Layout.fillWidth: true
                  spacing: Style.space(6)
                  Heading {
                    visible: (root.editDraft?.peers.length || 0) > 1
                    text: root.t("editPeer").arg(Commons.I18n.formatNumber(index + 1))
                  }
                  Label { text: root.t("endpoints") }
                  TextField {
                    Layout.fillWidth: true
                    foreground: root.ink
                    text: modelData.endpoint
                    Accessible.name: root.t("endpoints")
                    onTextEdited: root.editDraft.peers[index].endpoint = text
                  }
                  Label { text: "AllowedIPs" }
                  TextField {
                    Layout.fillWidth: true
                    foreground: root.ink
                    text: modelData.allowedIPs
                    Accessible.name: "AllowedIPs"
                    onTextEdited: root.editDraft.peers[index].allowedIPs = text
                  }
                }
              }

              RowLayout {
                Layout.alignment: Qt.AlignRight
                Action {
                  iconText: "󰅖"
                  tooltipText: root.t("cancel")
                  Accessible.name: root.t("cancel")
                  onClicked: root.editDraft = null
                }
                Action {
                  iconText: "󰄬"
                  tooltipText: root.t("saveProfile")
                  Accessible.name: root.t("saveProfile")
                  onClicked: root.perform("saveProfile", root.selection,
                    [root.selection, "check", "", JSON.stringify(root.editDraft)])
                }
              }
            }

            Action {
              visible: !!root.selected && !root.importMenu && !root.editDraft
              text: root.t(root.selected?.external ? (root.selected.local ? "pair" : "choosePair") : root.selected?.active ? "disconnect" : "connect")
              bordered: true
              enabled: !root.busy && root.toolsAvailable && !!root.selected && !root.selected.conflict
              onClicked: root.toggle(root.selected)
            }

            RowLayout {
              Layout.fillWidth: true
              visible: !!root.selected && !root.importMenu && !root.editDraft
              Label { Layout.fillWidth: true; text: root.t("boot"); wrapMode: Text.Wrap }
              ToggleSwitch {
                checked: !!root.selected?.boot
                busy: root.busy
                onToggled: {
                  const name = root.selection
                  root.perform(checked ? "disable" : "enable", name, [name, "check", ""])
                }
              }
            }

            Rectangle {
              Layout.fillWidth: true
              Layout.preferredHeight: 1
              visible: !root.importMenu
              color: Qt.alpha(root.ink, 0.16)
            }

            Heading { visible: !root.importMenu; text: root.t("traffic") }

            ColumnLayout {
              Layout.fillWidth: true
              visible: !root.helperInstalled && !root.importMenu
              Label { Layout.fillWidth: true; text: root.t("installHint"); wrapMode: Text.Wrap }
              Action { text: root.t("install"); bordered: true; enabled: !root.busy; onClicked: root.perform("install") }
            }

            ColumnLayout {
              Layout.fillWidth: true
              visible: root.helperInstalled && !root.importMenu
              spacing: Style.space(6)

              Label {
                text: root.t("handshake") + "  ·  " + (
                  !root.lastMetric ? "—" : !root.lastMetric.handshake ? root.t("never") :
                  new Date(root.lastMetric.handshake * 1000).toLocaleString(Qt.locale(Commons.I18n.formatLocale), Locale.ShortFormat))
              }

              RowLayout {
                spacing: Style.space(15)
                Label {
                  text: root.t("upload") + "  " + (root.samples.length ? root.speed(root.samples[root.samples.length - 1].upload) : "—")
                  color: Commons.Color.accent
                }
                Label {
                  text: root.t("download") + "  " + (root.samples.length ? root.speed(root.samples[root.samples.length - 1].download) : "—")
                }
              }

              Item {
                Layout.fillWidth: true
                Layout.preferredHeight: Style.space(110)
                TrafficChart { anchors.fill: parent; samples: root.samples }
                Label {
                  anchors.centerIn: parent
                  visible: root.samples.length < 2
                  text: root.t(root.selected?.external ? "pairMetrics" : root.metricsFailed ? "metricsFailed" : root.selected?.active ? "waiting" : "offline")
                  opacity: 0.72
                }
              }
            }
          }
        }

        Rectangle {
          id: settingsDrawer
          property real animatedHeight: details.settingsExpanded ? settingsCol.implicitHeight + Style.space(20) : 0
          Behavior on animatedHeight {
            NumberAnimation { duration: Style.duration(220); easing.type: Easing.OutCubic }
          }

          Layout.fillWidth: true
          Layout.preferredHeight: animatedHeight
          Layout.maximumHeight: animatedHeight
          visible: details.settingsExpanded || animatedHeight > 0
          clip: true
          color: Qt.alpha(root.ink, 0.05)
          border.color: Qt.alpha(root.ink, 0.14)
          border.width: 1
          radius: Style.cornerRadius
          opacity: details.settingsExpanded ? 1 : 0
          Behavior on opacity {
            NumberAnimation { duration: Style.duration(180); easing.type: Easing.OutCubic }
          }

          ColumnLayout {
            id: settingsCol
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.margins: Style.space(10)
            spacing: Style.space(8)

            RowLayout {
              Layout.fillWidth: true
              spacing: Style.space(6)

              Text {
                textFormat: Text.PlainText
                text: "󰒓"
                color: Commons.Color.accent
                font.family: Style.font.family
                font.pixelSize: Style.font.caption
              }

              Text {
                textFormat: Text.PlainText
                text: root.t("settings")
                color: root.ink
                font.family: Style.font.family
                font.pixelSize: Style.font.caption
                font.bold: true
              }
            }

            RowLayout {
              Layout.fillWidth: true
              Label { Layout.fillWidth: true; text: root.t("count"); wrapMode: Text.Wrap }
              ToggleSwitch {
                checked: root.showActiveCount
                busy: countSetting.running
                onToggled: root.changeCount()
              }
            }
          }
        }

        Action {
          Layout.alignment: Qt.AlignRight
          iconText: "󰒓"
          tooltipText: root.t("settings")
          Accessible.name: root.t("settings")
          selected: details.settingsExpanded
          onClicked: details.settingsExpanded = !details.settingsExpanded
        }
      }
    }
  }

  Component {
    id: confirmPane

    ColumnLayout {
      spacing: Style.space(8)
      Heading { text: root.confirmation?.name || "" }
      Label {
        Layout.fillWidth: true
        text: root.confirmation?.kind === "hooks" ? root.t("hookWarning") : root.t(root.confirmation?.kind === "pair" ? "pairPrompt" : "removePrompt").arg(root.confirmation?.name || "")
        wrapMode: Text.Wrap
      }

      RowLayout {
        Action {
          text: root.t(root.confirmation?.kind === "hooks" ? "yes" : root.confirmation?.kind === "pair" ? "pair" : "confirmRemove")
          bordered: true
          onClicked: {
            if (root.confirmation.kind === "hooks") root.approveHooks("once")
            else {
              const name = root.confirmation.name
              const pair = root.confirmation.kind === "pair"
              root.confirmation = null
              root.perform(pair ? "pair" : "remove", name, pair ? [name, "check", ""] : [name])
            }
          }
        }
        Action {
          text: root.t(root.confirmation?.kind === "hooks" ? "no" : "cancel")
          onClicked: root.confirmation = null
        }
      }

      Action {
        Layout.fillWidth: true
        leftAlign: true
        visible: root.confirmation?.kind === "hooks"
        text: root.t("remember")
        onClicked: root.approveHooks("remember")
      }

      Item { Layout.fillHeight: true }
    }
  }
}
