import QtQuick

// A section without a page of its own: all options from the schema.
Column {
    id: pane
    property string section: "picture"
    property real scrolled: 0                    // how far the page is scrolled: the video stays in sight
    readonly property bool video: section === "picture" || section === "mask" || section === "echo"
    readonly property bool two: width > 700
    onSectionChanged: if (section === "mask") fx.showChosen()
    readonly property var notes: ({ echo: "settings.copies_of_you_from_a", picture: "settings.changes_what_the_call_sees", mask: "settings.where_you_end_and_the", sound: "settings.what_you_hear_and_what", system: "settings.video_settings_apply_after_a" })
    spacing: 8
    Head {
        title: ({ echo: Theme.t("section.echo"), picture: Theme.t("section.picture"), mask: Theme.t("section.mask"), sound: Theme.t("section.sound"), system: Theme.t("section.system") })[pane.section] || ""
        note: Theme.t(pane.notes[pane.section] || "")
        Key { text: Theme.t("settings.reset_section"); implicitHeight: 40; onClicked: sure.open() }
    }
    Rectangle {
        visible: S.restart && pane.section === "system"
        width: parent.width
        height: 60
        radius: 10
        color: Theme.soft
        Txt { x: 16; height: parent.height; width: parent.width - 220; elide: Text.ElideRight; text: Theme.t("settings.restart_the_app_to_apply") }
        Key { anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter } kind: "plate"; text: Theme.t("settings.restart"); onClicked: S.hidden ? exposed.open() : app.restart() }
    }
    Item {
        visible: pane.section === "system"
        width: parent.width
        height: 56
        Txt { height: parent.height; width: parent.width - change.width - 20; elide: Text.ElideRight; text: Theme.t("main.camera") + ": " + S.cameraName; font.weight: Font.Medium }
        Key { id: change; anchors { right: parent.right; verticalCenter: parent.verticalCenter } implicitHeight: 38; text: Theme.t("problem.pick_another_camera"); onClicked: app.page("camera") }
    }
    Item {
        id: holder
        width: parent.width
        height: pane.video ? (pane.two ? Math.max(list.height, side.height) : list.y + list.height) : list.height
        Options {
            id: list
            y: pane.video && !pane.two ? side.height + 18 : 0
            width: pane.video && pane.two ? parent.width - 368 : parent.width
            groups: cfg.section(pane.section).filter(g => g.id !== "hotkeys")
            skip: ["sound.mic"]                  // chosen from a list on the page of the band
        }
        Column {
            id: side
            visible: pane.video
            x: pane.two ? parent.width - 340 : 0
            y: pane.two ? Math.max(0, Math.min(pane.scrolled - holder.y + 4, holder.height - height)) : 0
            width: pane.two ? 340 : parent.width
            spacing: 8
            Pane { width: parent.width; height: Math.round(width * 9 / 16); source: pane.section === "mask" ? "preview" : "call"; showHands: false
                empty: pane.section === "mask" ? S.previewProblem || Theme.t("common.preparing_the_test") : Theme.t("common.waiting_for_the_camera_picture"); headline: pane.section === "mask" ? S.previewProblem : "" }
            Txt { width: parent.width; wrapMode: Text.Wrap; size: 13; color: Theme.ink2
                text: pane.section === "mask" ? Theme.t("settings.the_effect_plays_in_a_loop") : pane.section === "echo" && !S.echo_on ? Theme.t("settings.turn_the_trail_on")
                    : pane.section === "echo" ? Theme.t("settings.move_to_see_the_trail") : Theme.t("settings.this_is_what_the_call_sees") }
        }
    }
    Sheet { id: exposed; title: Theme.t("settings.the_call_will_see_you"); text: Theme.t("settings.you_are_hidden_now"); yes: Theme.t("settings.restart_anyway"); onAccepted: app.restart() }
    Sheet { id: sure; title: Theme.t("settings.restore_the_defaults"); text: Theme.t("settings.every_setting_in_this_section"); yes: Theme.t("settings.reset_section"); onAccepted: cfg.reset(pane.section) }
}
