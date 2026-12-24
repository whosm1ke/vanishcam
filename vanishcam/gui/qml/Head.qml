import QtQuick

// A section title with an explanation and an action on the right.
Item {
    id: head
    property string title
    property string note
    default property alias extra: side.data
    width: parent ? parent.width : 0
    height: words.height + 14
    Column {
        id: words
        width: parent.width - side.width - 20
        spacing: 4
        Txt { width: parent.width; size: 28; font { weight: Font.DemiBold; letterSpacing: -0.5 } wrapMode: Text.Wrap; text: head.title; Accessible.role: Accessible.Heading }
        Txt { visible: text !== ""; width: parent.width; color: Theme.ink2; wrapMode: Text.Wrap; text: head.note }
    }
    Row { id: side; anchors.right: parent.right; y: 2; spacing: 12 }
}
