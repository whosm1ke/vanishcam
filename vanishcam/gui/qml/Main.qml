import QtQuick
import QtQuick.Templates as T

Window {
    id: win
    title: "VanishCam"
    color: Theme.body
    width: 1184
    height: 644
    minimumWidth: 440
    minimumHeight: 336
    // Windows gives the frame, the shadow and the snapping, the title bar with the buttons is ours.
    flags: Qt.Window | Qt.CustomizeWindowHint | Qt.ExpandedClientAreaHint | Qt.NoTitleBarBackgroundHint

    readonly property string form: width >= 1000 && height >= 560 ? "full" : height < 600 && width >= 800 ? "low" : "compact"
    readonly property bool deep: S.page === "main" && S.route !== "main"
    readonly property bool trouble: S.problem !== "" && !deep

    // An unsaved effect or light is never lost silently.
    function go(route) {
        const loose = S.route === "effects" && S.fx.loose || S.route === "settings:light" && S.look.loose
        if (loose && route !== S.route) { leave.route = route; leave.open(); return }
        if (S.route === "effects" && route !== S.route && S.fx.unsaved) fx.revert()       // a random mix nobody has touched
        app.go(route)
    }

    function back() { go(S.route.startsWith("settings:") && width < 660 ? "settings" : "main") }

    Rectangle {
        id: bar
        width: parent.width
        height: 40
        z: 5
        color: Theme.body
        DragHandler { target: null; onActiveChanged: if (active) win.startSystemMove() }
        TapHandler { onDoubleTapped: win.visibility === Window.Maximized ? win.showNormal() : win.showMaximized() }
        Row {
            x: win.deep ? 8 : 16
            height: parent.height
            spacing: win.deep ? 4 : 10
            Key { visible: win.deep; kind: "quiet"; sign: "back"; hint: Theme.t("common.back"); implicitHeight: 32; implicitWidth: 36; anchors.verticalCenter: parent.verticalCenter; onClicked: win.back() }
            Image { visible: !win.deep; source: "image://pictures/app/36"; sourceSize: Qt.size(36, 36); width: 18; height: 18; anchors.verticalCenter: parent.verticalCenter }
            Txt { text: !win.deep ? "VanishCam" : S.route === "effects" ? Theme.t("window.effects") : Theme.t("common.settings"); font.weight: Font.DemiBold; height: parent.height; Accessible.role: Accessible.Heading }
        }
        Row {
            anchors { right: parent.right; rightMargin: 144; verticalCenter: parent.verticalCenter }
            spacing: 8
            Rectangle {
                visible: win.deep && S.cameraName !== ""
                width: chip.implicitWidth + 20
                height: 28
                radius: 6
                color: S.gone ? Theme.plate : Theme.soft
                Row {
                    id: chip
                    anchors.centerIn: parent
                    spacing: 8
                    StateMark { closed: S.gone; color: S.gone ? Theme.plateInk : Theme.ink; anchors.verticalCenter: parent.verticalCenter }
                    Txt { text: S.gone ? Theme.t("common.youre_hidden") : S.moving ? Theme.t(S.hidden ? "window.still_visible" : "window.already_visible") : Theme.t("common.youre_visible"); size: 13; font.weight: Font.Medium; color: S.gone ? Theme.plateInk : Theme.ink }
                }
            }
            Key {
                visible: !win.deep && S.page === "main"
                kind: "quiet"
                sign: win.form === "full" ? "small" : "big"
                hint: win.form === "full" ? Theme.t("window.compact_view") : Theme.t("window.full_window")
                implicitHeight: 32
                implicitWidth: 40
                onClicked: SHELL.resize(win.form === "full")
            }
        }
    }

    Row {
        id: caption
        anchors.right: parent.right
        z: 6
        component Caption: T.AbstractButton {
            id: button
            property string name
            property int shape: 0
            width: 46
            height: 40
            hoverEnabled: true
            focusPolicy: Qt.NoFocus
            Accessible.name: name
            readonly property color ink: shape === 2 && hovered ? "#FFFFFF" : Theme.ink
            background: Rectangle { color: button.shape === 2 && button.hovered ? (button.down ? "#A33327" : "#B93A2C") : button.hovered ? Theme.soft : "transparent" }
            contentItem: Item {
                Rectangle { visible: button.shape === 0; anchors.centerIn: parent; width: 10; height: 1; color: button.ink }
                Rectangle { visible: button.shape === 1; anchors.centerIn: parent; width: 10; height: 10; radius: 1.5; color: "transparent"; border { width: 1; color: button.ink }
                    Rectangle { visible: win.visibility === Window.Maximized; x: 2; y: -2; width: 10; height: 10; z: -1; radius: 1.5; color: "transparent"; border { width: 1; color: button.ink } } }
                Icon { visible: button.shape === 2; anchors.centerIn: parent; name: "no"; size: 16; stroke: 1.1; color: button.ink }
            }
        }
        Caption { name: Theme.t("window.minimise"); shape: 0; onClicked: win.showMinimized() }
        Caption { name: win.visibility === Window.Maximized ? Theme.t("window.restore") : Theme.t("window.maximise"); shape: 1; onClicked: win.visibility === Window.Maximized ? win.showNormal() : win.showMaximized() }
        Caption { name: Theme.t("common.close"); shape: 2; onClicked: win.close() }
    }

    Item {
        id: area
        anchors { fill: parent; topMargin: 40 }

        Loader {
            anchors.fill: parent
            focus: true
            source: win.trouble ? "ProblemPage.qml" : S.page !== "main" ? "RunPage.qml"
                : S.route === "effects" ? "EffectsPage.qml" : S.route.startsWith("settings") ? "SettingsPage.qml" : "MainPage.qml"
        }
    }

    // A notice lives in the title bar and covers nothing. A narrow window has room for it only at the bottom.
    Rectangle {
        id: news
        readonly property string text: S.editorNote || S.notice
        readonly property bool inBar: win.width >= 860
        readonly property real room: win.width - 2 * (win.deep ? 330 : 210)
        visible: text !== ""
        z: 20
        x: Math.round((win.width - width) / 2)
        y: inBar ? Math.round((40 - height) / 2) : win.height - height - 16
        width: Math.min(note.implicitWidth + 28, inBar ? room : win.width - 40)
        height: note.height + (!inBar ? 22 : note.lineCount > 1 ? 4 : 12)
        radius: inBar ? 6 : 8
        color: inBar ? Theme.soft : Theme.menu
        border { width: inBar ? 0 : 1; color: Theme.edge }
        Txt { id: note; anchors.centerIn: parent; width: news.width - 28; elide: Text.ElideRight; maximumLineCount: news.inBar ? 2 : 3; wrapMode: Text.Wrap; size: news.inBar ? 13 : 14; lineHeight: news.inBar ? 17 : 20; text: news.text; horizontalAlignment: Text.AlignHCenter; Accessible.role: Accessible.AlertMessage; Accessible.name: text }
        HoverHandler { id: over }
        property bool hovered: over.hovered
        property bool visualFocus: false
        Hint { of: news; text: note.truncated ? news.text : "" }
    }

    Sheet {
        id: leave
        property string route
        title: Theme.t("common.changes_are_not_saved")
        text: Theme.t("window.if_you_leave_now_they")
        yes: Theme.t("common.discard_changes")
        no: Theme.t("common.stay")
        risky: true
        onAccepted: { S.route.startsWith("settings") ? look.revert() : fx.revert(); app.go(route) }
    }

    Shortcut { sequence: "Esc"; enabled: win.deep; onActivated: win.back() }
    Shortcut { sequence: "Esc"; enabled: S.page === "count"; onActivated: app.cancelCapture() }
    Shortcut { sequence: "Ctrl+,"; enabled: S.page === "main"; onActivated: win.go("settings") }
    Shortcut { sequence: "Ctrl+E"; enabled: S.page === "main"; onActivated: win.go("effects") }
}
