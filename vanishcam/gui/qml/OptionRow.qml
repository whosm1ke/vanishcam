import QtQuick

// Any option of the schema. The value lives in S, so changes made by a hotkey or a gesture show up too.
Item {
    id: row
    property var option
    property string label: option.label
    property bool first: false
    readonly property var value: S[option.id]
    readonly property bool wide: width > 420
    readonly property real side: Math.min(244, width * 0.52)
    width: parent ? parent.width : 0
    height: Math.max(option.kind === "slider" ? 48 : 52, words.height + 14)
    Rectangle { visible: !row.first; width: parent.width; height: 1; color: Theme.line }
    Column {
        id: words
        width: parent.width - (control.item ? control.width : 0) - 20
        anchors.verticalCenter: parent.verticalCenter
        Txt { width: parent.width; text: Theme.t(row.label); wrapMode: Text.Wrap }
        Txt { width: parent.width; visible: text !== ""; text: Theme.t(row.option.hint); size: 13; color: Theme.ink2; wrapMode: Text.Wrap }
    }
    Loader {
        id: control
        anchors { right: parent.right; verticalCenter: parent.verticalCenter }
        sourceComponent: ({ slider: slider, "switch": toggle, choice: choice, color: color, text: line })[row.option.kind]
    }
    Component {
        id: slider
        Item {
            width: row.side + 50
            height: 28
            readonly property int digits: row.option.step >= 1 ? 0 : row.option.step >= 0.1 ? 1 : row.option.step >= 0.01 ? 2 : 3
            Slide { width: parent.width - 62; from: row.option.low; to: row.option.high; stepSize: row.option.step; value: row.value; name: Theme.t(row.label); onPicked: value => cfg.set(row.option.key, value) }
            Txt { anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: Number(row.value).toFixed(parent.digits).replace(".", S.language === "en" ? "." : ",") }
        }
    }
    Component { id: toggle; Toggle { on: row.value; name: Theme.t(row.label); onPicked: on => cfg.set(row.option.key, on) } }
    Component { id: choice; Pick { width: row.side; height: 38; choices: row.option.choices; current: row.value; name: Theme.t(row.label); onPicked: value => cfg.set(row.option.key, value) } }
    Component { id: color; Swatch { value: row.value; name: Theme.t(row.label); onPicked: value => cfg.set(row.option.key, value) } }
    Component { id: line; Field { width: row.side; height: 38; text: row.value; name: Theme.t(row.label); onEditingFinished: cfg.set(row.option.key, text) } }
}
