pragma Singleton
import QtQuick

// Design tokens of the "Shutter": colours of both themes, radii, motion. Other files have no colours of their own.
QtObject {
    readonly property bool dark: S.dark
    readonly property string font: "Geologica"

    readonly property color body: dark ? "#1B211E" : "#DCE0D9"
    readonly property color key: dark ? "#2F3933" : "#EEF0EB"
    readonly property color recess: dark ? "#0F1311" : "#BEC5BB"
    readonly property color soft: dark ? "#141917" : "#D0D6CD"
    readonly property color line: dark ? "#333D37" : "#C0C7BD"
    readonly property color edge: dark ? "#0C100E" : "#A9B1A6"
    readonly property color slit: dark ? "#839188" : "#7C867A"
    readonly property color ink: dark ? "#E9EDE6" : "#1B2620"
    readonly property color ink2: dark ? "#A8B4AB" : "#47554C"
    readonly property color inkRecess: dark ? "#A8B4AB" : "#37443C"
    readonly property color plate: dark ? "#4A7460" : "#22392E"
    readonly property color plateHigh: dark ? "#6E9581" : "#3F5A4C"
    readonly property color plateLow: dark ? "#243B30" : "#101C16"
    readonly property color rib: dark ? "#8FB3A1" : "#5F7A6B"
    readonly property color plateInk: dark ? "#F4F7F2" : "#EEF1EC"
    readonly property color brass: dark ? "#D9A441" : "#8A5E0C"
    readonly property color rim: dark ? "#B98D45" : "#9A7433"
    readonly property color err: dark ? "#F2A08C" : "#8E2A1A"
    readonly property color errBack: dark ? "#3A2622" : "#EFDCD3"
    readonly property color menu: dark ? "#262C29" : "#F4F5F3"
    readonly property color shade: dark ? "#99000000" : "#471B2620"      // the shadow inside the slot
    readonly property color cast: dark ? "#8C000000" : "#6B1B2620"       // the shadow of the plate
    readonly property color video: "#0F1613"

    readonly property int press: S.reduced ? 0 : 83
    readonly property int turn: S.reduced ? 0 : 167
    readonly property int grow: S.reduced ? 0 : 250

    function hover(color) { return Qt.lighter(color, dark ? 1.22 : 1.03) }

    // The same as Translator in i18n.py: a text by its key in the chosen language, or in English when it is missing.
    readonly property var texts: TEXTS
    function form(lang, n) {
        if (n !== Math.floor(n)) return "other"
        if (lang !== "uk") return n === 1 ? "one" : "other"
        const ten = n % 10, hundred = n % 100
        return ten === 1 && hundred !== 11 ? "one" : ten >= 2 && ten <= 4 && !(hundred >= 12 && hundred <= 14) ? "few" : "many"
    }
    function t(key, values) {
        if (!key) return ""
        const given = values || {}
        for (const lang of [S.language, "en"]) {
            let text = texts[lang][key]
            if (text && typeof text === "object") text = text[form(lang, given.n || 0)] || text.other
            if (text) return text.replace(/\{(\w+)\}/g, (all, name) => given[name] === undefined ? all : given[name])
        }
        return key
    }
}
