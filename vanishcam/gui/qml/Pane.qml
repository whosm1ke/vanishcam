import QtQuick
import VanishCam

// Live video with rounded corners.
Item {
    id: pane
    property alias source: view.source
    property alias showHands: view.showHands
    property string empty: ""
    property string headline: ""
    default property alias extra: over.data
    Rectangle { anchors.fill: parent; radius: 10; color: Theme.video; visible: !view.live }
    VideoView { id: view; anchors.fill: parent; radius: 10; Accessible.role: Accessible.Graphic; Accessible.name: Theme.t("common.video") }
    Txt { visible: !view.live && pane.empty !== ""; anchors.centerIn: parent; width: parent.width - 48; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; color: "#DCE0D9"; text: pane.empty }
    Rectangle {
        visible: pane.headline !== ""
        anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter; bottomMargin: 14 }
        width: Math.min(head.implicitWidth + 32, parent.width - 24)
        height: head.implicitHeight + 20
        radius: 8
        color: Theme.plate
        Txt { id: head; anchors.centerIn: parent; width: Math.min(implicitWidth, pane.width - 56); horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; text: pane.headline; size: 16; font.weight: Font.DemiBold; color: Theme.plateInk }
    }
    Item { id: over; anchors.fill: parent }
}
