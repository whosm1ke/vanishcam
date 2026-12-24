import QtQuick
import QtQuick.Templates as T

// A latching key: an enabled mode stays pressed.
T.AbstractButton {
    id: mode
    property bool on: false
    property string full: ""
    implicitHeight: 62
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.role: Accessible.CheckBox
    Accessible.name: full
    Accessible.checked: on
    Keys.onReturnPressed: click()
    background: Item {
        Rectangle { visible: !mode.on; y: 3; width: parent.width; height: parent.height; radius: 8; color: Theme.edge }
        Rectangle {
            y: mode.on || mode.down ? 3 : 0
            width: parent.width
            height: parent.height
            radius: 8
            color: mode.on ? Theme.soft : mode.hovered ? Theme.hover(Theme.key) : Theme.key
            border { width: mode.on ? 1 : 0; color: Theme.edge }
            Behavior on y { NumberAnimation { duration: Theme.press } }
        }
        Focus { of: mode }
    }
    contentItem: Item {
        Column {
            anchors.centerIn: parent
            anchors.verticalCenterOffset: mode.on || mode.down ? 3 : 0
            spacing: 8
            width: parent.width
            Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: 26; height: 5; radius: 2.5; color: mode.on ? Theme.brass : Theme.slit }
            Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: mode.text; font.weight: Font.Medium; size: mode.width < 90 ? 13 : 14; elide: Text.ElideRight }
        }
    }
    Hint { of: mode; text: mode.full !== mode.text ? mode.full : "" }
}
