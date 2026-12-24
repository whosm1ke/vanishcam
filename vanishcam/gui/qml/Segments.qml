import QtQuick
import QtQuick.Templates as T

// One of several: the chosen one is pressed and has a brass mark.
Row {
    id: segments
    property var choices: []
    property var current
    property bool raw: false
    signal picked(var value)
    spacing: 6
    Repeater {
        model: segments.choices
        T.AbstractButton {
            id: part
            required property var modelData
            readonly property bool on: modelData.value === segments.current
            implicitHeight: 38
            implicitWidth: line.implicitWidth + 28
            hoverEnabled: true
            focusPolicy: Qt.StrongFocus
            text: segments.raw ? modelData.label : Theme.t(modelData.label)
            Accessible.role: Accessible.RadioButton
            Accessible.name: text
            Accessible.checked: on
            Keys.onReturnPressed: click()
            onClicked: segments.picked(modelData.value)
            background: Item {
                Rectangle { visible: !part.on; y: 2; width: parent.width; height: parent.height; radius: 8; color: Theme.edge }
                Rectangle { y: part.on || part.down ? 2 : 0; width: parent.width; height: parent.height; radius: 8; color: part.on ? Theme.soft : part.hovered ? Theme.hover(Theme.key) : Theme.key; border { width: part.on ? 1 : 0; color: Theme.edge } }
                Focus { of: part }
            }
            contentItem: Item {
                Row {
                    id: line
                    anchors.centerIn: parent
                    anchors.verticalCenterOffset: part.on || part.down ? 2 : 0
                    spacing: 8
                    Rectangle { visible: part.on; anchors.verticalCenter: parent.verticalCenter; width: 14; height: 5; radius: 2.5; color: Theme.brass }
                    Txt { text: part.text; font.weight: part.on ? Font.DemiBold : Font.Normal }
                }
            }
        }
    }
}
