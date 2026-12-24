import QtQuick

// The focus ring: visible only while the keyboard is used.
Rectangle {
    required property Item of
    anchors.fill: parent
    anchors.margins: -4
    visible: of.visualFocus
    radius: 12
    color: "transparent"
    border { width: 2; color: Theme.ink }
}
