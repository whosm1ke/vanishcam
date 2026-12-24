import QtQuick

// Choosing and editing an effect. Only the owner sees the test.
Item {
    id: page
    readonly property bool narrow: width < 860
    readonly property bool low: height < 460     // scale of 200%: the tiles go next to the video, in one column below
    readonly property real leftWide: narrow ? width - 32 : low ? (width - 64) * 0.5 : Math.min((width - 64) * 0.557, (height - 74) * 1.1)
    readonly property var groups: S.fxGroups
    readonly property var main: ["seconds", "wave", "roughness", "glow", "scorch"]
    property bool more: false
    function all() { return [].concat(...groups.map(g => g.sliders)) }
    function rest() { return groups.reduce((n, g) => n + g.sliders.length, 0) - main.length + 2 }
    Component.onCompleted: fx.opened()

    Flickable {
        id: scroll
        anchors.fill: parent
        contentHeight: page.narrow ? left.height + right.height + 48 : height
        interactive: page.narrow
        boundsBehavior: Flickable.StopAtBounds
        clip: true

        Column {
            id: left
            x: 16
            width: page.leftWide
            spacing: 8
            Pane {
                width: page.low && !page.narrow ? Math.min(parent.width, (page.height - 150) * 16 / 9) : parent.width
                height: Math.round(width * 9 / 16)
                source: "preview"
                showHands: false
                empty: S.previewProblem || Theme.t("common.preparing_the_test")
                headline: S.previewProblem
                Rectangle {
                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 12 }
                    height: 48
                    radius: 10
                    color: Theme.body
                    visible: S.previewProblem === ""
                    Key { x: 6; anchors.verticalCenter: parent.verticalCenter; implicitWidth: 40; implicitHeight: 34; sign: S.fxHeld ? "play" : "stop"; hint: S.fxHeld ? Theme.t("effects.play_in_a_loop") : Theme.t("effects.pause"); onClicked: S.fxHeld ? fx.play() : fx.hold(S.fxShare) }
                    Slide { x: 58; width: parent.width - 58 - (parent.width > 320 ? 110 : 14); anchors.verticalCenter: parent.verticalCenter; from: 0; to: 1; stepSize: 0.02; value: S.fxShare; name: Theme.t("effects.effect_progress"); onPicked: value => fx.hold(value) }
                    Txt { visible: parent.width > 320; anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } size: 13; text: S.fx.seconds === undefined ? "" : ((S.fxShare * S.fx.seconds).toFixed(1) + " " + Theme.t("effects.of") + " " + S.fx.seconds.toFixed(1) + " " + Theme.t("common.seconds")).replace(/\./g, S.language === "en" ? "." : ",") }
                }
            }
            Txt { visible: !page.low; width: parent.width; size: 13; color: Theme.ink2; elide: Text.ElideRight; text: Theme.t("effects.only_you_see_this_test") }
            GridView {
                id: tiles
                width: parent.width + 8
                height: page.narrow ? contentHeight : page.height - y - 14
                clip: true
                cellWidth: width / Math.max(2, Math.min(4, Math.floor(width / 104)))
                cellHeight: (cellWidth - 8) * 0.52 + 32
                boundsBehavior: Flickable.StopAtBounds
                model: S.fxList.length + 1
                interactive: !page.narrow
                delegate: Item {
                    id: tile
                    required property int index
                    readonly property var item: S.fxList[index] || null
                    readonly property bool on: item !== null ? item.id === S.fx.id : S.fx.fresh === true
                    width: tiles.cellWidth
                    height: tiles.cellHeight
                    Tap {
                        width: parent.width - 8
                        height: parent.height - 8
                        name: tile.item ? tile.item.name : Theme.t("effects.random_effect")
                        on: tile.on
                        onClicked: page.leaveFor(tile.item ? tile.item.id : "")
                        Rectangle {
                            id: frame
                            x: 3
                            y: 3
                            width: parent.width - 6
                            height: parent.height - 28
                            radius: 8
                            color: "transparent"
                            border { width: tile.item ? 0 : 1; color: Theme.slit }
                            Image { visible: tile.item !== null; anchors.fill: parent; fillMode: Image.PreserveAspectCrop; cache: false; source: tile.item ? "image://pictures/fx/" + tile.item.id + "?" + S.fxPictures : "" }
                            Icon { visible: tile.item === null; anchors.centerIn: parent; name: "plus"; size: 22 }
                            Rectangle { visible: tile.on; anchors { fill: parent; margins: -3 } radius: 9; color: "transparent"; border { width: 3; color: Theme.ink } }
                        }
                        Row {
                            y: parent.height - 21
                            x: 3
                            spacing: 8
                            Txt { width: Math.min(implicitWidth, tile.width - 44); elide: Text.ElideRight; size: 13; text: tile.item ? tile.item.name : Theme.t("effects.random"); font.weight: tile.on ? Font.DemiBold : Font.Normal }
                            Rectangle { visible: tile.item !== null && tile.item.main; anchors.verticalCenter: parent.verticalCenter; width: 18; height: 5; radius: 2.5; color: Theme.brass }
                        }
                    }
                }
            }
        }

        Item {
            id: right
            x: page.narrow ? 16 : left.x + left.width + 32
            y: page.narrow ? left.height + 24 : 0
            width: page.narrow ? left.width : parent.width - x - 16
            height: page.narrow ? knobs.contentHeight + 130 : page.height
            Column {
                id: top
                width: parent.width
                spacing: 6
                Txt { width: parent.width; size: 28; font { weight: Font.DemiBold; letterSpacing: -0.5 } elide: Text.ElideRight; text: S.fx.name || ""; Accessible.role: Accessible.Heading }
                Txt { width: parent.width; color: Theme.ink2; elide: Text.ElideRight; text: S.fx.fresh ? Theme.t("effects.a_random_mix") : S.fx.unsaved ? Theme.t("common.you_have_unsaved_changes") : S.fx.own ? Theme.t("effects.your_effect") : Theme.t("effects.built_in_your_changes_become") }
                Item { width: 1; height: 2 }
                Rectangle { width: parent.width; height: 1; color: Theme.line }
            }
            Flickable {
                id: knobs
                y: top.height + 4
                width: parent.width + 14
                height: page.narrow ? contentHeight : parent.height - y - 74
                contentHeight: body.height
                interactive: !page.narrow
                boundsBehavior: Flickable.StopAtBounds
                clip: true
                Column {
                    id: body
                    width: parent.width - 14
                    component Fx: Tune { width: body.width; value: S.fx[slider.key] || 0; onPicked: value => fx.set(slider.key, value) }
                    component Line: Item { property alias label: name.text; default property alias extra: holder.data; width: body.width; height: 44
                        Txt { id: name; height: parent.height } Row { id: holder; spacing: 8; anchors { right: parent.right; verticalCenter: parent.verticalCenter } } }
                    Repeater { model: page.all().filter(s => page.main.indexOf(s.key) >= 0); Fx { required property var modelData; slider: modelData } }
                    Line { label: Theme.t("effects.starts_from"); Pick { choices: S.fxFronts; current: S.fx.front; name: Theme.t("effects.starts_from"); onPicked: value => fx.set("front", value) } }
                    Repeater {
                        model: [["sound_vanish", "effects.vanishing_sound"], ["sound_appear", "effects.reappearing_sound"]]
                        Line {
                            required property var modelData
                            label: Theme.t(modelData[1])
                            Key { sign: "play"; hint: Theme.t("effects.listen_only_you_hear_it"); implicitWidth: 40; implicitHeight: 38; onClicked: fx.listen(modelData[0]) }
                            Pick { width: 188; name: parent.parent.label; raw: true
                                choices: S.fxSounds.map(s => ({ value: s.value, label: Theme.t(s.label) })).concat(S.fx[modelData[0] + "_file"] ? [{ value: S.fx[modelData[0]], label: S.fx[modelData[0] + "_file"] }] : [], [{ value: "+", label: Theme.t("effects.your_own_wav_file") }])
                                current: S.fx[modelData[0]]; onPicked: value => value === "+" ? page.askSound(modelData[0]) : fx.set(modelData[0], value) }
                        }
                    }
                    Line { label: Theme.t("effects.glow_colours")
                        Swatch { value: S.fx.glow1 || "white"; name: Theme.t("effects.first_colour"); onPicked: value => fx.set("glow1", value) }
                        Swatch { value: S.fx.glow2 || "white"; name: Theme.t("effects.second_colour"); onPicked: value => fx.set("glow2", value) } }
                    Key { x: -10; pad: 10; kind: "quiet"; implicitHeight: 40; text: page.more ? Theme.t("effects.hide_extra_settings") : Theme.t("effects.more_settings_body_particles_motion", { n: page.rest() }); onClicked: page.more = !page.more }
                    Loader {
                        active: page.more
                        visible: active
                        width: parent.width
                        sourceComponent: Column {
                            Repeater {
                                model: page.groups
                                Column {
                                    required property var modelData
                                    width: body.width
                                    Txt { height: 32; text: Theme.t(modelData.title); font.weight: Font.DemiBold }
                                    Line { visible: modelData.id === "particles"; label: Theme.t("effects.shape"); Pick { choices: S.fxShapes; current: S.fx.shape; name: Theme.t("effects.shape"); onPicked: value => fx.set("shape", value) } }
                                    Repeater { model: modelData.sliders.filter(s => page.main.indexOf(s.key) < 0); Fx { required property var modelData; slider: modelData } }
                                }
                            }
                            Key { x: -10; pad: 10; kind: "quiet"; text: Theme.t("effects.effects_folder"); onClicked: fx.folder() }
                        }
                    }
                }
            }
            Row {
                y: parent.height - 64
                width: parent.width
                spacing: 8
                // An untouched effect can only be chosen, a changed one only saved or put back: one main button at a time.
                Key { visible: S.fx.unsaved !== true && S.fx.main !== true; kind: "plate"; implicitHeight: 48; width: parent.width - (gone.visible ? gone.width + 8 : 0); text: Theme.t("effects.vanish_like_this"); onClicked: fx.make_main(S.fx.id) }
                Item { visible: S.fx.unsaved !== true && S.fx.main === true; height: 48; width: parent.width - (gone.visible ? gone.width + 8 : 0)
                    Row { anchors.centerIn: parent; spacing: 10; Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 18; height: 5; radius: 2.5; color: Theme.brass } Txt { height: 48; text: Theme.t("effects.you_vanish_like_this_now"); font.weight: Font.DemiBold } } }
                Key { visible: S.fx.unsaved === true; kind: "plate"; implicitHeight: 48; width: parent.width - reset.width - 8 - (gone.visible ? gone.width + 8 : 0); text: S.fx.own ? Theme.t("common.save") : Theme.t("effects.save_as_a_new_effect"); onClicked: S.fx.own ? page.keep("") : page.askName() }
                Key { id: reset; visible: S.fx.unsaved === true; implicitHeight: 48; text: S.fx.own ? Theme.t("effects.as_new") : Theme.t("common.reset_changes"); onClicked: S.fx.own ? page.askName() : fx.revert() }
                Key { id: gone; visible: S.fx.own === true; implicitHeight: 48; implicitWidth: 48; sign: "bin"; hint: Theme.t("effects.delete_effect"); onClicked: { bye.text = fx.removalNote(); bye.open() } }
            }
        }
    }

    property string soundFor
    function askSound(key) { soundFor = key; files.active = true; files.item.open() }
    function askName() { name.value = fx.newName(); name.open() }
    function keep(text) { const problem = fx.save(text); if (problem !== "") { name.value = S.fx.name; name.open(); name.problem = problem } }
    function pick(id) { if (id === "") fx.surprise(); else fx.choose(id) }
    // An empty id is a random effect. The next random one after a random one needs no question.
    function leaveFor(id) { if (S.fx.loose && id !== S.fx.id) { drop.id_ = id; drop.open() } else pick(id) }

    Loader { id: files; active: false; sourceComponent: SoundFile { onAccepted: fx.setSoundFile(page.soundFor, selectedFile) } }
    Sheet { id: name; ask: true; title: Theme.t("effects.effect_name"); check: text => fx.save(text) || "" }
    Sheet { id: bye; title: Theme.t("effects.delete_the_effect", { name: S.fx.name || "" }); yes: Theme.t("common.delete"); onAccepted: fx.remove() }
    Sheet { id: drop; property string id_; title: Theme.t("common.changes_are_not_saved"); text: Theme.t("effects.if_you_pick_another_effect"); yes: Theme.t("common.discard_changes"); no: Theme.t("common.stay"); risky: true; onAccepted: page.pick(id_) }
}
