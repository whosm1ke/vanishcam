import QtQuick

// An error: what happened, what to do, what has been checked.
Duo {
    id: page
    readonly property string kind: S.problem
    readonly property bool model: kind === "model" || kind === "model_broken"
    readonly property bool camera: kind.startsWith("camera")
    readonly property var steps: ({
        camera_busy: ["problem.in_zoom_teams_discord_or", "problem.close_the_windows_camera_app", "problem.check_that_the_cameras_own"],
        camera_none: ["problem.plug_in_a_usb_webcam", "problem.allow_desktop_apps_to_use"],
        output_none: ["problem.install_obs_studio_from_its", "problem.open_obs_once_click_start", "problem.close_obs_and_come_back"],
        output_busy: ["problem.if_obs_is_open_click", "problem.check_that_a_second_copy"],
        model: ["problem.check_your_internet_vpn_or", "problem.or_download_the_file_in"],
        model_broken: ["problem.delete_everything_in_the_models", "problem.if_that_does_not_help"] })[kind] || []

    stage: [
        Rectangle {
            width: page.wide
            height: Math.max(page.tall, body.height + 64)
            radius: 10
            color: Theme.soft
            border { width: 1; color: Theme.line }
            Lens { visible: page.camera && !page.narrow; x: 40; y: 36; size: 120; crossed: true }
            Rectangle { visible: !page.camera && !page.narrow; x: 40; y: 36; width: 120; height: 120; radius: 16; color: Theme.recess; Icon { anchors.centerIn: parent; size: 60; stroke: 1.2; color: Theme.ink2; name: page.model ? "download" : "camera" } }
            Column {
                id: body
                x: page.narrow ? 24 : 196
                y: page.narrow ? 24 : 34
                width: parent.width - x - 32
                spacing: 14
                Txt { width: parent.width; size: 28; font { weight: Font.DemiBold; letterSpacing: -0.5 } wrapMode: Text.Wrap; Accessible.role: Accessible.Heading
                    text: Theme.t(({ camera_busy: "problem.another_app_seems_to_be", camera_none: "problem.no_camera_found", output_none: "problem.one_more_app_is_needed", output_busy: "problem.the_virtual_camera_is_busy", model: "problem.the_model_did_not_download", model_broken: "problem.the_app_could_not_start" })[page.kind] || "") }
                Txt { width: parent.width; size: 15; lineHeight: 23; color: Theme.ink2; wrapMode: Text.Wrap
                    text: page.model ? S.detail : page.kind === "camera_busy" ? Theme.t("problem.camera_is_connected_but_it", { name: S.cameraName })
                        : Theme.t(({ camera_none: "problem.windows_reports_no_physical_webcam", output_none: "problem.video_reaches_the_call_through", output_busy: "problem.obs_virtual_camera_is_installed" })[page.kind] || "") }
                Repeater {
                    model: page.steps
                    Row {
                        required property string modelData
                        required property int index
                        width: parent.width
                        spacing: 8
                        Txt { text: (index + 1) + "."; size: 15; lineHeight: 23 }
                        Column {
                            width: parent.width - 28
                            spacing: 8
                            Txt { width: parent.width; size: 15; lineHeight: 23; wrapMode: Text.Wrap; text: Theme.t(modelData) }
                            Row {
                                visible: page.kind === "output_none" && index === 0
                                width: parent.width
                                spacing: 8
                                Rectangle { width: parent.width - 128; height: 40; radius: 8; color: Theme.recess; Text { x: 14; height: 40; width: parent.width - 20; elide: Text.ElideRight; verticalAlignment: Text.AlignVCenter; text: "winget install OBSProject.OBSStudio"; color: Theme.ink; font { family: "Consolas"; pixelSize: 13 } } }
                                Key { width: 120; implicitHeight: 40; pad: 8; text: Theme.t("problem.copy"); onClicked: app.copy("winget") }
                            }
                        }
                    }
                }
                Check { visible: page.kind === "output_none"; width: parent.width; state_: "wait"; text: Theme.t("problem.the_app_goes_on_by_itself") }
                Flow {
                    width: parent.width
                    spacing: 8
                    topPadding: 6
                    Key { visible: page.kind === "output_none"; kind: "plate"; implicitHeight: 48; text: Theme.t("problem.open_obsproject_com"); onClicked: app.open("obs") }
                    Key { visible: page.kind !== "output_none"; kind: "plate"; implicitHeight: 48; text: page.kind === "model" ? Theme.t("problem.download_again") : Theme.t("problem.try_again"); onClicked: app.retry() }
                    Key { visible: page.kind === "camera_busy"; implicitHeight: 48; text: Theme.t("problem.pick_another_camera"); onClicked: app.page("camera") }
                    Key { visible: page.model; implicitHeight: 48; text: Theme.t("problem.open_the_models_folder"); onClicked: app.open("models") }
                    Key { visible: page.kind === "model"; kind: "quiet"; implicitHeight: 48; text: Theme.t("problem.file_address"); onClicked: app.copy("models") }
                    Key { visible: page.camera; kind: "quiet"; implicitHeight: 48; text: Theme.t("problem.camera_access_in_windows"); onClicked: app.open("privacy") }
                }
            }
        },
        Shutter {
            width: page.wide
            form: page.narrow ? "compact" : "full"
            still: true
            locked: true
            crossed: page.kind !== "model" && page.kind !== "model_broken"
            openTitle: page.camera ? Theme.t("problem.no_picture") : page.model ? Theme.t("problem.not_running_yet") : page.kind === "output_none" ? Theme.t("problem.one_step_left") : Theme.t("problem.no_video_in_the_call")
            openNote: page.camera ? Theme.t("problem.the_call_sees_a_dark") : page.model ? Theme.t("problem.waiting_for_the_model") : page.kind === "output_none" ? Theme.t("problem.the_call_cannot_see_you_yet") : Theme.t("problem.there_is_nowhere_to_send")
            lockNote: page.camera ? Theme.t("problem.waiting_for_the_camera") : page.model ? Theme.t("problem.waiting_for_the_model") : page.kind === "output_none" ? Theme.t("problem.first_install_obs_studio") : Theme.t("problem.waiting_until_it_is_free")
        }]
    words: [
        Txt { text: Theme.t("problem.what_was_checked"); font.weight: Font.DemiBold; Accessible.role: Accessible.Heading },
        Check { width: parent.width; state_: page.model ? "no" : "ok"; text: page.model ? Theme.t("problem.models_are_not_ready") : Theme.t("problem.models_are_ready") },
        Check { visible: !page.model; width: parent.width; state_: page.kind === "camera_none" ? "no" : "ok"; text: page.kind === "camera_none" ? Theme.t("problem.camera_not_found") : Theme.t("problem.camera_connected"); note: S.cameraName },
        Check { visible: !page.model && page.kind !== "camera_none"; width: parent.width; state_: S.cameraLive ? "ok" : "no"; text: S.cameraLive ? Theme.t("common.frames_are_coming_in") : Theme.t("problem.no_frames_are_coming_in") },
        Check { visible: !page.model && S.output !== "wait"; width: parent.width; state_: S.output === "ok" ? "ok" : "no"; text: S.output === "ok" ? Theme.t("common.the_virtual_camera_is_ready") : S.output === "none" ? Theme.t("problem.obs_virtual_camera_not_found") : Theme.t("problem.the_virtual_camera_is_busy") }]
    foot: [Key { width: parent.width; text: Theme.t("problem.open_the_log"); onClicked: app.open("log") }]
}
