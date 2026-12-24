import QtQuick
import QtQuick.Templates as T

// A small sheet over the page: a question or a name.
T.Popup {
    id: sheet
    property string title
    property string text
    property string yes: Theme.t("common.save")
    property string no: Theme.t("common.cancel")
    property bool ask: false                     // whether to ask for a name
    property bool risky: false                   // "yes" loses something: the main button is the safe one
    property string value
    property string problem
    property var check: null                     // function(name) -> an explanation or ""
    default property alias extra: middle.data
    signal accepted()
    function done() {
        problem = check ? check(field.text.trim()) : ""
        if (problem === "") { value = field.text.trim(); close(); accepted() }
    }
    parent: T.Overlay.overlay
    anchors.centerIn: parent
    modal: true
    focus: true
    padding: 24
    width: Math.min(440, parent ? parent.width - 32 : 440)
    implicitHeight: contentItem.implicitHeight + 48
    closePolicy: T.Popup.CloseOnEscape | T.Popup.CloseOnPressOutside
    onOpened: { problem = ""; if (ask) { field.text = value; field.selectAll(); field.forceActiveFocus() } else (risky ? stay : confirm).forceActiveFocus() }
    T.Overlay.modal: Rectangle { color: "#66101612" }
    background: Rectangle { radius: 12; color: Theme.body; border { width: 1; color: Theme.edge } }
    contentItem: Column {
        spacing: 14
        Txt { width: parent.width; text: sheet.title; size: 20; font.weight: Font.DemiBold; wrapMode: Text.Wrap; Accessible.role: Accessible.Heading }
        Txt { width: parent.width; visible: text !== ""; text: sheet.text; color: Theme.ink2; wrapMode: Text.Wrap }
        Field { id: field; visible: sheet.ask; width: parent.width; name: sheet.title; onAccepted: sheet.done() }
        Column { id: middle; width: parent.width; spacing: 12 }
        Txt { width: parent.width; visible: text !== ""; text: sheet.problem; color: Theme.err; wrapMode: Text.Wrap; Accessible.role: Accessible.AlertMessage }
        Row {
            spacing: 8
            Key { id: confirm; kind: sheet.risky ? "key" : "plate"; text: sheet.yes; onClicked: sheet.done() }
            Key { id: stay; kind: sheet.risky ? "plate" : "key"; text: sheet.no; onClicked: sheet.close() }
        }
    }
}
