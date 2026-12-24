import QtQuick

Column {
    id: pane
    property string words
    readonly property var found: words === "" ? [] : cfg.find(words)
    spacing: 8
    Head { title: Theme.t("settings.search"); note: pane.found.length ? Theme.t("settings.settings_found", { n: pane.found.reduce((n, g) => n + g.options.length, 0) }) : Theme.t("settings.nothing_found_try_another_word") }
    Options { width: parent.width; groups: pane.found }
}
