import QtQuick

// Video with the shutter on the left, explanations on the right. A narrow window stacks them and scrolls.
Flickable {
    id: duo
    property alias stage: left.data
    property alias words: right.data
    property alias foot: bottom.data
    readonly property bool narrow: width < 780
    readonly property real wide: narrow ? width - 32 : Math.min(width - 336, (height - 128) * 16 / 9)
    readonly property real tall: Math.round(wide * 9 / 16) - 1
    contentHeight: narrow ? left.height + right.height + bottom.height + 64 : height
    boundsBehavior: Flickable.StopAtBounds
    clip: true
    Column { id: left; x: duo.narrow ? 16 : (duo.width - duo.wide - 304) / 2; width: duo.wide; spacing: 12 }
    Column { id: right; x: duo.narrow ? 16 : left.x + duo.wide + 16; y: duo.narrow ? left.height + 16 : 2; width: duo.narrow ? duo.wide : 288; spacing: 14 }
    Column { id: bottom; x: right.x; width: right.width; spacing: 8; y: duo.narrow ? right.y + right.height + 20 : Math.max(right.height + 16, left.height - height - 2) }
}
