import QtQuick

// A line of a check: ok, no, wait or off. A sign and a text, not only a colour.
Row {
    id: check
    property string state_: "ok"
    property string text
    property string note
    spacing: 12
    Rectangle {
        width: 24
        height: 24
        radius: 6
        color: check.state_ === "ok" ? Theme.plate : check.state_ === "no" ? Theme.err : Theme.soft
        Rectangle { visible: check.state_ === "off"; anchors.centerIn: parent; width: 12; height: 4; radius: 2; color: Theme.slit }
        Icon { visible: check.state_ !== "off"; anchors.centerIn: parent; name: check.state_ === "off" ? "" : check.state_; size: 14; stroke: 2.2; color: check.state_ === "ok" ? Theme.plateInk : check.state_ === "no" ? Theme.body : Theme.ink
            RotationAnimation on rotation { running: check.state_ === "wait" && !S.reduced && check.visible; from: 0; to: 360; duration: 1200; loops: Animation.Infinite } }
    }
    Column {
        width: check.width - 36
        topPadding: 2
        Txt { width: parent.width; text: check.text; font.weight: Font.Medium; wrapMode: Text.Wrap }
        Txt { visible: text !== ""; width: parent.width; text: check.note; size: 13; color: Theme.ink2; wrapMode: Text.Wrap }
    }
}
