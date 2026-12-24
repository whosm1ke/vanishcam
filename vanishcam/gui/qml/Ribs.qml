import QtQuick

Row {
    property int count: 3
    property real thick: 3
    property color color: Theme.rib
    property real tall: 44
    spacing: thick * 1.7
    Repeater {
        model: parent.count
        Rectangle { width: parent.thick; height: parent.tall; radius: width / 2; color: parent.color }
    }
}
