import QtQuick
import QtQuick.Templates as T

Column {
    id: pane
    property string recording: ""
    property bool wrong: false                   // the last pressed key was not a letter
    onRecordingChanged: { wrong = false; app.holdHotkeys(recording !== "") }
    Component.onDestruction: app.holdHotkeys(false)
    readonly property var actions: [["toggle", "option.system.key_toggle"], ["background", "option.system.key_background"], ["gesture", "section.gesture"], ["guard", "section.guard"], ["light", "option.system.key_light"], ["pin", "option.system.key_pin"], ["next", "option.system.key_next"], ["record", "option.system.key_record"], ["undo", "option.system.key_undo"], ["clear", "option.system.key_clear"], ["echo", "section.echo"]]
    Head { title: Theme.t("common.hotkeys"); note: Theme.t("hotkeys.they_work_in_any_app"); Key { text: Theme.t("hotkeys.restore_defaults"); implicitHeight: 40; onClicked: app.resetHotkeys() } }
    component Cap: Rectangle {
        property string text
        width: Math.max(24, label.implicitWidth + 12)
        height: 22
        radius: 5
        color: Theme.key
        border { width: 1; color: Theme.edge }
        Rectangle { z: -1; y: 1.5; width: parent.width; height: parent.height; radius: 5; color: Theme.edge }
        Txt { id: label; anchors.centerIn: parent; size: 12; font.weight: Font.Medium; text: parent.text }
    }
    Repeater {
        model: pane.actions
        Item {
            id: line
            required property var modelData
            readonly property string name: modelData[0]
            readonly property string letter: S["system_key_" + name]
            readonly property bool waits: pane.recording === name
            readonly property bool busy: S.busyKeys.indexOf(name) >= 0
            width: pane.width
            height: Math.max(43, side.height + 8, what.height + 12)
            Rectangle { width: parent.width; height: 1; color: Theme.line }
            Txt { id: what; width: Math.min(implicitWidth, parent.width - keys.width - 14); anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.Wrap; visible: pane.width > 560 || !line.waits && !line.busy; text: Theme.t(line.modelData[1]) }
            Row {
                id: side
                anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                spacing: 14
                Txt { visible: line.waits; width: Math.min(implicitWidth, pane.width - keys.width - 14); anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.Wrap; color: pane.wrong ? Theme.err : Theme.ink2; text: pane.wrong ? Theme.t("hotkeys.it_must_be_a_letter") : Theme.t("hotkeys.press_a_letter_delete_removes") }
                Row { visible: line.busy && !line.waits; anchors.verticalCenter: parent.verticalCenter; spacing: 7
                    Icon { anchors.verticalCenter: parent.verticalCenter; name: "warn"; stroke: 1.5; color: Theme.err }
                    Txt { width: Math.min(implicitWidth, pane.width - keys.width - 40); wrapMode: Text.Wrap; color: Theme.err; font.weight: Font.Medium; text: Theme.t("hotkeys.ctrl_alt_is_taken_by", { letter: line.letter }) } }
                T.AbstractButton {
                    id: keys
                    implicitWidth: caps.implicitWidth + 12
                    implicitHeight: 34
                    hoverEnabled: true
                    focusPolicy: Qt.StrongFocus
                    Accessible.name: Theme.t(line.modelData[1]) + ": " + (line.letter ? "Ctrl Alt " + line.letter : Theme.t("hotkeys.no_key"))
                    onClicked: { pane.recording = line.name; forceActiveFocus() }
                    onActiveFocusChanged: if (!activeFocus && line.waits) pane.recording = ""
                    Keys.onPressed: event => {
                        if (!line.waits) { if (event.key === Qt.Key_Return) { click(); event.accepted = true } return }
                        event.accepted = true
                        if (event.key === Qt.Key_Escape) pane.recording = ""
                        else if (event.key === Qt.Key_Delete || event.key === Qt.Key_Backspace) { app.setHotkey(line.name, ""); pane.recording = "" }
                        else if (app.pressHotkey(line.name, event.nativeScanCode, event.key)) pane.recording = ""
                        else pane.wrong = [Qt.Key_Control, Qt.Key_Alt, Qt.Key_AltGr, Qt.Key_Shift, Qt.Key_Meta].indexOf(event.key) < 0
                    }
                    Keys.onShortcutOverride: event => event.accepted = line.waits
                    background: Item {
                        Rectangle { anchors.fill: parent; radius: 8; color: line.waits ? Theme.recess : keys.hovered ? Theme.soft : "transparent"; border { width: line.waits ? 2 : 0; color: Theme.ink } }
                        Focus { of: keys; visible: keys.visualFocus && !line.waits; radius: 11 }
                    }
                    contentItem: Item {
                        Row {
                            id: caps
                            anchors.centerIn: parent
                            spacing: 5
                            Cap { text: "Ctrl"; visible: line.letter !== "" || line.waits }
                            Cap { text: "Alt"; visible: line.letter !== "" || line.waits }
                            Cap { visible: !line.waits && line.letter !== ""; text: line.letter }
                            Rectangle { visible: line.waits; width: 24; height: 22; radius: 5; color: "transparent"; border { width: 1.5; color: Theme.ink2 } Rectangle { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 4 } width: 12; height: 4; radius: 2; color: Theme.brass } }
                            Txt { visible: line.letter === "" && !line.waits; height: 22; color: Theme.ink2; text: Theme.t("hotkeys.no_key") }
                        }
                    }
                }
            }
        }
    }
    Rectangle { width: parent.width; height: 1; color: Theme.line }
}
