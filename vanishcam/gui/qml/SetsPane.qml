import QtQuick

Column {
    id: pane
    Head { title: Theme.t("common.presets"); note: Theme.t("presets.ready_mixes_of_modes_and"); Key { kind: "plate"; text: Theme.t("presets.save_current"); onClicked: { name.value = ""; name.open() } } }
    Repeater {
        model: S.presets
        Item {
            required property var modelData
            width: pane.width
            height: 54
            Rectangle { width: parent.width; height: 1; color: Theme.line }
            Txt { height: parent.height; width: parent.width - acts.width - 12; elide: Text.ElideRight; font.weight: Font.Medium; text: modelData.label }
            Row { id: acts; anchors { right: parent.right; verticalCenter: parent.verticalCenter } spacing: 8
                Key { visible: modelData.own; kind: "quiet"; implicitHeight: 38; pad: 8; text: Theme.t("common.delete"); onClicked: { bye.name_ = modelData.name; bye.open() } }
                Key { implicitHeight: 38; text: Theme.t("presets.apply"); onClicked: app.usePreset(modelData.name) } }
        }
    }
    Rectangle { width: parent.width; height: 1; color: Theme.line }
    Sheet { id: name; ask: true; title: Theme.t("presets.preset_name"); check: text => cfg.savePreset(text) }
    Sheet { id: bye; property string name_; title: Theme.t("presets.delete_the_preset", { name: name_ }); yes: Theme.t("common.delete"); onAccepted: cfg.deletePreset(name_) }
}
