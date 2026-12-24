import QtQuick

Column {
    id: pane
    Head { title: Theme.t("common.presets"); note: Theme.t("presets.ready_mixes_of_modes_and"); Key { kind: "plate"; text: Theme.t("presets.save_current"); onClicked: { name.value = ""; name.open() } } }
    Repeater {
        model: S.presets
        Item {
            required property var modelData
            width: pane.width
            height: Math.max(54, what.height + 18)
            Rectangle { width: parent.width; height: 1; color: Theme.line }
            Column { id: what; width: parent.width - acts.width - 12; anchors.verticalCenter: parent.verticalCenter
                Txt { width: parent.width; elide: Text.ElideRight; font.weight: Font.Medium; text: modelData.label }
                Txt { visible: text !== ""; width: parent.width; wrapMode: Text.Wrap; size: 13; color: Theme.ink2; text: Theme.t(modelData.note) } }
            Row { id: acts; anchors { right: parent.right; verticalCenter: parent.verticalCenter } spacing: 8
                Key { visible: modelData.own; kind: "quiet"; implicitHeight: 38; pad: 8; text: Theme.t("common.delete"); onClicked: { bye.name_ = modelData.name; bye.open() } }
                Row { visible: modelData.on; spacing: 8; Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 18; height: 5; radius: 2.5; color: Theme.brass } Txt { height: 38; rightPadding: 12; font.weight: Font.Medium; text: Theme.t("presets.on_now") } }
                Key { visible: !modelData.on; implicitHeight: 38; text: Theme.t("presets.apply"); onClicked: app.usePreset(modelData.name) } }
        }
    }
    Rectangle { width: parent.width; height: 1; color: Theme.line }
    Sheet { id: name; ask: true; title: Theme.t("presets.preset_name"); check: text => cfg.savePreset(text) }
    Sheet { id: bye; property string name_; title: Theme.t("presets.delete_the_preset", { name: name_ }); text: Theme.t("common.it_cannot_be_undone"); yes: Theme.t("common.delete"); onAccepted: cfg.deletePreset(name_) }
}
