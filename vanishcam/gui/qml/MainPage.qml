import QtQuick
import QtQuick.Templates as T

// The main window. The full, compact (above the tray) and low (200% scale) forms have the same parts.
Item {
    id: page
    readonly property string form: Window.window ? Window.window.form : "full"
    readonly property var go: Window.window ? Window.window.go : (() => {})
    readonly property var modes: [
        { key: "guard", name: "main.household", full: "section.guard", on: S.guard_on, act: "do/guard" },
        { key: "light", name: "option.system.key_light", full: "section.light", on: S.light_on, act: "do/light" },
        { key: "loop", name: "main.band", full: "section.loop", on: S.route === "settings:loop", act: "" },
        { key: "echo", name: "main.echo", full: "section.echo", on: S.echo_on, act: "do/echo" }]

    function press() { S.locked ? app.capture() : app.toggle() }

    component Live: Pane {
        source: "call"
        empty: Theme.t("common.waiting_for_the_camera_picture")
        Rectangle {
            visible: S.cameraLost
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 14 }
            height: Math.max(lost.implicitHeight + 24, 68)
            radius: 10
            color: Theme.errBack
            Icon { x: 16; anchors.verticalCenter: parent.verticalCenter; name: "warn"; size: 26; stroke: 1.3; color: Theme.err }
            Column {
                id: lost
                x: 56
                width: parent.width - x - again.width - 26
                anchors.verticalCenter: parent.verticalCenter
                Txt { width: parent.width; elide: Text.ElideRight; text: Theme.t("main.camera_is_gone", { name: S.cameraName }); font.weight: Font.DemiBold }
                Txt { width: parent.width; wrapMode: Text.Wrap; text: S.hidden ? Theme.t("main.the_call_still_sees_an") : Theme.t("main.the_call_is_frozen_on") }
            }
            Key { id: again; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } text: Theme.t("main.pick_another"); onClicked: app.page("camera") }
        }
    }
    component Gate: Shutter {
        form: page.form
        lockTitle: Theme.t("common.capture_the_room")
        lockNote: Theme.t("main.needed_to_vanish")
        enabled: !S.cameraLost || !S.hidden
        onClicked: page.press()
    }
    component Arrows: Row {
        property int tall: 44
        property int wide: 48
        spacing: 8
        Key { sign: "back"; hint: Theme.t("main.previous_effect"); implicitWidth: parent.wide; implicitHeight: parent.tall; onClicked: fx.makeMainAt((S.fxMain + S.fxList.length) % (S.fxList.length + 1)) }
        Key { sign: "next"; hint: Theme.t("main.next_effect"); implicitWidth: parent.wide; implicitHeight: parent.tall; onClicked: fx.makeMainAt((S.fxMain + 1) % (S.fxList.length + 1)) }
        Key { text: Theme.t("main.all_effects"); pad: 8; implicitHeight: parent.tall; width: parent.width - 2 * parent.wide - 16; onClicked: page.go("effects") }
    }
    component Modes: Grid {
        id: grid
        property int tall: 62
        spacing: 8
        Repeater {
            model: page.modes
            ModeKey {
                required property var modelData
                width: (grid.width - (grid.columns - 1) * grid.spacing) / grid.columns
                implicitHeight: grid.tall
                text: Theme.t(modelData.name)
                full: Theme.t(modelData.full)
                on: modelData.on
                onClicked: modelData.act !== "" ? app.do(modelData.act) : page.go("settings:loop")
            }
        }
    }
    component Fact: Item {
        property string name
        property string value
        width: parent.width
        height: Math.max(20, right.implicitHeight)
        Txt { id: left; text: parent.name; color: Theme.ink2 }
        Txt { id: right; anchors.right: parent.right; width: parent.width - left.width - 12; horizontalAlignment: Text.AlignRight; elide: Text.ElideRight; text: parent.value }
    }
    component Effect: Column {
        spacing: 2
        property int size: 20
        Txt { width: parent.width; text: S.effectName; size: parent.size; font.weight: Font.DemiBold; wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight }
        Txt { visible: !S.random; text: S.effectSeconds.toFixed(1).replace(".", S.language === "en" ? "." : ",") + " " + Theme.t("common.seconds"); color: Theme.ink2 }
    }

    Loader { anchors.fill: parent; focus: true; sourceComponent: page.form === "full" ? full : page.form === "low" ? low : compact }

    Component {
        id: full
        Item {
            readonly property real wide: Math.min(width - 336, (height - 128) * 16 / 9)
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                y: Math.max(0, Math.round((parent.height - height - 16) / 2))
                spacing: 16
                Column {
                    spacing: 12
                    Live { width: wide; height: Math.round(wide * 9 / 16) - 1 }
                    Gate { width: wide }
                }
                Column {
                    width: 288
                    height: wide * 9 / 16 + 111
                    spacing: 14
                    Txt { text: Theme.t("main.effect"); font.weight: Font.DemiBold; topPadding: 2; Accessible.role: Accessible.Heading }
                    Row {
                        width: parent.width
                        spacing: 16
                        Knob { id: knob }
                        Effect { width: parent.width - 132; anchors.verticalCenter: parent.verticalCenter }
                    }
                    Arrows { width: parent.width }
                    Txt { text: Theme.t("common.modes"); font.weight: Font.DemiBold; topPadding: 8; Accessible.role: Accessible.Heading }
                    Modes { width: parent.width; columns: 2 }
                    Item { width: 1; height: Math.max(0, parent.height - 116 - 22 - 44 - 28 - 132 - 148 - 14 * 6) }
                    Column {
                        width: parent.width
                        spacing: 9
                        Rectangle { width: parent.width; height: 1; color: Theme.line }
                        Fact { name: Theme.t("main.camera"); value: S.cameraName }
                        Fact { name: Theme.t("main.output"); value: "OBS Virtual Camera" }
                        Fact { name: Theme.t("main.room"); value: S.locked ? Theme.t("main.not_captured_yet") : Theme.t("main.captured_at", { time: S.backgroundAt }) }
                        Row {
                            width: parent.width
                            spacing: 8
                            topPadding: 3
                            Key { width: (parent.width - 8) / 2; pad: 6; text: S.locked ? Theme.t("main.capture") : Theme.t("main.capture_again"); onClicked: app.capture() }
                            Key { width: (parent.width - 8) / 2; pad: 6; text: Theme.t("common.settings"); onClicked: page.go("settings") }
                        }
                    }
                }
            }
        }
    }
    Component {
        id: compact
        Flickable {
            contentHeight: stack.height + 12
            boundsBehavior: Flickable.StopAtBounds
            clip: true
            T.ScrollBar.vertical: Bar { }
            Column {
                id: stack
                x: 16
                width: parent.width - 32
                spacing: 14
                // In a very low window the picture gets smaller: the shutter must always be in sight.
                Live { anchors.horizontalCenter: parent.horizontalCenter; height: Math.min(Math.round(parent.width * 9 / 16), Math.max(110, page.height - 126)); width: Math.min(parent.width, Math.round(height * 16 / 9)) }
                Gate { width: parent.width }
                Row {
                    width: parent.width
                    spacing: 16
                    Knob { implicitWidth: 100; implicitHeight: 100 }
                    Column {
                        width: parent.width - 116
                        spacing: 10
                        anchors.verticalCenter: parent.verticalCenter
                        Txt { width: parent.width; text: S.effectName; size: 20; font.weight: Font.DemiBold; elide: Text.ElideRight }
                        Arrows { width: parent.width }
                    }
                }
                Modes { width: parent.width; columns: 4; tall: 60 }
                Rectangle { width: parent.width; height: 1; color: Theme.line }
                Item {
                    width: parent.width
                    height: 36
                    Key { x: -8; pad: 8; kind: "quiet"; implicitHeight: 36; text: S.locked ? Theme.t("common.capture_the_room") : Theme.t("common.capture_again"); onClicked: app.capture() }
                    Key { anchors.right: parent.right; anchors.rightMargin: -8; pad: 8; kind: "quiet"; implicitHeight: 36; text: Theme.t("common.settings"); onClicked: page.go("settings") }
                }
            }
        }
    }
    Component {
        id: low
        Row {
            leftPadding: 14
            spacing: 14
            Live { height: parent.height - 14; width: Math.min(height * 16 / 9, parent.width - 386) }
            Column {
                width: parent.width - x - 14
                height: parent.height - 14
                spacing: Math.max(6, (height - 84 - 86 - 53 - 34) / 3)
                Gate { width: parent.width }
                Row {
                    width: parent.width
                    spacing: 12
                    Knob { implicitWidth: 86; implicitHeight: 86 }
                    Column {
                        width: parent.width - 98
                        spacing: 8
                        anchors.verticalCenter: parent.verticalCenter
                        Txt { width: parent.width; text: S.effectName; size: 18; font.weight: Font.DemiBold; elide: Text.ElideRight }
                        Arrows { width: parent.width; tall: 40; wide: 44 }
                    }
                }
                Modes { width: parent.width; columns: 4; tall: 50; spacing: 6 }
                Item {
                    width: parent.width
                    height: 34
                    Key { x: -8; pad: 8; kind: "quiet"; implicitHeight: 34; text: S.locked ? Theme.t("common.capture_the_room") : Theme.t("common.capture_again"); onClicked: app.capture() }
                    Key { anchors.right: parent.right; anchors.rightMargin: -8; pad: 8; kind: "quiet"; implicitHeight: 34; text: Theme.t("common.settings"); onClicked: page.go("settings") }
                }
            }
        }
    }
}
