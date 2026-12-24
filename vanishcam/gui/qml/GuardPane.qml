import QtQuick

Column {
    id: pane
    readonly property var groups: cfg.section("guard")
    readonly property var main: ["guard.hide", "guard.keep", "guard.touching", "guard.style", "guard.alert", "guard.away", "guard.away_text"]
    readonly property bool two: width > 700
    property bool more: false
    spacing: 10
    Head {
        title: Theme.t("section.guard")
        note: Theme.t("guard.everyone_but_you_disappears_and")
        Txt { height: 32; text: S.guard_on ? Theme.t("guard.on") : Theme.t("common.off"); font.weight: Font.Medium }
        Toggle { on: S.guard_on; name: Theme.t("section.guard"); onPicked: on => cfg.set("guard.on", on) }
    }
    Grid {
        columns: pane.two ? 2 : 1
        spacing: 28
        width: parent.width
        Column {
            width: pane.two ? pane.width - 400 : pane.width
            Options { width: parent.width; groups: pane.groups; only: pane.main; titles: false; spacing: -1; names: ({ "guard.away": "guard.when_i_am_out_of", "guard.away_text": "guard.caption_while_i_am_away" }) }
            Key { x: -10; pad: 10; kind: "quiet"; text: pane.more ? Theme.t("guard.hide_fine_tuning") : Theme.t("guard.fine_tuning_more_settings", { n: 25 - pane.main.length - 1 }); onClicked: pane.more = !pane.more }
        }
        Column {
            width: pane.two ? 372 : pane.width
            spacing: 10
            Pane {
                id: view
                width: parent.width
                height: Math.round(width * 9 / 16)
                source: "call"
                empty: Theme.t("common.waiting_for_the_camera_picture")
                headline: S.enrolling ? Theme.t("guard.look_at_the_camera_and") + ". " + S.enrolled + " / 24" : ""
                Repeater {
                    model: S.zones
                    Rectangle {
                        required property var modelData
                        required property int index
                        x: (1 - modelData[2]) * view.width
                        y: modelData[1] * view.height
                        width: (modelData[2] - modelData[0]) * view.width
                        height: (modelData[3] - modelData[1]) * view.height
                        color: "transparent"
                        border { width: 2; color: "#D9A441" }
                        Key { anchors { right: parent.right; top: parent.top; margins: 4 } implicitWidth: 28; implicitHeight: 28; sign: "no"; hint: Theme.t("guard.remove_zone"); onClicked: home.removeZone(index) }
                    }
                }
                MouseArea {
                    id: draw
                    property point from
                    z: -1
                    anchors.fill: parent
                    cursorShape: Qt.CrossCursor
                    preventStealing: true
                    onPressed: from = Qt.point(mouseX, mouseY)
                    onReleased: home.addZone(from.x / width, from.y / height, mouseX / width, mouseY / height)
                    Rectangle { visible: draw.pressed; x: Math.min(draw.from.x, draw.mouseX); y: Math.min(draw.from.y, draw.mouseY); width: Math.abs(draw.mouseX - draw.from.x); height: Math.abs(draw.mouseY - draw.from.y); color: "#33D9A441"; border { width: 2; color: "#D9A441" } }
                }
            }
            Txt { width: parent.width; wrapMode: Text.Wrap; color: Theme.ink2; text: Theme.t("guard.this_is_what_the_call") }
            Check { width: parent.width; state_: S.guard_on && !S.locked ? "ok" : "off"; text: S.guardText; note: S.locked ? "" : Theme.t("guard.room_captured_at", { time: S.backgroundAt }) }
            Key { width: parent.width; implicitHeight: 40; text: S.locked ? Theme.t("common.capture_the_room") : Theme.t("common.capture_again"); onClicked: app.capture() }
            Txt { topPadding: 8; text: Theme.t("guard.known_faces"); font.weight: Font.DemiBold; Accessible.role: Accessible.Heading }
            Txt { width: parent.width; wrapMode: Text.Wrap; size: 13; color: Theme.ink2; text: Theme.t("guard.stored_as_numbers_on_this") }
            Repeater {
                model: S.people
                Item { required property string modelData; width: parent.width; height: 40; Txt { height: 40; text: modelData; font.weight: Font.Medium } Key { anchors.right: parent.right; kind: "quiet"; implicitHeight: 40; pad: 8; text: Theme.t("guard.forget"); onClicked: home.forget(modelData) } }
            }
            Key { width: parent.width; implicitHeight: 40; enabled: S.enrolling === ""; text: Theme.t("guard.remember_a_face"); onClicked: { who.value = Theme.t("guard.me"); who.open() } }
        }
    }
    Options { visible: pane.more; width: parent.width; groups: pane.more ? pane.groups : []; skip: pane.main.concat(["guard.on"]) }
    Sheet { id: who; ask: true; title: Theme.t("guard.whose_face_is_it"); yes: Theme.t("guard.start"); check: text => text === "" ? Theme.t("guard.enter_a_name") : ""; onAccepted: home.enroll(value) }
}
