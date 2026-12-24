import QtQuick

Text {
    property int size: 14
    font.family: Theme.font
    font.pixelSize: size
    color: Theme.ink
    lineHeightMode: Text.FixedHeight
    lineHeight: Math.round(size * (size > 18 ? 1.22 : 1.43))
    verticalAlignment: Text.AlignVCenter
}
