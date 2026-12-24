import QtQuick
import QtQuick.Templates as T

// A small shutter on top of the call. Screen sharing does not show it.
Window {
    id: tip
    readonly property bool small: S.indicatorSmall
    readonly property bool lost: S.cameraLost || S.problem !== ""
    title: "VanishCam: " + Theme.t("indicator.indicator")
    width: (small ? 60 : 224) + 16
    height: 60 + 16
    color: "transparent"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint

    Rectangle { x: 8; y: 11; width: parent.width - 16; height: 58; radius: 17; color: "#40000000" }
    Rectangle {
        id: shell
        x: 8
        y: 6
        width: parent.width - 16
        height: 60
        radius: 17
        color: Theme.body
        border { width: 1; color: Theme.edge }

        T.AbstractButton {
            id: gate
            x: 4
            y: 4
            width: parent.width - 8
            height: 52
            hoverEnabled: true
            focusPolicy: Qt.NoFocus
            Accessible.name: S.gone ? Theme.t("common.youre_hidden") : Theme.t("common.youre_visible")
            onClicked: tip.lost ? app.go("main") : app.toggle()
            onDoubleClicked: app.go("main")
            background: Rectangle { radius: 13; color: Theme.recess; Rectangle { x: 2; width: parent.width - 4; height: 7; radius: 13; opacity: 0.8; gradient: Gradient { GradientStop { position: 0; color: Theme.shade } GradientStop { position: 1; color: "transparent" } } } }
            contentItem: Item {
                Lens { x: tip.small ? 6 : 9; anchors.verticalCenter: parent.verticalCenter; size: tip.small ? 40 : 34; crossed: tip.lost }
                Txt { visible: !tip.small && !tip.lost && S.share < 0.05; x: 50; width: 56; height: parent.height; text: Theme.t("indicator.visible"); size: 15; font.weight: Font.DemiBold; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 11 }
                Txt { visible: !tip.small && !tip.lost && S.gone; x: 110; width: 104; height: parent.height; horizontalAlignment: Text.AlignHCenter; text: Theme.t("common.reappear"); size: 14; font.weight: Font.DemiBold; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 11 }
                Column {
                    visible: !tip.small && tip.lost
                    x: 52
                    width: parent.width - 58
                    anchors.verticalCenter: parent.verticalCenter
                    Txt { width: parent.width; text: S.cameraLost ? Theme.t("indicator.camera_lost") : Theme.t("indicator.needs_attention"); font.weight: Font.DemiBold; elide: Text.ElideRight }
                    Txt { width: parent.width; size: 12; color: Theme.inkRecess; text: S.hidden ? Theme.t("indicator.the_call_sees_the_room") : Theme.t("indicator.click_to_find_out"); fontSizeMode: Text.HorizontalFit; minimumPixelSize: 9 }
                }
                Rectangle {
                    readonly property real place: S.reduced ? (S.gone ? 1 : 0) : S.share
                    visible: !tip.lost && (!tip.small || place > 0)
                    x: tip.small ? 5 + (1 - place) * 46 : 5 + (1 - place) * 103
                    y: 5
                    width: tip.small ? 42 : 103
                    height: 42
                    radius: 8
                    color: gate.hovered ? Qt.lighter(Theme.plate, 1.12) : Theme.plate
                    border { width: 1; color: Theme.plateHigh }
                    Behavior on x { enabled: !S.reduced; NumberAnimation { duration: 45 } }
                    Ribs { visible: tip.small; anchors.centerIn: parent; tall: 22; color: Theme.plateInk }
                    Txt { visible: !tip.small; x: 4; width: parent.width - 8; height: parent.height; horizontalAlignment: Text.AlignHCenter; color: Theme.plateInk; size: 15; font.weight: Font.DemiBold; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 10
                        text: S.gone ? Theme.t("indicator.hidden") : S.moving ? (S.hidden ? Theme.t("common.vanishing") : Theme.t("common.reappearing")) : Theme.t("common.vanish") }
                }
            }
        }
    }
    // Can be dragged by any place. Shrinks at the edge of the screen.
    DragHandler {
        target: null
        dragThreshold: 6
        onActiveChanged: if (active) tip.startSystemMove()
    }
    onXChanged: settle.restart()
    onYChanged: settle.restart()
    Timer {
        id: settle
        interval: 250
        onTriggered: {
            if (!tip.visible) return
            const left = tip.x - tip.Screen.virtualX, right = tip.Screen.width - left - tip.width
            const near = left < 12 || right < 12
            if (near !== S.indicatorSmall) {
                app.setIndicatorSmall(near)
                if (right < 12) tip.x = tip.Screen.virtualX + tip.Screen.width - 76
            }
            SHELL.remember_indicator()
        }
    }
}
