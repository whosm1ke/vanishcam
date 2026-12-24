import QtQuick

// The first run, capturing the room and the countdown. S.page sets the step.
Duo {
    id: run
    readonly property string step: S.page
    readonly property int number: step === "camera" ? 1 : step === "output" ? 2 : 3
    readonly property bool counting: step === "count"
    readonly property bool another: step === "camera" && S.setupDone       // not the first run: only the camera changes

    // Not in a box: people took the box for a list and clicked it.
    component Name: Row { spacing: 10; Icon { anchors.verticalCenter: parent.verticalCenter; name: "camera"; size: 22; color: Theme.brass } Txt { text: "OBS Virtual Camera"; size: 18; lineHeight: 28; font.weight: Font.DemiBold } }

    stage: [
        Pane {
            width: run.wide
            height: run.tall
            source: run.step === "doubt" ? "doubt" : run.step === "start" ? "" : run.step === "done" ? "call" : "camera"
            empty: run.step === "start" ? S.progressText : Theme.t("common.waiting_for_the_camera_picture")
            Rectangle {
                visible: run.counting
                width: Math.round(parent.width / 2)
                height: parent.height
                color: Theme.plate
                radius: 10
                Rectangle { anchors { right: parent.right; top: parent.top; bottom: parent.bottom } width: 12; color: parent.color }
                Column {
                    anchors.centerIn: parent
                    width: parent.width - 24
                    Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; visible: S.countLeft > 0; text: S.countLeft; size: run.tall * 0.68; lineHeight: size * 0.96; color: Theme.plateInk; font { weight: Font.DemiBold; letterSpacing: -6 } }
                    Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; size: Math.max(18, run.tall * 0.064); color: Theme.plateInk; font.weight: Font.DemiBold
                        text: S.countLeft > 0 || S.person ? Theme.t("setup.step_out_of_frame") : Theme.t("setup.capturing_the_room") }
                }
            }
        },
        Shutter {
            width: run.wide
            form: run.narrow ? "compact" : "full"
            still: run.step !== "done"
            locked: !run.counting && run.step !== "done"
            openTitle: run.counting ? "" : run.step === "done" ? Theme.t("common.youre_visible") : run.step === "start" ? Theme.t("setup.getting_ready") : S.cameraLive ? Theme.t("setup.the_camera_works") : Theme.t("setup.waiting_for_the_camera")
            openNote: run.counting ? "" : run.step === "done" || run.another ? sees : run.step === "output" && S.output === "ok" ? Theme.t("setup.frames_go_to_the_virtual") : S.cameraName
            share: run.counting ? S.countShare || 0 : S.share
            plateTitle: run.counting ? (S.countLeft > 0 ? Theme.t("setup.s_left", { n: S.countLeft }) : S.person ? Theme.t("setup.waiting_for_you_to_leave") : Theme.t("setup.capturing")) : ""
            plateNote: S.person ? Theme.t("setup.someone_is_in_frame_now") : Theme.t("setup.the_frame_is_empty")
            lockNote: run.step === "start" ? "" : run.step === "doubt" || run.another && S.locked ? Theme.t("shutter.first_capture_the_room") : run.another ? Theme.t("setup.first_finish_with_the_camera") : Theme.t("setup.works_after_step_3")
            onUsed: if (run.step === "done") app.toggle()
        }]

    words: [
        Item {
            visible: ["camera", "output", "room", "done"].indexOf(run.step) >= 0 && !run.another
            width: parent.width
            height: 20
            Txt { text: Theme.t("setup.step_of_3", { n: run.number }); color: Theme.ink2 }
            Row { anchors { right: parent.right; verticalCenter: parent.verticalCenter } spacing: 5; Repeater { model: 3; Rectangle { required property int index; width: 26; height: 5; radius: 2.5; color: index < run.number ? Theme.brass : Theme.edge } } }
        },
        Txt {
            width: parent.width
            size: 26
            lineHeight: 32
            font { weight: Font.DemiBold; letterSpacing: -0.5 }
            wrapMode: Text.Wrap
            Accessible.role: Accessible.Heading
            text: ({ start: Theme.t("setup.getting_the_app_ready"), camera: Theme.t("setup.choose_your_camera"), output: S.output === "ok" ? Theme.t("common.the_virtual_camera_is_ready") : Theme.t("setup.checking_the_virtual_camera"),
                room: Theme.t("setup.lets_capture_the_empty_room"), count: Theme.t("setup.please_step_out"), doubt: Theme.t("setup.someone_seems_to_be_in"), done: S.gone ? Theme.t("common.youre_hidden") : Theme.t("setup.try_to_vanish") })[run.step] || ""
        },
        Txt {
            visible: text !== ""
            width: parent.width
            size: 15
            lineHeight: 23
            color: Theme.ink2
            wrapMode: Text.Wrap
            text: ({ camera: !run.another ? Theme.t("setup.what_the_app_does") + " " + Theme.t("setup.everything_is_processed_on_this") : S.locked ? Theme.t("setup.another_camera_needs_a_picture") : "",
                done: S.gone ? Theme.t("setup.this_is_what_the_call_sees") : Theme.t("setup.show_two_fingers_or_click"),
                room: Theme.t("setup.when_you_vanish_this_is"), count: Theme.t("setup.come_back_when_you_hear"),
                doubt: Theme.t("setup.this_picture_should_show_an") })[run.step] || ""
        },
        Column {
            visible: run.step === "start"
            width: parent.width
            spacing: 12
            Rectangle { width: parent.width; height: 6; radius: 3; color: Theme.recess; Rectangle { width: parent.width * Math.max(0.03, S.progress); height: 6; radius: 3; color: Theme.plate; Behavior on width { NumberAnimation { duration: Theme.grow } } } }
        },
        Column {
            visible: run.step === "camera"
            width: parent.width
            spacing: 10
            Repeater {
                model: S.cameras
                CameraRow { required property var modelData; required property int index; width: parent.width; name: modelData.name; on: modelData.on; onPicked: app.useCamera(index) }
            }
            Key { kind: "quiet"; pad: 0; text: Theme.t("setup.refresh_the_list"); onClicked: app.findCameras() }
            Txt { visible: !run.another; topPadding: 6; text: Theme.t("look_page.language"); color: Theme.ink2 }
            Segments { visible: !run.another; choices: [{ value: "en", label: "pref.language.en" }, { value: "uk", label: "pref.language.uk" }]; current: S.language; onPicked: value => app.setPref("language", value) }
        },
        Column {
            visible: run.step === "output"
            width: parent.width
            spacing: 14
            Check { width: parent.width; state_: S.output === "none" ? "no" : S.output === "wait" ? "wait" : "ok"; text: Theme.t("setup.obs_virtual_camera_is_installed") }
            Check { width: parent.width; state_: S.output === "busy" ? "no" : S.output === "ok" ? "ok" : "wait"; text: Theme.t("setup.no_other_app_is_using") }
            Check { width: parent.width; state_: S.output === "ok" && S.cameraLive ? "ok" : "wait"; text: Theme.t("common.frames_are_coming_in"); note: S.system_size.replace("x", "×") + ", " + S.system_fps + " " + Theme.t("setup.per_second") }
            Rectangle { width: parent.width; height: 1; color: Theme.line }
            Txt { width: parent.width; size: 15; lineHeight: 23; wrapMode: Text.Wrap; text: Theme.t("setup.in_zoom_meet_teams_or") }
            Name { }
        },
        Column {
            visible: run.step === "room"
            width: parent.width
            spacing: 10
            Repeater {
                model: [Theme.t("setup.place_the_camera_where_it"), Theme.t("setup.turn_on_the_light_you"), Theme.t("setup.click_the_button_and_step")]
                Row { required property string modelData; required property int index; width: parent.width; spacing: 8; Txt { text: (index + 1) + "."; size: 15; lineHeight: 22 } Txt { width: parent.width - 28; text: modelData; size: 15; lineHeight: 22; wrapMode: Text.Wrap } }
            }
            Item {
                width: parent.width
                height: 44
                Txt { height: parent.height; text: Theme.t("setup.time_to_step_out") }
                Pick { anchors { right: parent.right; verticalCenter: parent.verticalCenter } width: 136; name: Theme.t("setup.time_to_step_out"); raw: true
                    choices: [3, 5, 10, 20, 30].concat([3, 5, 10, 20, 30].indexOf(S.system_countdown) < 0 ? [S.system_countdown] : []).sort((a, b) => a - b).map(n => ({ value: n, label: n + " " + Theme.t("common.seconds") }))
                    current: S.system_countdown; onPicked: value => cfg.set("system.countdown", value) }
            }
        },
        Column {
            visible: run.counting
            width: parent.width
            spacing: 14
            Check { width: parent.width; state_: S.cameraLive ? "ok" : "wait"; text: Theme.t("setup.the_camera_sends_a_picture") }
            Check { width: parent.width; state_: S.person ? "wait" : "ok"; text: S.person ? Theme.t("setup.waiting_for_the_frame_to") : Theme.t("setup.frame_check_empty"); note: S.person ? Theme.t("setup.a_person_is_visible_now") : "" }
            Txt { visible: S.everyStart; width: parent.width; size: 13; color: Theme.ink2; wrapMode: Text.Wrap; text: Theme.t("setup.why_at_every_start") }
        },
        Column {
            visible: run.step === "done"
            width: parent.width
            spacing: 14
            Rectangle { width: parent.width; height: 1; color: Theme.line }
            Txt { width: parent.width; size: 15; lineHeight: 23; wrapMode: Text.Wrap; text: Theme.t("setup.in_zoom_meet_teams_or") }
            Name { }
        }]

    foot: [
        Key { visible: run.step === "camera" && !run.another; width: parent.width; implicitHeight: 48; kind: "plate"; enabled: S.cameraLive; text: Theme.t("setup.next"); onClicked: app.page("output") },
        Key { visible: run.another && S.locked; width: parent.width; implicitHeight: 48; kind: "plate"; enabled: S.cameraLive; text: Theme.t("common.capture_the_room"); onClicked: app.capture() },
        Key { visible: run.another; width: parent.width; implicitHeight: S.locked ? 44 : 48; kind: S.locked ? "key" : "plate"; text: S.locked ? Theme.t("common.back") : Theme.t("setup.done"); onClicked: app.page("main") },
        Key { visible: run.step === "output"; width: parent.width; implicitHeight: 48; kind: "plate"; enabled: S.output === "ok"; text: Theme.t("setup.next"); onClicked: app.page("room") },
        Key { visible: run.step === "output"; width: parent.width; text: Theme.t("common.back"); onClicked: app.page("camera") },
        Key { visible: run.step === "room"; width: parent.width; implicitHeight: 48; kind: "plate"; enabled: S.cameraLive; text: Theme.t("setup.start_the_countdown"); onClicked: app.capture() },
        Key { visible: run.step === "room"; width: parent.width; text: Theme.t("common.back"); onClicked: app.page("output") },
        Key { visible: run.counting; width: parent.width; implicitHeight: 48; text: Theme.t("common.cancel") + "  (Esc)"; onClicked: app.cancelCapture() },
        Key { visible: run.step === "doubt"; width: parent.width; implicitHeight: 48; kind: "plate"; text: Theme.t("setup.capture_again"); onClicked: app.answerDoubt(false) },
        Key { visible: run.step === "doubt"; width: parent.width; text: Theme.t("setup.nobody_is_here_keep_it"); onClicked: app.answerDoubt(true) },
        Key { visible: run.step === "done"; width: parent.width; implicitHeight: 48; kind: "plate"; text: Theme.t("setup.done"); onClicked: app.page("main") },
        Key { visible: run.step === "done"; width: parent.width; text: Theme.t("setup.capture_again"); onClicked: app.capture() }]
}
