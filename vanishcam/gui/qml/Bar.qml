import QtQuick
import QtQuick.Templates as T

T.ScrollBar {
    id: bar
    implicitWidth: 12
    implicitHeight: 12
    padding: 3
    visible: size < 1
    contentItem: Rectangle { implicitWidth: 6; implicitHeight: 6; radius: 3; color: bar.pressed || bar.hovered ? Theme.ink2 : Theme.slit }
}
