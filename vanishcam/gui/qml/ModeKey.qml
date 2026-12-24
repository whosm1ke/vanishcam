import QtQuick
import QtQuick.Templates as T

// A latching key: an enabled mode stays pressed. A key with an arrow opens a page instead.
T.AbstractButton {
    id: mode
    property bool on: false
    property string full: ""
    property string note: ""                     // what the mode does: under the name, or in the tooltip when there is no room
    property bool roomy: false
    property bool opens: false
    implicitHeight: 62
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.role: opens ? Accessible.Button : Accessible.CheckBox
    Accessible.name: full
    Accessible.description: note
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
            visible: !mode.roomy
            anchors.centerIn: parent
            anchors.verticalCenterOffset: mode.on || mode.down ? 3 : 0
            spacing: 8
            width: parent.width
            Item { anchors.horizontalCenter: parent.horizontalCenter; width: 26; height: 5; Rectangle { visible: !mode.opens; anchors.fill: parent; radius: 2.5; color: mode.on ? Theme.brass : Theme.slit } Icon { visible: mode.opens; anchors.centerIn: parent; name: "next"; size: 13; color: Theme.ink2 } }
            Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: mode.text; font.weight: Font.Medium; size: mode.width < 90 ? 13 : 14; elide: Text.ElideRight }
        }
        Item {
            visible: mode.roomy
            anchors { fill: parent; leftMargin: 12; rightMargin: 12 }
            anchors.topMargin: mode.on || mode.down ? 3 : 0
            Txt { y: 11; width: parent.width - 26; text: mode.text; font.weight: Font.DemiBold; elide: Text.ElideRight }
            Rectangle { visible: !mode.opens; anchors.right: parent.right; y: 19; width: 18; height: 5; radius: 2.5; color: mode.on ? Theme.brass : Theme.slit }
            Icon { visible: mode.opens; anchors.right: parent.right; y: 14; name: "next"; size: 14; color: Theme.ink2 }
            Txt { y: 32; width: parent.width + 6; text: mode.note; size: 12; color: Theme.ink2; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 10 }
        }
    }
    Hint { of: mode; text: mode.roomy ? (mode.full !== mode.text ? mode.full : "") : mode.full + ": " + mode.note }
}
