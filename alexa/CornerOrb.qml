import QtQuick
import QtQuick.Window

Window {
    visible: workspaceWindow ? workspaceWindow.compact : false
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    width: 68; height: 68
    x: orbRight - width - 18; y: orbBottom - height - 18
    title: "Alexa - Corner orb"
    color: "transparent"
    Rectangle {
        anchors.centerIn: parent; width: 58; height: 58; radius: 29
        color: landing.micOn ? "#18372a" : "#353b39"; border.color: "#68edb3"; border.width: 2
        Text { anchors.centerIn: parent; text: "✧"; color: "#68edb3"; font.pixelSize: 35 }
        SequentialAnimation on scale {
            loops: Animation.Infinite
            NumberAnimation { to: 0.92; duration: landing.busy ? 400 : 1100 }
            NumberAnimation { to: 1; duration: landing.busy ? 400 : 1100 }
        }
        MouseArea {
            anchors.fill: parent; acceptedButtons: Qt.LeftButton | Qt.RightButton
            onClicked: function(mouse) {
                if (mouse.button === Qt.RightButton) Qt.quit()
                else workspaceWindow.setExpanded(true)
            }
        }
    }
}
