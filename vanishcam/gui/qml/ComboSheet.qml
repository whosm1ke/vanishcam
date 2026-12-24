import QtQuick
import QtQuick.Templates as T

// A combination: picked from the lists or shown to the camera.
T.Popup {
    id: sheet
    property string id_
    property var steps: []
    property string effect: "ash"
    property real hold: 0.5
    property string problem
    readonly property var poses: [{ value: "", label: "—" }].concat(S.poseChoices)
    function edit(id) {
        const c = gest.combo(id)
        id_ = c.id; field.text = c.name; steps = c.steps; effect = c.effect; hold = c.hold; problem = ""
        open()
    }
    function setPose(step, hand, value) {
        const next = steps.map(s => s.slice())
        while (next.length <= step) next.push([])
        while (next[step].length <= hand) next[step].push("")
        next[step][hand] = value
        steps = next
    }
    parent: T.Overlay.overlay
    anchors.centerIn: parent
    modal: true
    focus: true
    padding: 24
    width: Math.min(820, parent ? parent.width - 32 : 820)
    height: Math.min(implicitHeight, parent ? parent.height - 24 : 640)
    implicitHeight: body.height + 52
    readonly property bool narrow: width < 640
    closePolicy: T.Popup.CloseOnEscape
    onClosed: gest.record(false)
    T.Overlay.modal: Rectangle { color: "#66101612" }
    background: Rectangle { radius: 12; color: Theme.body; border { width: 1; color: Theme.edge } }
    Connections { target: S; function onValueChanged(key) { if (key === "recordedSteps" && S.recording) sheet.steps = S.recordedSteps } }
    contentItem: Flickable {
        clip: true
        contentHeight: body.height + 4
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: body
            width: parent.width
            spacing: 14
            Txt { size: 20; font.weight: Font.DemiBold; text: sheet.id_ ? Theme.t("gestures.edit_combination") : Theme.t("gestures.new_combination"); Accessible.role: Accessible.Heading }
            Grid {
                id: halves
                columns: sheet.narrow ? 1 : 2
                width: parent.width
                spacing: 24
                Column {
                    width: sheet.narrow ? halves.width : halves.width - 324
                    spacing: 10
                    Field { id: field; width: parent.width; placeholderText: Theme.t("gestures.name_optional"); name: Theme.t("gestures.name") }
                    Txt { text: Theme.t("gestures.what_to_show"); font.weight: Font.DemiBold }
                    Repeater {
                        model: S.maxSteps
                        Row {
                            id: step
                            required property int index
                            width: parent.width
                            spacing: 8
                            Txt { width: 16; height: 38; text: (index + 1) + "." }
                            Repeater { model: 2; Pick { required property int index; width: (step.width - 32) / 2; height: 38; raw: true; choices: sheet.poses; name: Theme.t("gestures.step", { n: step.index + 1 }) + ", " + (index ? Theme.t("gestures.second_hand") : Theme.t("gestures.first_hand")); current: (sheet.steps[step.index] || [])[index] || ""; onPicked: value => sheet.setPose(step.index, index, value) } }
                        }
                    }
                    Row { spacing: 8
                        Key { implicitHeight: 40; text: S.recording ? Theme.t("gestures.stop_recording") : Theme.t("gestures.record_by_showing"); onClicked: { if (!S.recording) sheet.steps = []; gest.record(!S.recording) } }
                        Key { implicitHeight: 40; kind: "quiet"; text: Theme.t("gestures.clear"); onClicked: sheet.steps = [] } }
                    Txt { topPadding: 4; text: Theme.t("gestures.what_happens"); font.weight: Font.DemiBold }
                    Pick { width: parent.width; raw: true; choices: S.outcomeChoices; current: sheet.effect; name: Theme.t("gestures.what_happens"); onPicked: value => sheet.effect = value }
                    Tune { width: parent.width; slider: ({ low: 0.2, high: 2, step: 0.1, label: "gestures.hold_each_gesture_s" }); value: sheet.hold; onPicked: value => sheet.hold = value }
                }
                Column {
                    width: sheet.narrow ? halves.width : 300
                    spacing: 8
                    Pane { width: parent.width; height: Math.round(width * 9 / 16); source: "camera"; showHands: true; headline: S.recording ? Theme.t("gestures.show_gesture", { n: S.recordedSteps.length + 1 }) : "" }
                    Txt { width: parent.width; wrapMode: Text.Wrap; size: 13; color: Theme.ink2; text: Theme.t("gestures.i_see") + ": " + S.handText }
                }
            }
            Txt { width: parent.width; visible: text !== ""; text: sheet.problem; color: Theme.err; wrapMode: Text.Wrap; Accessible.role: Accessible.AlertMessage }
            Row {
                spacing: 8
                Key { kind: "plate"; text: Theme.t("common.save"); onClicked: { sheet.problem = gest.saveCombo(sheet.id_, field.text, sheet.steps, sheet.effect, sheet.hold); if (sheet.problem === "") sheet.close() } }
                Key { text: Theme.t("common.cancel"); onClicked: sheet.close() }
                Key { visible: sheet.id_ !== ""; kind: "quiet"; text: Theme.t("gestures.delete_combination"); onClicked: { gest.removeCombo(sheet.id_); sheet.close() } }
            }
        }
    }
}
