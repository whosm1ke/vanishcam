import QtQuick

// The shadow at the top of a recessed element. It has the shape of the whole element, so the corners match.
Rectangle {
    id: shade
    property real depth: 8
    anchors.fill: parent
    gradient: Gradient {
        GradientStop { position: 0; color: Theme.shade }
        GradientStop { position: Math.min(1, shade.depth / Math.max(1, shade.height)); color: "transparent" }
    }
}
