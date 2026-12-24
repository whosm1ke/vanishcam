import QtQuick
import QtQuick.Templates as T

// The shutter. The plate itself carries the status and moves with the effect: closed means you are really gone.
T.AbstractButton {
    id: shutter
    property string form: "full"                 // full, compact, low
    property bool locked: S.locked
    property string openTitle: Theme.t("common.youre_visible")
    property string openNote: form === "full" ? Theme.t("common.the_call_sees_normal_video") : Theme.t("shutter.normal_video")
    property string lockTitle: Theme.t("shutter.shutter_locked")
    property string lockNote: Theme.t("shutter.first_capture_the_room")
    property bool crossed: false
    property real share: S.share                 // 0 open, 1 closed
    property string plateTitle: ""
    property string plateNote: ""
    property bool still: false                   // shown without an action: the countdown, the lock
    readonly property var z_: form === "full" ? ({ lens: 72, lx: 22, tx: 112, fs: 26, ss: 14, rib: 44, r: 16, h: 100 })
        : form === "compact" ? ({ lens: 52, lx: 10, tx: 74, fs: 19, ss: 13, rib: 36, r: 16, h: 100 }) : ({ lens: 42, lx: 9, tx: 60, fs: 16, ss: 12, rib: 24, r: 14, h: 84 })
    readonly property real half: width / 2
    readonly property string keys: S.system_key_toggle ? "Ctrl + Alt + " + S.system_key_toggle : ""
    readonly property real place: S.reduced ? (share >= 1 ? 1 : 0) : share

    implicitHeight: z_.h
    hoverEnabled: !still
    focusPolicy: still ? Qt.NoFocus : Qt.StrongFocus
    Accessible.role: Accessible.Button
    Accessible.name: locked ? lockTitle : S.gone ? Theme.t("common.youre_hidden") + ". " + Theme.t("common.reappear") : openTitle + ". " + Theme.t("common.vanish")
    Keys.onReturnPressed: click()

    component Half: Item {
        id: part
        property alias mark: spot.data
        property string title
        property string note
        property color ink: Theme.ink
        property color ink2: Theme.inkRecess
        property real shift: 0
        height: shutter.height
        Item { id: spot; x: shutter.z_.lx - part.shift; width: shutter.z_.lens; height: parent.height }
        Column {
            x: shutter.z_.tx - part.shift
            width: parent.width - x - 6
            anchors.verticalCenter: parent.verticalCenter
            Txt { width: parent.width; text: part.title; size: shutter.z_.fs; color: part.ink; font { weight: Font.DemiBold; letterSpacing: -0.02 * shutter.z_.fs } fontSizeMode: Text.HorizontalFit; minimumPixelSize: 11 }
            Txt { width: parent.width; visible: text !== ""; text: part.note; size: shutter.z_.ss; color: part.ink2; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 10 }
        }
    }

    background: Item {
        Rectangle { y: 1; width: parent.width; height: parent.height; radius: shutter.z_.r; color: Theme.dark ? "#2B342F" : "#F2F4F0" }
        Rectangle { anchors.fill: parent; radius: shutter.z_.r; color: Theme.recess }
        Rectangle { x: 2; width: parent.width - 4; height: 9; radius: shutter.z_.r; opacity: 0.8; gradient: Gradient { GradientStop { position: 0; color: Theme.shade } GradientStop { position: 1; color: "transparent" } } }
        Focus { of: shutter; radius: shutter.z_.r + 4 }
    }
    contentItem: Item {
        clip: true
        Half {
            width: shutter.half
            title: shutter.openTitle
            note: S.moving && !shutter.still ? Theme.t("shutter.the_call_sees_the_effect") : shutter.openNote
            mark: Lens { anchors.centerIn: parent; size: shutter.z_.lens; crossed: shutter.crossed }
        }
        Half {
            visible: !shutter.locked && !shutter.still
            x: shutter.half - 6
            width: shutter.half
            title: Theme.t("common.reappear")
            note: S.cameraLost ? Theme.t("shutter.when_the_camera_is_back") : shutter.keys
            mark: Ribs { visible: shutter.form !== "low"; anchors.centerIn: parent; tall: shutter.z_.rib + 8; color: Theme.edge }
        }
        Item {
            id: plate
            x: 6 + (1 - (shutter.locked ? 0 : shutter.place)) * (shutter.half - 6)
            y: 6
            width: shutter.half - 6
            height: parent.height - 12
            Behavior on x { enabled: !S.reduced; NumberAnimation { duration: 45 } }
            Rectangle { y: 3; x: 1; width: parent.width - 2; height: parent.height; radius: shutter.z_.r - 6; color: shutter.locked ? Theme.edge : Theme.cast }
            Rectangle {
                anchors.fill: parent
                radius: shutter.z_.r - 6
                color: shutter.locked ? Theme.key : shutter.hovered && !S.moving ? Qt.lighter(Theme.plate, 1.12) : Theme.plate
                border { width: shutter.locked ? 0 : 1; color: Theme.plateHigh }
            }
            Half {
                y: -6
                shift: 6
                width: parent.width
                ink: shutter.locked ? Theme.ink2 : Theme.plateInk
                ink2: ink
                title: shutter.locked ? shutter.lockTitle : shutter.plateTitle !== "" ? shutter.plateTitle : S.gone ? Theme.t("common.youre_hidden")
                    : S.moving ? (S.hidden ? Theme.t("common.vanishing") : Theme.t("common.reappearing")) : Theme.t("common.vanish")
                note: shutter.locked ? shutter.lockNote : shutter.plateTitle !== "" ? shutter.plateNote
                    : S.gone ? (shutter.form === "full" ? Theme.t("shutter.the_call_sees_an_empty") : Theme.t("shutter.an_empty_room")) : S.moving ? Theme.t("shutter.still_visible_on_the_call") : shutter.keys
                mark: Item {
                    anchors.fill: parent
                    Icon { visible: shutter.locked; anchors.centerIn: parent; name: "lock"; size: shutter.z_.lens * 0.47; stroke: 1.4; color: Theme.ink2 }
                    Ribs { visible: !shutter.locked; anchors.centerIn: parent; tall: shutter.z_.rib }
                }
            }
        }
    }
}
