import QtQuick
import QtQuick.Templates as T

Item {
    id: page
    // A narrow window has room for one thing at a time: first the list of sections, then the chosen section.
    readonly property bool stacked: width < 660
    readonly property bool searching: words.text.trim() !== ""
    readonly property string section: S.route.split(":")[1] || ""
    readonly property bool narrow: width < 720
    // The editors work only for the page named in the route, so the default page must be named too.
    function settle() { if (!stacked && section === "") app.go("settings:" + S.lastSection) }
    onStackedChanged: Qt.callLater(settle)           // not now: the route is what is creating this page
    Component.onCompleted: Qt.callLater(settle)
    readonly property var go: Window.window ? Window.window.go : (() => {})
    readonly property var working: ({ guard: S.guard_on, light: S.light_on, loop: S.copies, echo: S.echo_on })     // a brass mark means "on"
    readonly property var nav: [
        { title: "common.modes", items: [["guard", "section.guard"], ["light", "section.light"], ["loop", "section.loop"], ["echo", "section.echo"]] },
        { title: "settings.picture_and_sound", items: [["picture", "section.picture"], ["mask", "section.mask"], ["sound", "section.sound"]] },
        { title: "settings.control", items: [["gesture", "section.gesture"], ["hotkeys", "common.hotkeys"]] },
        { title: "settings.app", items: [["look", "common.look_and_startup"], ["system", "section.system"], ["sets", "common.presets"]] }]

    Flickable {
        id: menu
        x: 16
        visible: !page.stacked || page.section === "" || page.searching
        width: page.stacked ? parent.width - 32 : page.narrow ? 188 : 232
        height: page.stacked && page.searching ? 46 : parent.height
        contentHeight: column.height + 16
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        T.ScrollBar.vertical: Bar { id: menuBar }
        Column {
            id: column
            width: parent.width - (menuBar.visible ? 14 : 0)
            spacing: 1
            Field { id: words; width: parent.width; implicitHeight: 38; leftPadding: 38; clearable: true; placeholderText: Theme.t("settings.find_a_setting"); name: Theme.t("settings.search_settings"); Icon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: 15; stroke: 1.5; color: Theme.inkRecess } }
            Repeater {
                model: page.stacked && page.searching ? [] : page.nav
                Column {
                    required property var modelData
                    width: column.width
                    spacing: 1
                    Txt { height: 28; topPadding: 9; leftPadding: 12; size: 12; color: Theme.ink2; text: Theme.t(modelData.title) }
                    Repeater {
                        model: modelData.items
                        T.AbstractButton {
                            id: item
                            required property var modelData
                            readonly property bool on: page.section === modelData[0] && !page.searching
                            width: column.width
                            height: page.stacked ? 38 : 32
                            hoverEnabled: true
                            focusPolicy: Qt.StrongFocus
                            Accessible.role: Accessible.PageTab
                            Accessible.name: Theme.t(modelData[1])
                            Accessible.selected: on
                            Accessible.description: lamp.visible ? Theme.t("guard.on") : ""
                            Keys.onReturnPressed: click()
                            onClicked: { words.text = ""; page.go("settings:" + modelData[0]) }
                            background: Item {
                                Rectangle { anchors.fill: parent; radius: 7; color: item.on || item.hovered ? Theme.soft : "transparent"; border { width: item.on ? 1 : 0; color: Theme.edge } }
                                Focus { of: item; anchors.margins: -1; radius: 8 }
                            }
                            contentItem: Item {
                                Txt { x: 12; width: parent.width - (lamp.visible ? 40 : 18); height: parent.height; elide: Text.ElideRight; text: Theme.t(item.modelData[1]); font.weight: item.on ? Font.DemiBold : Font.Normal }
                                Rectangle { id: lamp; visible: page.working[item.modelData[0]] === true; anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } width: page.narrow ? 12 : 18; height: 5; radius: 2.5; color: Theme.brass }
                            }
                        }
                    }
                }
            }
        }
    }

    Flickable {
        id: scroll
        visible: !page.stacked || page.section !== "" || page.searching
        x: (page.stacked ? 16 : menu.x + menu.width + (page.narrow ? 16 : 32)) - 6     // 6 px more, or the focus ring is cut off
        y: page.stacked && page.searching ? 54 : 0
        width: parent.width - x - 8
        height: parent.height - y
        contentHeight: pane.y + pane.height + 24
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        T.ScrollBar.vertical: Bar { }
        Loader {
            id: pane
            x: 6
            y: 4
            width: scroll.width - 22
            source: page.searching ? "SearchPane.qml" : page.section === "" ? "" : ({ guard: "GuardPane.qml", light: "LightPane.qml", loop: "LoopPane.qml", gesture: "GesturesPane.qml", hotkeys: "HotkeysPane.qml", look: "LookPane.qml", sets: "SetsPane.qml" })[page.section] || "SectionPane.qml"
            onSourceChanged: scroll.contentY = 0
            Binding { target: pane.item; property: "words"; value: words.text.trim(); when: pane.status === Loader.Ready && pane.item.hasOwnProperty("words") }
            Binding { target: pane.item; property: "section"; value: page.section; when: pane.status === Loader.Ready && pane.item.hasOwnProperty("section") }
            Binding { target: pane.item; property: "scrolled"; value: scroll.contentY; when: pane.status === Loader.Ready && pane.item.hasOwnProperty("scrolled") }
        }
    }
}
