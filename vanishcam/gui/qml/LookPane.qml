import QtQuick

Column {
    id: pane
    Head { title: Theme.t("common.look_and_startup") }
    component Line: Item {
        id: line
        property string label
        property string note
        default property alias extra: side.data
        width: pane.width
        height: Math.max(56, words.height + 16, side.height + 14)
        Rectangle { width: parent.width; height: 1; color: Theme.line }
        Column { id: words; width: Math.max(160, parent.width - side.width - 20); anchors.verticalCenter: parent.verticalCenter; Txt { width: parent.width; wrapMode: Text.Wrap; text: line.label } Txt { visible: text !== ""; width: parent.width; wrapMode: Text.Wrap; size: 13; color: Theme.ink2; text: line.note } }
        Item { id: side; anchors { right: parent.right; verticalCenter: parent.verticalCenter } width: childrenRect.width; height: childrenRect.height }
    }
    component Choice: Loader {
        property string key
        property string name                     // for screen readers
        property var choices
        sourceComponent: pane.width > 720 ? wide : tight
        Component { id: wide; Segments { choices: parent.choices; current: S[parent.key]; onPicked: value => app.setPref(parent.key, value) } }
        Component { id: tight; Pick { width: 220; name: parent.name; choices: parent.choices; current: S[parent.key]; onPicked: value => app.setPref(parent.key, value) } }
    }
    Line { label: Theme.t("look_page.language"); Choice { name: Theme.t("look_page.language"); key: "language"; choices: [{ value: "en", label: "pref.language.en" }, { value: "uk", label: "pref.language.uk" }] } }
    Line { label: Theme.t("look_page.theme"); Choice { name: Theme.t("look_page.theme"); key: "theme"; choices: [{ value: "system", label: "pref.theme.system" }, { value: "light", label: "pref.theme.light" }, { value: "dark", label: "pref.theme.dark" }] } }
    Line { label: Theme.t("look_page.floating_indicator"); note: Theme.t("look_page.people_you_share_your_screen"); Choice { name: Theme.t("look_page.floating_indicator"); key: "indicator"; choices: [{ value: "never", label: "pref.indicator.never" }, { value: "hidden", label: "pref.indicator.hidden" }, { value: "always", label: "pref.indicator.always" }] } }
    Line { label: Theme.t("look_page.close_button"); Choice { name: Theme.t("look_page.close_button"); key: "close"; choices: [{ value: "tray", label: "pref.close.tray" }, { value: "quit", label: "pref.close.quit" }] } }
    Line { label: Theme.t("look_page.start_with_windows"); note: Theme.t("look_page.the_app_opens_straight_in"); Toggle { on: S.autostart; name: Theme.t("look_page.start_with_windows"); onPicked: on => app.setAutostart(on) } }
    Line { label: Theme.t("look_page.interface_animation"); note: Theme.t("look_page.the_vanishing_effect_in_the"); Choice { name: Theme.t("look_page.interface_animation"); key: "motion"; choices: [{ value: "system", label: "pref.theme.system" }, { value: "less", label: "pref.motion.less" }] } }
    Line { label: Theme.t("look_page.log_and_app_files"); Row { spacing: 8; Key { implicitHeight: 38; text: Theme.t("look_page.log"); onClicked: app.open("log") } Key { implicitHeight: 38; text: Theme.t("common.folder"); onClicked: app.open("folder") } } }
    Rectangle { width: parent.width; height: 1; color: Theme.line }
}
