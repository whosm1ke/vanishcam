import QtQuick
import QtQuick.Dialogs
import QtQuick.Templates as T

T.AbstractButton {
    id: swatch
    property color value: "white"
    property string name: ""
    signal picked(string value)
    implicitWidth: 114
    implicitHeight: 36
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.name: name + ", " + value
    Keys.onReturnPressed: click()
    onClicked: { dialog.selectedColor = value; dialog.open() }
    ColorDialog { id: dialog; title: swatch.name; onAccepted: swatch.picked(selectedColor.toString()) }
    background: Item {
        Rectangle { y: 2; width: parent.width; height: parent.height; radius: 8; color: Theme.edge }
        Rectangle { width: parent.width; height: parent.height; radius: 8; color: swatch.hovered ? Theme.hover(Theme.key) : Theme.key }
        Focus { of: swatch }
    }
    contentItem: Item {
        Rectangle { x: 6; anchors.verticalCenter: parent.verticalCenter; width: 24; height: 24; radius: 5; color: swatch.value; border { width: 1; color: "#40000000" } }
        Txt { x: 40; height: parent.height; size: 13; text: swatch.value.toString().toUpperCase() }
    }
}
