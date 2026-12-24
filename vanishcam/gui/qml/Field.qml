import QtQuick
import QtQuick.Templates as T

T.TextField {
    id: field
    property string name: ""
    property bool clearable: false
    implicitWidth: 236
    implicitHeight: 40
    leftPadding: 12
    rightPadding: clearable ? 36 : 12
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
        Txt { width: parent.width - field.leftPadding - 8; elide: Text.ElideRight; visible: field.text === "" && field.preeditText === ""; x: field.leftPadding; height: parent.height; text: field.placeholderText; color: Theme.inkRecess }
    }
    Key { visible: field.clearable && field.text !== ""; anchors { right: parent.right; rightMargin: 3; verticalCenter: parent.verticalCenter } kind: "quiet"; sign: "no"; hint: Theme.t("settings.clear_the_search"); implicitWidth: 30; implicitHeight: 30; onClicked: { field.clear(); field.forceActiveFocus() } }
}
