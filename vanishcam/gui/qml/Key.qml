import QtQuick
import QtQuick.Templates as T

// A button of three kinds: key is an ordinary one, plate is the main action, quiet is an underlined secondary action.
T.AbstractButton {
    id: button
    property string kind: "key"
    property string sign: ""
    property int pad: sign !== "" && text === "" ? 0 : 16
    property int size: 14
    property string hint: ""
    readonly property color face: kind === "plate" ? Theme.plate : kind === "key" ? Theme.key : hovered ? Theme.soft : "transparent"
    readonly property color letter: kind === "plate" ? Theme.plateInk : Theme.ink

    implicitWidth: Math.max(implicitHeight, line.implicitWidth + 2 * pad)
    implicitHeight: 44
    opacity: enabled ? 1 : 0.45
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.name: text !== "" ? text : hint
    Accessible.role: Accessible.Button
    Keys.onReturnPressed: click()
    Keys.onEnterPressed: click()

    background: Item {
        Rectangle { visible: button.kind !== "quiet"; y: 2; width: parent.width; height: parent.height; radius: 8; color: button.kind === "plate" ? Theme.plateLow : Theme.edge }
        Rectangle {
            y: button.down && button.kind !== "quiet" ? 2 : 0
            width: parent.width
            height: parent.height
            radius: 8
            color: button.hovered && button.kind !== "quiet" ? Theme.hover(button.face) : button.face
            Behavior on y { NumberAnimation { duration: Theme.press } }
            Rectangle { visible: button.kind === "plate"; anchors { fill: parent; margins: 0 } radius: 8; color: "transparent"; border { width: 1; color: Theme.plateHigh } opacity: 0.55 }
        }
        Focus { of: button }
    }
    contentItem: Item {
        Row {
            id: line
            anchors.centerIn: parent
            anchors.verticalCenterOffset: button.down && button.kind !== "quiet" ? 2 : 0
            spacing: 8
            Icon { visible: button.sign !== ""; name: button.sign; color: button.letter; anchors.verticalCenter: parent.verticalCenter }
            Txt {
                visible: button.text !== ""
                text: button.text
                size: button.size
                color: button.letter
                font.weight: button.kind === "plate" ? Font.DemiBold : Font.Medium
                font.underline: button.kind === "quiet"
            }
        }
    }
    Hint { text: button.hint; of: button }
}
