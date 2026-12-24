import QtQuick
import QtQuick.Templates as T

// The knob of the main effect. The last mark: "A different one each time".
T.Dial {
    id: knob
    readonly property int count: S.fxList.length + 1
    readonly property real spread: Math.max(42, Math.min(42 * (count - 1), 270))
    from: 0
    to: Math.max(count - 1, 1)
    stepSize: 1
    snapMode: T.Dial.SnapAlways
    startAngle: -spread / 2
    endAngle: spread / 2
    value: S.fxMain
    implicitWidth: 116
    implicitHeight: 116
    hoverEnabled: true
    wheelEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.name: Theme.t("main.effect") + ": " + S.effectName
    onMoved: if (Math.round(value) !== S.fxMain) fx.makeMainAt(Math.round(value))
    background: Item {
        Repeater {
            model: knob.count
            Item {
                required property int index
                anchors.fill: parent
                rotation: knob.startAngle + knob.spread * index / Math.max(knob.count - 1, 1)
                Rectangle { x: parent.width / 2 - 1; y: parent.height * 0.05; width: 2; height: parent.height * 0.055; radius: 1; color: Theme.ink2 }
            }
        }
        Rectangle { anchors.centerIn: parent; anchors.verticalCenterOffset: 2.5; width: parent.width * 0.7; height: width; radius: width / 2; color: Theme.edge }
        Rectangle { id: cap; anchors.centerIn: parent; width: parent.width * 0.7; height: width; radius: width / 2; color: knob.hovered ? Theme.hover(Theme.key) : Theme.key }
        Rectangle { anchors.centerIn: parent; width: parent.width * 0.56; height: width; radius: width / 2; color: Theme.soft; border { width: 1; color: Theme.line } }
        Rectangle { anchors.centerIn: parent; visible: knob.visualFocus; width: parent.width * 0.78; height: width; radius: width / 2; color: "transparent"; border { width: 2; color: Theme.ink } }
    }
    handle: Item {
        width: knob.width
        height: knob.height
        rotation: knob.startAngle + knob.spread * S.fxMain / Math.max(knob.count - 1, 1)
        Behavior on rotation { NumberAnimation { duration: Theme.turn; easing.type: Easing.OutCubic } }
        Rectangle { x: parent.width / 2 - 2.5; y: parent.height * 0.18; width: 5; height: parent.height * 0.15; radius: 2.5; color: Theme.brass }
    }
}
