import QtQuick

// The same sign as in the tray: a circle is open, a plate is closed.
Item {
    id: mark
    property bool closed: false
    property color color: Theme.ink
    implicitWidth: 16
    implicitHeight: 16
    Rectangle { visible: !mark.closed; anchors.fill: parent; anchors.margins: 1; radius: 7; color: "transparent"; border { width: 1.5; color: mark.color } }
    Rectangle { visible: !mark.closed; anchors.centerIn: parent; width: 5; height: 5; radius: 2.5; color: mark.color }
    Rectangle {
        visible: mark.closed
        anchors { fill: parent; leftMargin: 1; rightMargin: 1; topMargin: 2; bottomMargin: 2 }
        radius: 2
        color: mark.color
        Row { anchors.centerIn: parent; spacing: 2; Repeater { model: 3; Rectangle { width: 1.5; height: 6; color: Theme.body } } }
    }
}
