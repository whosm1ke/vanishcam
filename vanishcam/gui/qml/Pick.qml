import QtQuick
import QtQuick.Templates as T

// A list. choices: [{value, label}], current: the value.
T.ComboBox {
    id: pick
    property var choices: []
    property var current
    property string name: ""
    property bool raw: false                     // the labels are already translated
    signal picked(var value)
    function label(item) { return item ? (raw ? item.label : Theme.t(item.label)) : "" }
    model: choices
    textRole: "label"
    valueRole: "value"
    currentIndex: { for (let n = 0; n < choices.length; n++) if (choices[n].value === current) return n; return -1 }
    onActivated: index => picked(choices[index].value)
    FontMetrics { id: letters; font: pick.contentItem.font }
    readonly property real longest: choices.reduce((most, item) => Math.max(most, letters.advanceWidth(label(item))), 0)
    implicitWidth: 236
    implicitHeight: 40
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    opacity: enabled ? 1 : 0.45
    Accessible.name: name
    contentItem: Txt { leftPadding: 12; rightPadding: 32; elide: Text.ElideRight; text: pick.label(pick.choices[pick.currentIndex]) }
    indicator: Icon { x: pick.width - 26; y: (pick.height - 14) / 2; name: "down"; size: 14; stroke: 1.8 }
    background: Item {
        Rectangle { y: 2; width: parent.width; height: parent.height; radius: 8; color: Theme.edge }
        Rectangle { width: parent.width; height: parent.height; radius: 8; color: pick.down ? Theme.soft : pick.hovered ? Theme.hover(Theme.key) : Theme.key }
        Focus { of: pick }
    }
    delegate: T.ItemDelegate {
        id: row
        required property var modelData
        required property int index
        width: ListView.view ? ListView.view.width : 0
        height: 34
        highlighted: pick.highlightedIndex === index
        Accessible.name: pick.label(modelData)
        contentItem: Txt { leftPadding: 30; elide: Text.ElideRight; text: pick.label(row.modelData) }
        background: Rectangle {
            radius: 5
            color: row.highlighted ? Theme.soft : "transparent"
            Rectangle { visible: pick.currentIndex === row.index; x: 9; anchors.verticalCenter: parent.verticalCenter; width: 12; height: 5; radius: 2.5; color: Theme.brass }
        }
    }
    popup: T.Popup {
        y: pick.height + 6
        width: Math.ceil(Math.max(pick.width, 200, pick.longest + 56))      // as wide as the longest line needs
        x: Math.min(0, pick.width - width)
        padding: 5
        implicitHeight: Math.min(contentItem.implicitHeight + 10, 360)
        margins: 8
        contentItem: ListView { clip: true; implicitHeight: contentHeight; model: pick.popup.visible ? pick.delegateModel : null; currentIndex: pick.highlightedIndex; boundsBehavior: Flickable.StopAtBounds; T.ScrollBar.vertical: Bar {} }
        background: Rectangle { radius: 8; color: Theme.menu; border { width: 1; color: Theme.line } Rectangle { z: -1; anchors { fill: parent; topMargin: 6; margins: -2 } radius: 10; color: Theme.cast; opacity: 0.45 } }
    }
}
