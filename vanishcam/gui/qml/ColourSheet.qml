import QtQuick

// Picking a colour: a square of saturation and brightness, a strip of hues and the code.
Sheet {
    id: sheet
    property color colour: "white"
    property real hue: 0
    property real sat: 0
    property real light: 1
    readonly property color chosen: Qt.hsva(hue, sat, light, 1)
    signal picked(string value)

    function take(value) {
        hue = value.hsvHue < 0 ? hue : value.hsvHue          // greys have no hue: keep the one on the strip
        sat = value.hsvSaturation
        light = value.hsvValue
        code.text = value.toString().toUpperCase()
    }
    function move(s, v) { sat = Math.max(0, Math.min(1, s)); light = Math.max(0, Math.min(1, v)); code.text = chosen.toString().toUpperCase() }

    yes: Theme.t("common.choose")
    onAboutToShow: take(colour)
    onAccepted: picked(chosen.toString())

    Rectangle {
        id: square
        width: parent.width
        height: 190
        radius: 8
        color: Qt.hsva(sheet.hue, 1, 1, 1)
        activeFocusOnTab: true
        Accessible.role: Accessible.Slider
        Accessible.name: Theme.t("colour.saturation_and_brightness")
        Keys.onPressed: event => {
            const step = event.modifiers & Qt.ShiftModifier ? 0.1 : 0.02
            const dx = event.key === Qt.Key_Right ? step : event.key === Qt.Key_Left ? -step : 0
            const dy = event.key === Qt.Key_Up ? step : event.key === Qt.Key_Down ? -step : 0
            if (dx || dy) { sheet.move(sheet.sat + dx, sheet.light + dy); event.accepted = true }
        }
        Rectangle { anchors.fill: parent; radius: 8; gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: "#FFFFFFFF" } GradientStop { position: 1; color: "#00FFFFFF" } } }
        Rectangle { anchors.fill: parent; radius: 8; gradient: Gradient { GradientStop { position: 0; color: "#00000000" } GradientStop { position: 1; color: "#FF000000" } } }
        Rectangle {
            x: sheet.sat * parent.width - 9
            y: (1 - sheet.light) * parent.height - 9
            width: 18
            height: 18
            radius: 9
            color: sheet.chosen
            border { width: 2; color: "white" }
            Rectangle { anchors { fill: parent; margins: -1 } radius: 10; color: "transparent"; border { width: 1; color: "#99000000" } }
        }
        MouseArea {
            anchors.fill: parent
            preventStealing: true
            cursorShape: Qt.CrossCursor
            onPressed: mouse => { square.forceActiveFocus(); sheet.move(mouse.x / width, 1 - mouse.y / height) }
            onPositionChanged: mouse => sheet.move(mouse.x / width, 1 - mouse.y / height)
        }
        Rectangle { visible: square.activeFocus; anchors { fill: parent; margins: -4 } radius: 12; color: "transparent"; border { width: 2; color: Theme.ink } }
    }
    Slide {
        id: strip
        width: parent.width
        to: 0.999
        stepSize: 0.001
        value: sheet.hue
        name: Theme.t("colour.hue")
        onPicked: value => { sheet.hue = value; code.text = sheet.chosen.toString().toUpperCase() }
        background: Rectangle {
            y: 8
            width: strip.width
            height: 12
            radius: 6
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#FF0000" }
                GradientStop { position: 0.167; color: "#FFFF00" }
                GradientStop { position: 0.333; color: "#00FF00" }
                GradientStop { position: 0.5; color: "#00FFFF" }
                GradientStop { position: 0.667; color: "#0000FF" }
                GradientStop { position: 0.833; color: "#FF00FF" }
                GradientStop { position: 1; color: "#FF0000" }
            }
        }
    }
    Row {
        spacing: 10
        Rectangle { width: 40; height: 40; radius: 8; color: sheet.chosen; border { width: 1; color: Theme.edge } }
        Field {
            id: code
            width: 130
            maximumLength: 7
            name: Theme.t("colour.code")
            validator: RegularExpressionValidator { regularExpression: /#?[0-9A-Fa-f]{0,6}/ }
            onTextEdited: if (/^#?[0-9A-Fa-f]{6}$/.test(text)) {
                const value = Qt.color("#" + text.replace("#", ""))
                sheet.hue = value.hsvHue < 0 ? sheet.hue : value.hsvHue
                sheet.sat = value.hsvSaturation
                sheet.light = value.hsvValue
            }
            onAccepted: sheet.done()
        }
    }
}
