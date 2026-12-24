import QtQuick

// A section without a page of its own: all options from the schema.
Column {
    id: pane
    property string section: "picture"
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
    Options {
        width: parent.width
        groups: cfg.section(pane.section).filter(g => g.id !== "hotkeys")
    }
    Sheet { id: exposed; title: Theme.t("settings.the_call_will_see_you"); text: Theme.t("settings.you_are_hidden_now"); yes: Theme.t("settings.restart_anyway"); onAccepted: app.restart() }
    Sheet { id: sure; title: Theme.t("settings.restore_the_defaults"); text: Theme.t("settings.every_setting_in_this_section"); yes: Theme.t("settings.reset_section"); onAccepted: cfg.reset(pane.section) }
}
