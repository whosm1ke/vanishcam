import QtQuick
import QtQuick.Templates as T

T.Slider {
    id: slide
    property string name: ""
    signal picked(real value)
    implicitWidth: 200
    implicitHeight: 28
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    snapMode: T.Slider.SnapAlways
    opacity: enabled ? 1 : 0.45
    onMoved: picked(value)
    Accessible.name: name
    background: Rectangle {
        y: 11
        width: slide.width
        height: 6
        radius: 3
        color: Theme.recess
        Rectangle { width: slide.handle.x + 7; height: 6; radius: 3; color: Theme.plate }
    }
    handle: Rectangle {
        x: slide.visualPosition * (slide.width - width)
        y: 2
        width: 14
        height: 24
        radius: 4
        color: slide.hovered || slide.pressed ? Theme.hover(Theme.key) : Theme.key
        border { width: 1; color: Theme.edge }
        Rectangle { anchors.centerIn: parent; width: 2; height: 12; color: Theme.brass }
        Focus { of: slide; radius: 8 }
    }
}
