import QtQuick

// Several groups of options with titles. only: show just these keys; skip: leave these out.
Column {
    id: list
    property var groups: []
    property var only: null
    property var skip: []
    property bool titles: true
    property var names: ({})                     // other labels where the group title is not visible
    function chosen(options) { return options.filter(o => (!only || only.indexOf(o.key) >= 0) && skip.indexOf(o.key) < 0) }
    spacing: 22
    Repeater {
        model: list.groups.map(g => ({ title: g.title, of: g.of || "", options: list.chosen(g.options) })).filter(g => g.options.length)
        Column {
            id: group
            required property var modelData
            width: list.width
            Txt { visible: list.titles; height: 28; width: parent.width; elide: Text.ElideRight; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading
                text: (group.modelData.of ? Theme.t(group.modelData.of) + ": " : "") + Theme.t(group.modelData.title) }
            Repeater { model: group.modelData.options; OptionRow { required property var modelData; option: modelData; label: list.names[modelData.key] || modelData.label } }
            Rectangle { width: parent.width; height: 1; color: Theme.line }
        }
    }
}
