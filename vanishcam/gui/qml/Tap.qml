import QtQuick
import QtQuick.Templates as T

// An invisible button for tiles and lines whose look is drawn by the page.
T.AbstractButton {
    id: tap
    property string name
    property bool on: false
    default property alias extra: body.data
    focusPolicy: Qt.StrongFocus
    hoverEnabled: true
    Accessible.role: Accessible.RadioButton
    Accessible.name: name
    Accessible.checked: on
    Keys.onReturnPressed: click()
    background: Item { Focus { of: tap; anchors.margins: -1; radius: 10 } }
    contentItem: Item { id: body }
}
