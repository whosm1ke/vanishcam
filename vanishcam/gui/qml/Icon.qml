import QtQuick

// A line icon. The outlines are in icons.py, here are only the name, the colour and the size.
Image {
    property string name
    property color color: Theme.ink
    property real size: 16
    property real stroke: 1.6
    readonly property int pixels: Math.round(size * Screen.devicePixelRatio)
    width: size
    height: size
    source: name === "" ? "" : "image://pictures/line/" + name + "/" + color.toString().slice(-6) + "/" + stroke + "/" + pixels
    sourceSize: Qt.size(pixels, pixels)
}
