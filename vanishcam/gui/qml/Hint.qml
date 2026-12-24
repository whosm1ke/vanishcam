import QtQuick
import QtQuick.Templates as T

// A tooltip: appears after a delay so that it does not flicker under the pointer.
T.ToolTip {
    id: tip
    required property Item of
    visible: text !== "" && (of.hovered || of.visualFocus)
    delay: 600
    y: of.height + 8
    x: Math.round((of.width - implicitWidth) / 2)
    margins: 8
    implicitWidth: Math.min(words.implicitWidth + 20, 320)
    implicitHeight: words.implicitHeight + 12
    contentItem: Txt { id: words; text: tip.text; size: 13; wrapMode: Text.Wrap; leftPadding: 10; rightPadding: 10; width: tip.width }
    background: Rectangle { radius: 6; color: Theme.menu; border { width: 1; color: Theme.line } }
}
