import QtQuick
import QtQuick.Templates as T

T.TextField {
    id: field
    property string name: ""
    implicitWidth: 236
    implicitHeight: 40
    leftPadding: 12
    rightPadding: 12
    verticalAlignment: Text.AlignVCenter
    font { family: Theme.font; pixelSize: 14 }
    color: Theme.ink
    placeholderTextColor: Theme.inkRecess
    selectionColor: Theme.plate
    selectedTextColor: Theme.plateInk
    selectByMouse: true
    maximumLength: 60
    Accessible.name: name
    background: Rectangle {
        radius: 8
        color: Theme.recess
        border { width: field.activeFocus ? 2 : 0; color: Theme.ink }
        Shade { radius: 8; opacity: 0.5 }
        Txt { visible: field.text === "" && field.preeditText === ""; x: field.leftPadding; height: parent.height; text: field.placeholderText; color: Theme.inkRecess }
    }
}
