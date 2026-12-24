import QtQuick
import QtQuick.Templates as T

// Recording an own gesture: a few seconds of showing it.
T.Popup {
    id: sheet
    property string problem
    readonly property string phase: S.pose.phase
    readonly property bool busy: phase === "count" || phase === "record"
    parent: T.Overlay.overlay
    anchors.centerIn: parent
    modal: true
    focus: true
    padding: 24
    width: Math.min(560, parent ? parent.width - 32 : 560)
    implicitHeight: contentItem.implicitHeight + 48
    closePolicy: T.Popup.CloseOnEscape
    onOpened: { problem = ""; field.text = ""; gest.cancelPose(); field.forceActiveFocus() }
    onClosed: gest.cancelPose()
    signal taught(string id)                     // recorded: now it needs an action
    onPhaseChanged: if (phase === "saved") { const id = S.pose.id; close(); taught(id) }
    T.Overlay.modal: Rectangle { color: "#66101612" }
    background: Rectangle { radius: 12; color: Theme.body; border { width: 1; color: Theme.edge } }
    contentItem: Column {
        spacing: 12
        Txt { size: 20; font.weight: Font.DemiBold; text: Theme.t("gestures.new_gesture"); Accessible.role: Accessible.Heading }
        Txt { width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2; text: Theme.t("gestures.hold_the_gesture_with_one") }
        Field { id: field; width: parent.width; enabled: !sheet.busy; placeholderText: Theme.t("gestures.gesture_name"); name: Theme.t("gestures.gesture_name") }
        Pane { width: parent.width; height: Math.round(width * 9 / 16); source: "camera"; showHands: true
            headline: sheet.phase === "count" ? String(S.pose.left) : sheet.phase === "record" ? Theme.t("gestures.hold_the_gesture") + ". " + Theme.t("gestures.frames", { n: S.pose.count }) : "" }
        Txt { width: parent.width; visible: text !== ""; wrapMode: Text.Wrap; text: sheet.problem || S.pose.note; color: sheet.phase === "known" && !sheet.problem ? Theme.ink : Theme.err; Accessible.role: Accessible.AlertMessage }
        Row {
            spacing: 8
            Key { visible: sheet.phase !== "known"; kind: "plate"; enabled: !sheet.busy; text: sheet.phase === "failed" ? Theme.t("gestures.record_again") : Theme.t("gestures.record"); onClicked: { sheet.problem = gest.startPose(field.text); if (sheet.problem !== "") { field.selectAll(); field.forceActiveFocus() } } }
            Key { visible: sheet.phase === "known"; kind: "plate"; text: Theme.t("gestures.keep_mine"); onClicked: gest.keepPose() }
            Key { text: Theme.t("common.close"); onClicked: sheet.close() }
        }
    }
}
