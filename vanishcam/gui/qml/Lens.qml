import QtQuick

// The lens. crossed: no picture.
Image {
    property real size: 72
    property bool crossed: false
    readonly property int pixels: Math.round(size * Screen.devicePixelRatio)
    width: size
    height: size
    source: "image://pictures/lens/" + Theme.rim.toString().slice(-6) + "/" + (crossed ? Theme.err.toString().slice(-6) : "0") + "/" + pixels
    sourceSize: Qt.size(pixels, pixels)
}
