import QtQuick

// The console of the band.
Column {
    id: pane
    readonly property bool two: width > 700
    spacing: 10
    Component.onCompleted: band.opened()
    Head { title: Theme.t("section.loop"); note: Theme.t("band.record_yourself_and_your_copy") }
    Grid {
        columns: pane.two ? 2 : 1
        spacing: 28
        width: parent.width
        Column {
            width: pane.two ? pane.width - 328 : pane.width
            spacing: 10
            Pane { width: parent.width; height: Math.round(width * 9 / 16); source: "call"; empty: Theme.t("common.waiting_for_the_camera_picture"); headline: S.bandCounting ? S.bandStatus : "" }
            Rectangle { width: parent.width; height: 6; radius: 3; color: Theme.recess; Rectangle { width: parent.width * S.bandPlace; height: 6; radius: 3; color: S.bandRecording ? Theme.err : Theme.plate } }
        }
        Column {
            width: pane.two ? 300 : pane.width
            spacing: 8
            Txt { width: parent.width; size: 16; font.weight: Font.DemiBold; wrapMode: Text.Wrap; text: S.bandStatus; Accessible.role: Accessible.StatusBar }
            Key { width: parent.width; implicitHeight: 52; kind: "plate"; text: Theme.t(({ finish: "band.finish_the_layer", cancel: "band.cancel_recording" })[S.bandButton] || "option.system.key_record"); hint: "Ctrl + Alt + " + S.system_key_record; onClicked: app.do("do/record") }
            Row { width: parent.width; spacing: 8
                Key { width: (parent.width - 8) / 2; pad: 6; text: S.paused ? Theme.t("band.play") : Theme.t("band.pause"); enabled: S.layers.length > 0; onClicked: app.do("do/pause") }
                Key { width: (parent.width - 8) / 2; pad: 6; text: Theme.t("band.remove_all"); enabled: S.layers.length > 0; onClicked: S.layers.length > 1 ? sure.open() : band.clear() } }
            Repeater {
                model: S.layers
                Item {
                    required property var modelData
                    width: parent.width
                    height: 44
                    Rectangle { width: parent.width; height: 1; color: Theme.line }
                    Txt { height: parent.height; width: parent.width - 120; elide: Text.ElideRight; text: Theme.t("band.layer", { n: modelData.number }) + (modelData.backwards ? ", " + Theme.t("band.backwards") : "") }
                    Toggle { anchors { right: parent.right; rightMargin: 48; verticalCenter: parent.verticalCenter } on: !modelData.muted; name: Theme.t("band.layer", { n: modelData.number }); onPicked: on => band.mute(modelData.number, !on) }
                    Key { anchors { right: parent.right; verticalCenter: parent.verticalCenter } implicitWidth: 36; implicitHeight: 34; sign: "bin"; hint: Theme.t("band.remove_layer"); onClicked: band.remove(modelData.number) }
                }
            }
            Txt { topPadding: 6; text: Theme.t("band.microphone"); font.weight: Font.DemiBold }
            Pick { width: parent.width; raw: true; name: Theme.t("band.microphone"); choices: [{ value: "", label: Theme.t("band.default_windows_microphone") }].concat(S.microphones.map(m => ({ value: m, label: m }))); current: S.sound_mic; onPicked: value => cfg.set("sound.mic", value) }
            Rectangle { width: parent.width; height: 6; radius: 3; color: Theme.recess; Accessible.name: Theme.t("band.microphone_level"); Rectangle { width: parent.width * S.bandLevel; height: 6; radius: 3; color: Theme.brass } }
        }
    }
    Options { width: parent.width; groups: cfg.section("loop") }
    Sheet { id: sure; title: Theme.t("band.remove_all_copies", { n: S.layers.length }); text: Theme.t("band.they_cannot_be_restored"); yes: Theme.t("band.remove_all"); onAccepted: band.clear() }
}
