import QtQuick

// Combinations of gestures, own gestures and recognition.
Column {
    id: pane
    readonly property bool two: width > 700
    spacing: 10
    Head { title: Theme.t("section.gesture"); note: Theme.t("gestures.while_this_page_is_open")
        Key { kind: "plate"; text: Theme.t("gestures.new_combination"); onClicked: combo.edit("") } }
    Grid {
        columns: pane.two ? 2 : 1
        spacing: 28
        width: parent.width
        Column {
            width: pane.two ? pane.width - 388 : pane.width
            Repeater {
                model: S.combos
                Item {
                    id: line
                    required property var modelData
                    width: parent.width
                    height: Math.max(64, words.height + 18)
                    Rectangle { width: parent.width; height: 1; color: Theme.line }
                    Column {
                        id: words
                        width: parent.width - 160
                        anchors.verticalCenter: parent.verticalCenter
                        opacity: line.modelData.enabled ? 1 : 0.6
                        Txt { width: parent.width; wrapMode: Text.Wrap; text: line.modelData.name; font.weight: Font.Medium }
                        Txt { width: parent.width; wrapMode: Text.Wrap; size: 13; color: Theme.ink2; text: line.modelData.steps }
                        Txt { width: parent.width; wrapMode: Text.Wrap; size: 13; color: Theme.ink2; text: line.modelData.outcome.charAt(0).toUpperCase() + line.modelData.outcome.slice(1) }
                    }
                    Row {
                        anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                        spacing: 8
                        Key { implicitHeight: 34; pad: 12; size: 13; text: Theme.t("gestures.edit"); onClicked: combo.edit(line.modelData.id) }
                        Toggle { anchors.verticalCenter: parent.verticalCenter; on: line.modelData.enabled; name: line.modelData.name; onPicked: on => gest.enable(line.modelData.id, on) }
                    }
                }
            }
            Rectangle { width: parent.width; height: 1; color: Theme.line }
        }
        Column {
            width: pane.two ? 360 : pane.width
            spacing: 10
            Pane { width: parent.width; height: Math.round(width * 9 / 16); source: "camera"; showHands: true; empty: Theme.t("common.waiting_for_the_camera_picture"); headline: S.fired }
            Txt { width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2; text: Theme.t("gestures.i_see") + ": " + S.handText }
            Txt { topPadding: 8; text: Theme.t("gestures.my_gestures"); font.weight: Font.DemiBold; Accessible.role: Accessible.Heading }
            Txt { width: parent.width; wrapMode: Text.Wrap; size: 13; color: Theme.ink2; text: Theme.t("gestures.teach_the_app_a_gesture") }
            Repeater {
                model: S.poses
                Item { required property var modelData; width: parent.width; height: 40; Txt { height: 40; width: parent.width - 100; elide: Text.ElideRight; text: modelData.name; font.weight: Font.Medium }
                    Key { anchors.right: parent.right; kind: "quiet"; implicitHeight: 40; pad: 8; text: Theme.t("common.delete"); onClicked: { bye.id_ = modelData.id; bye.title = Theme.t("gestures.delete_the_gesture", { name: modelData.name }); bye.text = modelData.used.length ? Theme.t("gestures.these_combinations_go_with_it", { names: modelData.used.join(", ") }) + " " + Theme.t("common.it_cannot_be_undone") : Theme.t("common.it_cannot_be_undone"); bye.open() } } }
            }
            Key { width: parent.width; implicitHeight: 40; text: Theme.t("gestures.record_a_new_gesture"); onClicked: record.open() }
        }
    }
    Options { width: parent.width; groups: cfg.section("gesture") }
    ComboSheet { id: combo }
    PoseSheet { id: record; onTaught: id => { combo.edit(""); combo.steps = [[id]] } }
    Sheet { id: bye; property string id_; yes: Theme.t("common.delete"); onAccepted: gest.removePose(id_) }
}
