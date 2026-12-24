import QtQuick

// The light editor: ready looks, three lamps, the room and the behaviour.
Column {
    id: pane
    readonly property bool two: width > 700
    property string part: "0"
    readonly property int lamp: part === "room" || part === "ways" ? -1 : Number(part)
    readonly property var now: S.look.lamps && lamp >= 0 ? S.look.lamps[lamp] : ({})
    spacing: 10
    Head {
        title: Theme.t("section.light")
        note: Theme.t("light_page.a_ball_of_light_in")
        Txt { height: 32; text: S.light_on ? Theme.t("light_page.shown_in_the_call") : Theme.t("common.off"); font.weight: Font.Medium }
        Toggle { on: S.light_on; name: Theme.t("section.light"); onPicked: on => cfg.set("light.on", on) }
    }
    Grid {
        columns: pane.two ? 2 : 1
        spacing: 28
        width: parent.width
        Column {
            width: pane.two ? (pane.width - 28) * 0.5 : pane.width
            spacing: 10
            Pane {
                id: view
                width: parent.width
                height: Math.round(width * 9 / 16)
                source: "preview"
                empty: S.previewProblem || Theme.t("common.preparing_the_test")
                headline: S.previewProblem
                MouseArea { anchors.fill: parent; enabled: pane.lamp >= 0; cursorShape: Qt.PointingHandCursor; preventStealing: true
                    onPressed: look.drag(pane.lamp, mouseX / width, mouseY / height); onPositionChanged: if (pressed) look.drag(pane.lamp, mouseX / width, mouseY / height) }
            }
            Txt { width: parent.width; wrapMode: Text.Wrap; size: 13; color: Theme.ink2; text: (S.light_on ? Theme.t("light_page.the_call_sees_this_light") : Theme.t("light_page.only_you_see_this_test")) + " " + Theme.t("light_page.drag_the_lamp") + " " + (S.lookInHand ? Theme.t("light_page.raise_a_hand_and_the") : "") }
            Flow {
                width: parent.width
                spacing: 6
                Repeater {
                    model: S.lookList
                    Tap {
                        id: item
                        required property var modelData
                        name: modelData.name
                        on: modelData.id === S.look.id
                        width: label.implicitWidth + (on ? 46 : 26)
                        height: 36
                        onClicked: S.look.loose && !on ? (drop.id_ = modelData.id, drop.open()) : look.choose(modelData.id)
                        Rectangle { y: 2; visible: !item.on; width: parent.width; height: parent.height; radius: 8; color: Theme.edge }
                        Rectangle { y: item.on ? 2 : 0; width: parent.width; height: parent.height; radius: 8; color: item.on ? Theme.soft : item.hovered ? Theme.hover(Theme.key) : Theme.key; border { width: item.on ? 1 : 0; color: Theme.edge }
                            Rectangle { visible: item.on; x: 13; anchors.verticalCenter: parent.verticalCenter; width: 14; height: 5; radius: 2.5; color: Theme.brass }
                            Txt { id: label; x: item.on ? 34 : 13; height: parent.height; size: 13; text: item.modelData.name; font.weight: item.on ? Font.DemiBold : Font.Normal } }
                    }
                }
            }
        }
        Column {
            width: pane.two ? (pane.width - 28) * 0.5 : pane.width
            spacing: 6
            Txt { width: parent.width; size: 20; font.weight: Font.DemiBold; elide: Text.ElideRight; text: S.look.name || "" }
            Txt { visible: S.look.unsaved === true; width: parent.width; size: 13; wrapMode: Text.Wrap; color: Theme.ink2; text: S.look.fresh ? Theme.t("light_page.a_random_mix") : Theme.t("common.you_have_unsaved_changes") }
            Segments { choices: [{ value: "0", label: "1" }, { value: "1", label: "2" }, { value: "2", label: "3" }, { value: "room", label: "light_page.room" }, { value: "ways", label: "light_page.behaviour" }]; current: pane.part; onPicked: value => pane.part = value }
            Column {
                visible: pane.lamp >= 0
                width: parent.width
                Item { width: parent.width; height: 48; Txt { height: parent.height; font.weight: Font.Medium; text: Theme.t("light_page.lamp_is_on", { n: pane.lamp + 1 }) } Toggle { anchors { right: parent.right; verticalCenter: parent.verticalCenter } on: pane.now.on === true; name: Theme.t("light_page.lamp_is_on", { n: pane.lamp + 1 }); onPicked: on => look.setLamp(pane.lamp, "on", on) } }
                Repeater {
                    model: [["place", "light_page.where", S.lookPlaces], ["kind", "light_page.look", S.lookKinds]]
                    Item { required property var modelData; width: parent.width; height: 46; Txt { height: parent.height; text: Theme.t(modelData[1]) } Pick { anchors { right: parent.right; verticalCenter: parent.verticalCenter } height: 38; choices: modelData[2]; current: pane.now[modelData[0]]; name: Theme.t(modelData[1]); onPicked: value => look.setLamp(pane.lamp, modelData[0], value) } }
                }
                Item { width: parent.width; height: 46; Txt { height: parent.height; text: Theme.t("light_page.colour") } Swatch { anchors { right: parent.right; verticalCenter: parent.verticalCenter } value: pane.now.color || "white"; name: Theme.t("light_page.colour"); onPicked: value => look.setLamp(pane.lamp, "color", value) } }
                Repeater { model: S.lookLamp; Tune { required property var modelData; width: parent.width; slider: modelData; value: pane.now[modelData.key] || 0; onPicked: value => look.setLamp(pane.lamp, modelData.key, value) } }
            }
            Column {
                visible: pane.part === "room"
                width: parent.width
                Item { width: parent.width; height: 46; Txt { height: parent.height; text: Theme.t("light_page.ambient_light_colour") } Swatch { anchors { right: parent.right; verticalCenter: parent.verticalCenter } value: S.look.ambient_color || "white"; name: Theme.t("light_page.ambient_light_colour"); onPicked: value => look.set("ambient_color", value) } }
                Repeater { model: S.lookRoom; Tune { required property var modelData; width: parent.width; slider: modelData; value: S.look[modelData.key] || 0; onPicked: value => look.set(modelData.key, value) } }
            }
            Options { visible: pane.part === "ways"; width: parent.width; groups: pane.part === "ways" ? cfg.section("light") : []; skip: ["light.on"] }
            Flow {
                width: parent.width
                spacing: 8
                topPadding: 8
                Key { kind: "plate"; text: S.look.own ? Theme.t("common.save") : Theme.t("light_page.save_as_your_own"); enabled: S.look.unsaved === true; onClicked: S.look.own ? look.save("") : (name.value = look.newName(), name.open()) }
                Key { text: Theme.t("common.reset_changes"); enabled: S.look.unsaved === true; onClicked: look.revert() }
                Key { text: S.lookInHand ? Theme.t("light_page.leave_the_lamp_in_the_air") : Theme.t("light_page.take_the_lamp_in_hand"); onClicked: look.pin() }
                Key { kind: "quiet"; pad: 8; text: Theme.t("light_page.random"); onClicked: S.look.loose ? (drop.id_ = "", drop.open()) : look.surprise() }
                Key { kind: "quiet"; pad: 8; text: Theme.t("common.folder"); onClicked: look.folder() }
                Key { visible: S.look.own === true; kind: "quiet"; pad: 8; text: Theme.t("common.delete"); onClicked: bye.open() }
            }
        }
    }
    Sheet { id: name; ask: true; title: Theme.t("light_page.name"); check: text => look.save(text) }
    Sheet { id: bye; title: Theme.t("light_page.delete_the_light", { name: S.look.name || "" }); text: Theme.t("common.it_cannot_be_undone"); yes: Theme.t("common.delete"); onAccepted: look.remove() }
    Sheet { id: drop; property string id_; title: Theme.t("common.changes_are_not_saved"); text: Theme.t("light_page.if_you_pick_another_light"); yes: Theme.t("common.discard_changes"); no: Theme.t("common.stay"); risky: true; onAccepted: id_ === "" ? look.surprise() : look.choose(id_) }
}
