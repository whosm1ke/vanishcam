import QtQuick

Column {
    id: pane
    property string words
    readonly property var found: words === "" ? [] : cfg.find(words)
    readonly property var look: words === "" ? [] : cfg.findLook(words)
    readonly property int count: look.length + found.reduce((n, g) => n + g.options.length, 0)
    spacing: 8
    Head { title: Theme.t("settings.search"); note: pane.count ? Theme.t("settings.settings_found", { n: pane.count }) : Theme.t("settings.no_such_setting") }
    LookPane { visible: pane.look.length > 0; width: parent.width; only: pane.look }
    Options { width: parent.width; groups: pane.found }
}
