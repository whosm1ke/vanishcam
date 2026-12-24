import QtQuick
import QtQuick.Templates as T

// On: the plate is on the right and the brass mark on the left.
T.Switch {
    id: toggle
    property bool on: false
    property string name: ""
    signal picked(bool on)
    checked: on
    implicitWidth: 60
    implicitHeight: 32
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    opacity: enabled ? 1 : 0.45
    onToggled: picked(checked)
    Accessible.name: name
    Accessible.role: Accessible.CheckBox
    Keys.onReturnPressed: { toggle.toggle(); picked(checked) }
    background: Item {}
    indicator: Rectangle {
        width: 60
        height: 32
        radius: 8
        color: Theme.recess
        Rectangle { x: 1; y: 0; width: parent.width - 2; height: 8; radius: 8; gradient: Gradient { GradientStop { position: 0; color: Theme.shade } GradientStop { position: 1; color: "transparent" } } opacity: 0.6 }
        Rectangle { x: toggle.checked ? 8 : 38; y: 14; width: 14; height: 5; radius: 2.5; color: toggle.checked ? Theme.brass : Theme.slit }
        Rectangle {
            x: toggle.checked ? 31 : 3
            y: 3
            width: 26
            height: 26
            radius: 6
            color: toggle.hovered ? Theme.hover(toggle.checked ? Theme.plate : Theme.key) : toggle.checked ? Theme.plate : Theme.key
            Behavior on x { NumberAnimation { duration: Theme.turn; easing.type: Easing.OutCubic } }
            Rectangle { z: -1; y: 2; width: parent.width; height: parent.height; radius: 6; color: Theme.cast }
        }
        Focus { of: toggle }
    }
}
