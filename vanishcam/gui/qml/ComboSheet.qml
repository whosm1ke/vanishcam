import QtQuick
import QtQuick.Templates as T

// A combination: picked from the lists or shown to the camera.
T.Popup {
    id: sheet
    property string id_
    property var steps: []
    property string effect: "main"
    property real hold: 0.5
    property string problem
    property int asked: 1                        // how many steps the person wants to see
    readonly property int rows: Math.min(S.maxSteps, Math.max(asked, steps.length))
    readonly property var heard: S.recordedSteps
    onHeardChanged: if (S.recording) steps = heard
    readonly property var poses: [{ value: "", label: "—" }].concat(S.poseChoices)
    function edit(id) {
        const c = gest.combo(id)
        id_ = c.id; field.text = c.name; steps = c.steps; effect = c.effect; hold = c.hold; problem = ""; asked = 1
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
                    Row { width: parent.width; spacing: 8; Item { width: 16; height: 18 } Repeater { model: ["gestures.one_hand", "gestures.other_hand"]; Txt { required property string modelData; width: (parent.width - 32) / 2; elide: Text.ElideRight; size: 13; color: Theme.ink2; text: Theme.t(modelData) } } }
                    Repeater {
                        model: sheet.rows
                        Row {
                            id: step
                            required property int index
                            width: parent.width
                            spacing: 8
                            Txt { width: 16; height: 38; text: (index + 1) + "." }
                            Repeater { model: 2; Pick { required property int index; width: (step.width - 32) / 2; height: 38; raw: true; choices: sheet.poses; name: Theme.t("gestures.step", { n: step.index + 1 }) + ", " + (index ? Theme.t("gestures.other_hand") : Theme.t("gestures.one_hand")); current: (sheet.steps[step.index] || [])[index] || ""; onPicked: value => sheet.setPose(step.index, index, value) } }
                        }
                    }
                    Flow { width: parent.width; spacing: 8
                        Key { implicitHeight: 40; text: S.recording ? Theme.t("setup.done") : Theme.t("gestures.show_it_to_the_camera"); onClicked: { sheet.problem = ""; if (!S.recording) { sheet.steps = []; sheet.asked = 1 } gest.record(!S.recording) } }
                        Key { visible: !S.recording && sheet.steps.length > 0 && sheet.rows < S.maxSteps; implicitHeight: 40; pad: 8; kind: "quiet"; text: Theme.t("gestures.add_the_next_gesture"); onClicked: sheet.asked = sheet.rows + 1 }
                        Key { visible: !S.recording && sheet.steps.length > 0; implicitHeight: 40; pad: 8; kind: "quiet"; text: Theme.t("gestures.clear"); onClicked: { sheet.steps = []; sheet.asked = 1 } } }
                    Txt { topPadding: 4; text: Theme.t("gestures.what_happens"); font.weight: Font.DemiBold }
                    Pick { width: parent.width; raw: true; choices: S.outcomeChoices; current: sheet.effect; name: Theme.t("gestures.what_happens"); onPicked: value => sheet.effect = value }
                    Tune { width: parent.width; slider: ({ low: 0.2, high: 2, step: 0.1, label: "gestures.hold_each_gesture_s" }); value: sheet.hold; onPicked: value => sheet.hold = value }
                }
                Column {
                    width: sheet.narrow ? halves.width : 300
                    spacing: 8
                    Pane { width: parent.width; height: Math.round(width * 9 / 16); source: "camera"; showHands: true; headline: !S.recording ? "" : S.recordedText === "" ? Theme.t("gestures.show_a_gesture") : Theme.t("gestures.recorded", { name: S.recordedText }) }
                    Txt { width: parent.width; wrapMode: Text.Wrap; size: 13; color: Theme.ink2; text: Theme.t("gestures.i_see") + ": " + S.handText }
                    Txt { visible: S.recording && S.recordedText !== ""; width: parent.width; wrapMode: Text.Wrap; font.weight: Font.Medium; text: Theme.t("gestures.show_the_next_or_click_done") }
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
