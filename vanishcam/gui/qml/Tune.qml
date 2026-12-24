import QtQuick

// A line with a slider: the name, the slider, the number.
Item {
    id: tune
    property var slider: ({ low: 0, high: 1, step: 0.01, label: "" })
    property real value: 0
    signal picked(real value)
    readonly property int digits: slider.step >= 1 ? 0 : slider.step >= 0.1 ? 1 : slider.step >= 0.01 ? 2 : 3
    readonly property string shown: value.toFixed(digits).replace(".", S.language === "en" ? "." : ",")
    implicitHeight: Math.max(38, label.implicitHeight + 8)
    Txt { id: label; width: parent.width * 0.4; anchors.verticalCenter: parent.verticalCenter; text: Theme.t(tune.slider.label); wrapMode: Text.Wrap }
    Slide {
        x: parent.width * 0.4 + 14
        width: parent.width - x - 66
        anchors.verticalCenter: parent.verticalCenter
        from: tune.slider.low
        to: tune.slider.high
        stepSize: tune.slider.step
        value: tune.value
        name: label.text
        onPicked: value => tune.picked(value)
    }
    Txt { anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: tune.shown }
}
