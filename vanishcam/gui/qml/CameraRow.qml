import QtQuick
import QtQuick.Templates as T

T.AbstractButton {
    id: row
    property string name
    property bool on: false
    signal picked()
    implicitHeight: 56
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.role: Accessible.RadioButton
    Accessible.name: name
    Accessible.checked: on
    Keys.onReturnPressed: click()
    onClicked: picked()
    background: Item {
        Rectangle { visible: !row.on; y: 2; width: parent.width; height: parent.height; radius: 8; color: Theme.edge }
        Rectangle { width: parent.width; height: parent.height; radius: 8; color: row.on ? Theme.soft : row.hovered ? Theme.hover(Theme.key) : Theme.key; border { width: row.on ? 1 : 0; color: Theme.edge } }
        Focus { of: row }
    }
    contentItem: Item {
        Rectangle { x: 14; anchors.verticalCenter: parent.verticalCenter; width: 18; height: 18; radius: 9; color: Theme.key; border { width: row.on ? 5 : 1.5; color: row.on ? Theme.plate : Theme.slit } }
        Column {
            x: 44
            width: parent.width - 58
            anchors.verticalCenter: parent.verticalCenter
            Txt { width: parent.width; elide: Text.ElideRight; text: row.name; font.weight: Font.Medium }
            Txt { visible: row.on; text: S.cameraLive ? Theme.t("setup.now_in_the_preview") : Theme.t("setup.turning_on"); size: 13; color: Theme.ink2 }
        }
    }
}
