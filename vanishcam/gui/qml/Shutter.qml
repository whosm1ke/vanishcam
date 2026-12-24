import QtQuick
import QtQuick.Templates as T

// The shutter. The plate itself carries the status and moves with the effect: closed means you are really gone.
// The right half is always the button, the left one only tells what the call sees.
T.AbstractButton {
    id: shutter
    property string form: "full"                 // full, compact, low
    property bool locked: S.locked
    property string openTitle: Theme.t("common.youre_visible")
    property string openNote: sees
    property string lockTitle: Theme.t("common.vanish")
    property string lockNote: Theme.t("shutter.first_capture_the_room")
    property bool crossed: false
    property real share: S.share                 // 0 open, 1 closed
    property string plateTitle: ""
    property string plateNote: ""
    property bool still: false                   // shown without an action: the countdown, the lock
    property bool inviting: false                // locked, but the button does what is needed to unlock it
    readonly property bool dim: locked && !inviting
    readonly property string seen: S.gone ? Theme.t(S.copies ? "shutter.your_copy" : S.keptAnyway ? "shutter.the_picture_you_kept" : "shutter.an_empty_room")
        : Theme.t(S.copies ? "shutter.you_and_your_copy" : S.light_on ? "shutter.you_with_the_light" : S.echo_on ? "shutter.you_and_a_trail" : S.onlyYou ? "shutter.only_you" : S.retouched ? "shutter.an_adjusted_picture" : "shutter.normal_video")
    readonly property string sees: form === "full" ? Theme.t("shutter.the_call_sees", { what: seen }) : seen
    property double usedAt: 0
    signal used()
    readonly property var z_: form === "full" ? ({ lens: 72, lx: 22, tx: 112, fs: 26, ss: 14, rib: 44, r: 16, h: 100 })
        : form === "compact" ? ({ lens: 52, lx: 10, tx: 74, fs: 19, ss: 13, rib: 36, r: 16, h: 100 }) : ({ lens: 42, lx: 9, tx: 60, fs: 16, ss: 12, rib: 24, r: 14, h: 84 })
    readonly property real half: width / 2
    readonly property string keys: S.system_key_toggle ? "Ctrl + Alt + " + S.system_key_toggle : ""
    readonly property string ways: form !== "full" || !S.byFingers ? keys : keys === "" ? Theme.t("shutter.two_fingers") : Theme.t("shutter.keys_or_two_fingers", { keys: keys })
    readonly property real place: S.reduced ? (share >= 1 ? 1 : 0) : share

    implicitHeight: z_.h
    hoverEnabled: !still
    focusPolicy: still ? Qt.NoFocus : Qt.StrongFocus
    Accessible.role: Accessible.Button
    Accessible.name: locked ? lockTitle : S.gone ? Theme.t("common.youre_hidden") + ". " + Theme.t("common.reappear") : openTitle + ". " + Theme.t("common.vanish")
    Keys.onReturnPressed: click()
    containmentMask: QtObject { function contains(point: point): bool { return point.x >= shutter.half && point.x <= shutter.width && point.y >= 0 && point.y <= shutter.height } }
    onClicked: { const now = Date.now(); if (now - usedAt > 500) { usedAt = now; used() } }      // a double click would undo itself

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
        Shade { radius: shutter.z_.r; depth: 9; opacity: 0.8 }
        Item { x: shutter.half; width: shutter.half; height: parent.height; Focus { of: shutter; radius: shutter.z_.r + 4 } }
    }
    contentItem: Item {
        clip: true
        Half {
            width: shutter.half
            title: shutter.openTitle
            note: S.moving && !shutter.still ? Theme.t("shutter.the_call_sees_the_effect") : shutter.openNote
            mark: Lens { anchors.centerIn: parent; size: shutter.z_.lens; crossed: shutter.crossed }
        }
        Item {                                   // lies under the plate and shows up when it moves away
            visible: !shutter.locked && !shutter.still
            x: shutter.half + 8
            y: 12
            width: shutter.half - 20
            height: parent.height - 26
            Rectangle { y: 2; width: parent.width; height: parent.height; radius: 10; color: Theme.edge }
            Rectangle { y: shutter.down ? 2 : 0; width: parent.width; height: parent.height; radius: 10; color: shutter.hovered && S.gone ? Theme.hover(Theme.key) : Theme.key; border { width: 1; color: Theme.slit } }
        }
        Half {
            visible: !shutter.locked && !shutter.still
            x: shutter.half - 6
            width: shutter.half
            title: Theme.t("common.reappear")
            ink2: Theme.ink2
            note: S.cameraLost ? Theme.t("shutter.when_the_camera_is_back") : shutter.ways
            mark: Ribs { visible: shutter.form !== "low"; anchors.centerIn: parent; tall: shutter.z_.rib + 8; color: Theme.edge }
        }
        Item {
            id: plate
            x: 6 + (1 - (shutter.locked ? 0 : shutter.place)) * (shutter.half - 6)
            y: 6
            width: shutter.half - 6
            height: parent.height - 12
            Behavior on x { enabled: !S.reduced; NumberAnimation { duration: 45 } }
            Rectangle { y: 3; x: 1; width: parent.width - 2; height: parent.height; radius: shutter.z_.r - 6; color: shutter.dim ? Theme.edge : Theme.cast }
            Rectangle {
                anchors.fill: parent
                radius: shutter.z_.r - 6
                color: shutter.dim ? Theme.key : shutter.hovered && !S.moving && !S.gone ? Qt.lighter(Theme.plate, 1.12) : Theme.plate
                border { width: shutter.dim ? 0 : 1; color: Theme.plateHigh }
            }
            Half {
                y: -6
                shift: 6
                width: parent.width
                ink: shutter.dim ? Theme.ink2 : Theme.plateInk
                ink2: ink
                title: shutter.locked ? shutter.lockTitle : shutter.plateTitle !== "" ? shutter.plateTitle : S.gone ? Theme.t("common.youre_hidden")
                    : S.moving ? (S.hidden ? Theme.t("common.vanishing") : Theme.t("common.reappearing")) : Theme.t("common.vanish")
                note: shutter.locked ? shutter.lockNote : shutter.plateTitle !== "" ? shutter.plateNote
                    : S.gone ? shutter.sees : S.moving ? Theme.t(S.hidden ? "shutter.still_visible_on_the_call" : "shutter.already_visible") : shutter.ways
                mark: Item {
                    anchors.fill: parent
                    Icon { visible: shutter.dim; anchors.centerIn: parent; name: "lock"; size: shutter.z_.lens * 0.47; stroke: 1.4; color: Theme.ink2 }
                    Icon { visible: shutter.locked && shutter.inviting; anchors.centerIn: parent; name: "camera"; size: shutter.z_.lens * 0.55; stroke: 1.4; color: Theme.plateInk }
                    Ribs { visible: !shutter.locked; anchors.centerIn: parent; tall: shutter.z_.rib }
                }
            }
        }
    }
}
