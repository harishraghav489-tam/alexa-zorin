import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

ApplicationWindow {
    id: win
    visible: !compact
    property bool compact: wakeMode
    width: 960; height: 720
    minimumWidth: 460; minimumHeight: 570
    title: "Alexa · Local workspace"
    color: "#151c19"
    property bool sidebar: width >= 720
    property bool activeTurn: false
    property bool voiceDraft: false
    property var folders: [approvedRoot]
    readonly property color mint: "#68edb3"

    function setExpanded(expand) {
        compact = !expand
        if (expand) {
            win.showFullScreen()
            win.raise()
            win.requestActivate()
            query.forceActiveFocus()
        } else {
            win.hide()
        }
    }
    onVisibilityChanged: if (win.visibility === Window.Minimized) Qt.callLater(setExpanded, false)

    function draft(text) {
        voiceDraft = false
        query.text = text
        query.forceActiveFocus()
        query.cursorPosition = text.length
    }
    function send() {
        let value = query.text.trim()
        if (!value || landing.busy) return
        activeTurn = true
        if (voiceDraft) landing.submitVoice(value)
        else landing.submit(value)
        voiceDraft = false
    }
    Connections {
        target: landing
        function onTranscriptReady(text) { win.activeTurn = true; win.draft(text); win.voiceDraft = true }
        function onFoldersUpdated(paths) { win.folders = paths }
        function onAwakened() {
            win.activeTurn = true
        }
        function onDisplayMode(expand) { win.setExpanded(expand) }
        function onChanged() {
            if (landing.busy) win.voiceDraft = false
            if (wakeMode && landing.message.startsWith("Wake listener stopped:")) {
                win.setExpanded(true)
                win.activeTurn = true
            }
        }
    }
    component Chip: Button {
        id: chip
        property bool bare: false
        property color ink: "#bfd0c6"
        leftPadding: 12; rightPadding: 12; topPadding: 7; bottomPadding: 7
        contentItem: Text {
            text: chip.text; textFormat: Text.PlainText
            color: chip.enabled ? chip.ink : "#6d7a74"
            elide: Text.ElideRight; font.pixelSize: 13
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 12
            color: chip.hovered || chip.activeFocus ? "#2a3932" : chip.bare ? "transparent" : "#17221d"
            border.color: chip.activeFocus ? win.mint : chip.bare ? "transparent" : "#304038"
        }
    }
    component Kicker: Label {
        color: "#81978a"; font.pixelSize: 10; font.letterSpacing: 2
    }

    RowLayout {
        anchors.fill: parent; spacing: 0
        Rectangle {
            visible: win.sidebar
            Layout.preferredWidth: Math.min(228, win.width * 0.265)
            Layout.fillHeight: true
            color: "#121917"; border.color: "#243029"
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 16; spacing: 9
                Label { text: "✧   A L E X A"; color: win.mint; font.bold: true; font.pixelSize: 17 }
                Item { Layout.preferredHeight: 8 }
                Chip {
                    text: "＋   New conversation"; Layout.fillWidth: true; ink: "#b9f7d7"
                    enabled: !landing.busy
                    onClicked: { landing.newChat(); win.activeTurn = false; win.draft("") }
                }
                Item { Layout.preferredHeight: 7 }
                Kicker { text: "WORKSPACE" }
                Chip { text: "＋   Add folder"; visible: !explorerMode; Layout.fillWidth: true; enabled: !landing.busy
                    onClicked: { landing.cancelVoice(); win.voiceDraft = false; folderPicker.open() } }
                Chip { text: "▱   My files"; bare: true; Layout.fillWidth: true; enabled: !landing.busy
                    onClicked: { win.activeTurn = true; landing.openWorkspace() } }
                Item { Layout.fillHeight: true }
                Chip { text: "ⓘ   Workspace details"; bare: true; onClicked: details.open() }
                Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: "#28342d" }
                Label { text: "◉   Personal workspace"; color: "#d8e4dc" }
                Label { text: "       Local interface"; color: "#899c90"; font.pixelSize: 12 }
            }
        }
        Item {
            id: panel
            Layout.fillWidth: true; Layout.fillHeight: true; clip: true
            Canvas {
                anchors.fill: parent
                onWidthChanged: requestPaint()
                onHeightChanged: requestPaint()
                onPaint: {
                    let c = getContext("2d")
                    let g = c.createLinearGradient(0, 0, width, height)
                    g.addColorStop(0, "#13201a"); g.addColorStop(0.48, "#19261f"); g.addColorStop(1, "#301a23")
                    c.fillStyle = g; c.fillRect(0, 0, width, height)
                    c.strokeStyle = "#315843"; c.beginPath()
                    c.moveTo(width*.34, 0); c.bezierCurveTo(width*.30,height*.22,width*.70,height*.18,width*.97,0); c.stroke()
                    c.strokeStyle = "#503039"; c.beginPath()
                    c.moveTo(width*.39,height); c.quadraticCurveTo(width*.63,height*.64,width,height*.69); c.stroke()
                }
            }
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 18; spacing: 9
                RowLayout {
                    Layout.fillWidth: true
                    Chip { text: "◫"; bare: true; Accessible.name: "Toggle sidebar"; onClicked: win.sidebar = !win.sidebar }
                    Label { text: "Alexa Assistant"; color: "#ebf5ee"; font.bold: true }
                    Item { Layout.fillWidth: true }
                    Chip { text: "◉  Corner orb"; onClicked: win.setExpanded(false) }
                    Chip { text: wakeMode ? "●  Wake mode" : "●  Local interface"; ink: win.mint; onClicked: details.open() }
                }
                Item { Layout.fillHeight: !win.activeTurn; Layout.preferredHeight: win.activeTurn ? 0 : 8 }
                Item {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredWidth: 86; Layout.preferredHeight: win.activeTurn ? 44 : 86
                    Rectangle {
                        id: orb
                        objectName: "orb"; anchors.centerIn: parent
                        width: parent.height * 0.76; height: width; radius: width*.28
                        rotation: 45; color: "#1a3226"; border.color: "#427658"
                        Rectangle { anchors.fill: parent; anchors.margins: 7; radius: parent.radius*.8
                            color: "#1b2c23"; border.color: "#2d4837" }
                        Text { anchors.centerIn: parent; text: "✧"; rotation: -45; color: win.mint; font.pixelSize: parent.width*.66 }
                        SequentialAnimation on scale {
                            loops: Animation.Infinite
                            NumberAnimation { to: 0.90; duration: landing.busy ? 450 : 1250; easing.type: Easing.InOutSine }
                            NumberAnimation { to: 1; duration: landing.busy ? 450 : 1250; easing.type: Easing.InOutSine }
                        }
                    }
                }
                Kicker { Layout.alignment: Qt.AlignHCenter; text: "YOUR DIGITAL COMPANION"; color: win.mint }
                Label {
                    visible: !win.activeTurn; Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                    text: "What can I do for you?"; color: "#e5fbec"
                    font.pixelSize: Math.min(42, panel.width / 13); font.weight: Font.Medium
                }
                Label { visible: !win.activeTurn; Layout.alignment: Qt.AlignHCenter
                    text: "A little more clarity. A lot more possibilities."; color: "#a0ada4"; font.pixelSize: 13 }
                Item { Layout.preferredHeight: win.activeTurn ? 0 : 12 }
                Rectangle {
                    Layout.fillWidth: true; Layout.preferredHeight: 112
                    radius: 19; color: "#32282e29"; border.color: query.activeFocus ? "#4c705a" : "#39483e"
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 12
                        TextField {
                            id: query; objectName: "query"; Layout.fillWidth: true
                            focus: true; maximumLength: 2000
                            placeholderText: "Ask me anything…"; placeholderTextColor: "#98a89d"
                            color: "#edf8ef"; selectionColor: "#357657"; background: null
                            onAccepted: win.send()
                            onTextEdited: if (win.voiceDraft) landing.editVoice(text)
                            Keys.onEscapePressed: { landing.cancelVoice(); win.voiceDraft = false; query.clear() }
                        }
                        RowLayout {
                            Item { Layout.fillWidth: true }
                            Chip {
                                objectName: "microphone"
                                text: landing.micOn ? "Mic on" : "Mic off"; Accessible.name: "Toggle hands-free listening"
                                enabled: !landing.busy
                                onClicked: landing.toggleMic()
                            }
                        }
                    }
                }
                ScrollView {
                    visible: win.activeTurn; Layout.fillWidth: true; Layout.preferredHeight: 110
                    contentWidth: availableWidth; clip: true
                    TextArea { text: landing.message; textFormat: TextEdit.PlainText
                        readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap
                        color: "#dbece0"; background: null }
                }
                ListView {
                    objectName: "results"; visible: win.activeTurn
                    Layout.fillWidth: true; Layout.fillHeight: true
                    clip: true; spacing: 4; model: landing.paths
                    ScrollBar.vertical: ScrollBar {}
                    delegate: Chip {
                        required property int index
                        required property string modelData
                        width: ListView.view.width; text: modelData
                        onClicked: landing.openRow(index)
                    }
                }
                Item { Layout.fillHeight: !win.activeTurn }
                Kicker { Layout.alignment: Qt.AlignHCenter; text: "ALEXA   /   PRIVATE BY DESIGN" }
            }
        }
    }
    FolderDialog {
        id: folderPicker
        title: "Approve folder for local filename search and document reading"
        onAccepted: { win.activeTurn = true; landing.approveFolder(selectedFolder) }
    }
    Dialog {
        id: details; anchors.centerIn: parent; width: Math.min(420, win.width-48)
        title: "Personal workspace"; modal: true; standardButtons: Dialog.Close
        contentItem: Label { textFormat: Text.PlainText; wrapMode: Text.WrapAnywhere
            text: (explorerMode ? "Explorer search: readable files and folders on mounted storage." :
                                  "Approved folders:\n" + win.folders.join("\n")) +
                  "\n\nSpeak while Mic is on, or type and press Enter. Dictation sends after 1 second. Escape cancels it." }
    }
}
