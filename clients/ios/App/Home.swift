import SwiftUI

/// Where the frames of a page stand, found from the size of the window and of its text alone. A standing phone has the
/// menu below; on a phone that lies it stands on the left, and what belongs to the wheel moves to the right of it.
struct Room: Equatable {
    /// From the top of the first frame to the foot of the menu, without the margins and without what the system keeps for itself.
    let size: CGSize
    var lying = false
    /// How much larger than usual text is, from 1 to 2.
    var scale: CGFloat = 1
    var roomy: Bool { Look.roomy(scale) }
    /// There the name of a page goes up together with its content.
    var low: Bool { size.height < 430 || roomy && size.height < 560 }

    /// The margins of the frames inside the safe area of the system.
    static func margins(_ safe: EdgeInsets, lying: Bool) -> EdgeInsets {
        #if os(macOS)
        return EdgeInsets(top: 10, leading: 10, bottom: 10, trailing: 10)
        #else
        return EdgeInsets(top: lying ? 12 : safe.top > 40 ? 2 : 6, leading: max(0, 12 - safe.leading), bottom: max(0, 10 - safe.bottom), trailing: max(0, 12 - safe.trailing))
        #endif
    }

    #if os(macOS)
    private static let air: CGFloat = 14, tail: CGFloat = 0
    /// How high the header of the simple mode is.
    static let crown: CGFloat = 72
    /// Where a header begins: the round buttons of the window stand before the lamps and before the way back.
    static let ahead: (lamps: CGFloat, easy: CGFloat, back: CGFloat) = (81, 87, 63)
    #else
    private static let air: CGFloat = 6, tail: CGFloat = 8
    static let crown: CGFloat = 62
    static let ahead: (lamps: CGFloat, easy: CGFloat, back: CGFloat) = (8, 12, 0)
    #endif
    static let menu: CGFloat = 56, gap: CGFloat = 8

    /// The wheel of a page: its largest side, the largest radius of its ring, and the air above it.
    struct Dial: Equatable { var side, radius, above: CGFloat }
    /// The main page with everything on it: the wheel, how high the map is, what is left below it, and whether everything fits.
    struct Full: Equatable { let dial: Dial, map: CGFloat, whole: Bool, below: CGFloat, fits: Bool }

    /// The height of a row of the readings.
    var tile: CGFloat { max(52, (12.5 + Look.size(10.5, scale) * 4 / 3 + 3 + Look.size(14, scale) * 9 / 7).rounded(.up)) }
    /// `open`: there is access, so the readings are shown.
    func full(open: Bool) -> Full {
        let world = ((size.width - 12) * 145 / 360).rounded(.up) + 12
        if roomy {
            let side = min(size.width - 20, 376)
            return Full(dial: Dial(side: side, radius: 0.3348 * side, above: -4), map: world, whole: true, below: Room.gap, fits: false)
        }
        let words = (Look.size(22, scale, large: 36) * 26 / 22 + Look.size(12, scale) * 1.5 * (open ? 1 : 2)).rounded(.up)
        let rest = size.height - 149 - words - (open ? 2 * tile + 10 : 0)
        if rest - world >= 236 {
            let side = min(max(236, min(size.width - 20, rest - 5 - max(98, ((rest - 5) / 4).rounded()))), 376)
            return Full(dial: Dial(side: side, radius: 0.3348 * side, above: 24), map: world, whole: true, below: 0, fits: true)
        }
        // There is not enough height for the whole world: the map becomes a strip, and the wheel goes up between the two corners.
        let fit = rest - 74 - Room.air - Room.tail, side = min(max(236, fit), 300)
        return Full(dial: Dial(side: side, radius: (side - 10) / 2 / Wheel.reach, above: Room.air), map: 98, whole: false, below: Room.tail, fits: fit >= 236)
    }

    /// The simple mode: the wheel, and the size of its few words.
    struct Easy: Equatable { let dial: Dial, title, hint, words: CGFloat, fits: Bool }
    func easy(open: Bool) -> Easy {
        if lying {
            let side = max(200, min(size.height - 80, 320))
            return Easy(dial: Dial(side: side, radius: 0.3348 * side, above: 0), title: 36, hint: 21, words: 0, fits: true)
        }
        if roomy {
            let side = min(size.width - 16, 380)
            return Easy(dial: Dial(side: side, radius: 0.3348 * side, above: -26), title: 36, hint: 21, words: 0, fits: false)
        }
        let small = size.height < 696, side = max(200, min(min(size.width - 16, size.height - Room.crown - (small ? 291 : 349) + (open ? 0 : 71)), 380))
        return Easy(dial: Dial(side: side, radius: small ? min(107, (side - 8) / 2 / Wheel.reach) : 0.3348 * side, above: 0),
                    title: small ? 30 : 36, hint: small ? 18 : 21, words: small ? 120 : 166, fits: size.height >= 520)
    }

    /// The frame of the globe, and whether there is room for its table. It follows the width of the whole screen, with the margins.
    var globe: (high: CGFloat, table: Bool) {
        #if os(macOS)
        if size.height < 652 { return (max(252, size.height - 376), true) }
        let sides: CGFloat = 20
        #else
        if size.height < 652 { return (252, false) }
        let sides: CGFloat = 24
        #endif
        return (((size.width + sides) * 0.965).rounded() + (size.height > 786 ? 20 : 0) + 2, true)
    }
}

private struct RoomKey: EnvironmentKey { static let defaultValue = Room(size: CGSize(width: 369, height: 757)) }
extension EnvironmentValues { var room: Room { get { self[RoomKey.self] } set { self[RoomKey.self] = newValue } } }

/// Words in the dotted letters.
struct Dots: View {
    let text: String
    var size: CGFloat = 22, face = Face.dots, ink = Look.text, large: CGFloat?, lines = 1, place = TextAlignment.leading
    @Environment(\.textScale) private var scale
    var body: some View {
        face.text(text.uppercased(), Look.size(size, scale, large: large)).foregroundColor(ink.color)
            .lineLimit(lines).minimumScaleFactor(0.55).multilineTextAlignment(place).accessibilityLabel(text).accessibilityAddTraits(.isHeader)
    }
}

/// The header of the main page.
struct Brand: View {
    var easy = false
    @Environment(\.room) private var room
    var body: some View {
        HStack(spacing: easy ? 12 : room.roomy ? 6 : 10) {
            Lights(large: easy); Logo(size: easy ? 40 : 28)
            Face.solid.text("Tact VPN", easy ? 26 : 18).foregroundColor(Look.text.color).lineLimit(1).fixedSize().accessibilityAddTraits(.isHeader)
            Spacer(minLength: 0)
            if room.lying { SimpleSwitch() }
        }
        .padding(.leading, easy ? Room.ahead.easy : Room.ahead.lamps).padding(.trailing, 12)
        .frame(minHeight: easy ? room.lying ? 54 : Room.crown - 2 : 50).framed(fill: Look.background)
    }
}

/// The header of a section of the menu: its name, and what the VPN is doing.
struct Title: View {
    let text: String
    var tag: Tag?
    @Environment(\.room) private var room
    var body: some View {
        HStack(spacing: room.roomy ? 6 : 10) {
            Lights(); Dots(text: text, large: 36).frame(maxWidth: .infinity, alignment: .leading)
            if let tag = tag { tag.layoutPriority(1) }
        }
        .padding(.leading, Room.ahead.lamps).padding(.trailing, 12).frame(minHeight: 50).framed(fill: Look.background)
    }
}

/// The header of a page inside a section: the way back and its name.
struct Back: View {
    let text: String, back: () -> Void
    @EnvironmentObject private var shell: Shell
    var body: some View {
        HStack(spacing: 0) {
            Button(action: back) { Icon(code: Look.back, size: 20, width: 1.2).frame(width: 48, height: 48).contentShape(Rectangle()) }
                .buttonStyle(Press(under: Look.background)).accessibilityLabel(T("Назад", "Back"))
                // While a sheet is open, the same key closes the sheet.
                .keyboardShortcut(shell.sheet == nil ? KeyboardShortcut.cancelAction : nil)
            Dots(text: text, size: 19, ink: Look.amber, large: 33).padding(.vertical, 6).frame(maxWidth: .infinity, alignment: .leading)
        }
        .padding(.leading, Room.ahead.back).padding(.trailing, 12).frame(minHeight: 50).framed(fill: Look.background)
    }
}

/// The four sections. Neighbours share one line, and the section that is open stands out.
struct Sections: View {
    @EnvironmentObject private var shell: Shell
    @Environment(\.room) private var room
    var body: some View {
        let one = room.lying ? AnyLayout(VStackLayout(spacing: -1)) : AnyLayout(HStackLayout(spacing: -1))
        one { ForEach(Shell.Page.tabs, id: \.self) { page in button(page) } }
            .frame(width: room.lying ? 76 : nil).accessibilityElement(children: .contain).accessibilityLabel(T("Разделы", "Sections"))
    }
    private func button(_ page: Shell.Page) -> some View {
        let here = shell.page.tab == page
        return Button { shell.go(page) } label: {
            VStack(spacing: 5) {
                Icon(code: Sections.icon(page), ink: here ? Look.amber : Look.mint, size: 21)
                Text(Sections.name(page)).letters(10.5, row: 1.2, large: 15.5).ink(here ? Look.amber : Look.muted).lineLimit(1).minimumScaleFactor(0.7)
            }
            .padding(.horizontal, 2).frame(maxWidth: .infinity, minHeight: Room.menu, maxHeight: room.lying ? .infinity : nil).contentShape(Rectangle())
        }
        .buttonStyle(Press(under: here ? Look.surface : Look.background))
        .overlay(Rectangle().strokeBorder((here ? Look.amber : Look.frame).color, lineWidth: 1).allowsHitTesting(false))
        .zIndex(here ? 1 : 0).accessibilityAddTraits(here ? .isSelected : [])
    }
    static func name(_ page: Shell.Page) -> String {
        switch page {
        case .home: return T("Главная", "Home")
        case .chats: return T("Чаты", "Chats")
        case .route: return T("Маршрут", "Route")
        default: return T("Настройки", "Settings")
        }
    }
    private static func icon(_ page: Shell.Page) -> String {
        switch page { case .home: return Look.home; case .chats: return Look.chats; case .route: return Look.route; default: return Look.settings }
    }
}

/// «Простой режим»: the same words and the same place in both modes; it is on in the simple one.
struct SimpleSwitch: View {
    @EnvironmentObject private var shell: Shell
    @Environment(\.room) private var room
    var body: some View {
        let name = T("Простой режим", "Simple mode")
        Button { shell.view(simple: !shell.simple) } label: {
            HStack(spacing: room.roomy ? 12 : 9) {
                Text(name).letters(12, row: 20 / 12).ink(Look.muted).lineLimit(1).fixedSize()
                Flip(on: shell.simple, width: 38 + 22 * (min(max(room.scale, 1), 2) - 1), motion: shell.moves)
            }
            .contentShape(Rectangle().inset(by: -14))
        }
        .buttonStyle(.plain)
        .accessibilityRepresentation { Toggle(name, isOn: Binding(get: { shell.simple }, set: { shell.view(simple: $0) })) }
    }
}

/// The load of the server in a corner of the wheel, or in a line of its own when the text is large.
struct LoadLine: View {
    let now: Now
    var wide = false
    var body: some View {
        HStack(spacing: 3) {
            Text(T("Нагрузка", "Load")).ink(Look.muted)
            if wide { Spacer(minLength: 8) }
            Text(now.percent.text).monospacedDigit().ink(now.percent.ink)
        }
        .letters(12, row: 20 / 12).lineLimit(1).fixedSize(horizontal: !wide, vertical: true)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(T("Нагрузка сервера", "Load of the server") + ": " + (now.load?.number == nil ? T("нет данных", "no data") : now.percent.text))
    }
}

/// The round button. It takes the place it is given and never grows over its own size.
struct WheelButton: View {
    let now: Now, dial: Room.Dial
    var simple = false
    @EnvironmentObject private var shell: Shell
    @Environment(\.room) private var room
    @FocusState private var focused: Bool
    var body: some View {
        GeometryReader { box in
            let side = max(40, min(dial.side, min(box.size.width, box.size.height))), radius = min(dial.radius, (side - 8) / 2 / Wheel.reach)
            Button(action: now.press) { Color.clear }
                .buttonStyle(WheelStyle(face: now.face(simple: simple, large: room.roomy && !simple), side: side, radius: radius, ink: now.ink, winding: shell.winding,
                                        motion: shell.moves, focused: focused))
                .focused($focused).accessibilityLabel(now.action).accessibilityIdentifier("vpn-action")
                .position(x: box.size.width / 2, y: box.size.height / 2)
        }
    }
}

/// The state of the VPN and one sentence about it. A failure and a missing network can be asked about.
struct Saying: View {
    let now: Now
    var lines = 1, place = HorizontalAlignment.center
    @EnvironmentObject private var shell: Shell
    @Environment(\.room) private var room
    @Environment(\.openURL) private var open
    private var more: String {
        now.stand == .failed ? T("Что произошло", "What happened") : now.stand == .offline ? Texts.offline.act : ""
    }
    var body: some View {
        let side = place == .center ? TextAlignment.center : .leading
        VStack(alignment: place, spacing: 0) {
            Dots(text: now.title, ink: now.ink, large: 36, place: side).frame(minHeight: 26).accessibilityIdentifier("vpn-status")
            Group {
                if more.isEmpty { note(side) } else {
                    ViewThatFits(in: .horizontal) {
                        HStack(alignment: .firstTextBaseline, spacing: 6) { note(side).lineLimit(1).fixedSize(); link }
                        VStack(alignment: place, spacing: 4) { note(side); link }
                    }
                }
            }
            .frame(minHeight: CGFloat(lines) * 18, alignment: .top)
        }
        .frame(maxWidth: .infinity, alignment: Alignment(horizontal: place, vertical: .top))
    }
    private func note(_ side: TextAlignment) -> some View {
        Text(now.note).letters(12, row: room.roomy ? 1.4 : 1.5).ink(Look.muted).multilineTextAlignment(side).fixedSize(horizontal: false, vertical: true).accessibilityIdentifier("vpn-message")
    }
    private var link: some View {
        Button { if now.stand == .failed { shell.open(.failure) } else { open(Outside.settings) } } label: { Underlined(text: more, size: 12).contentShape(Rectangle().inset(by: -14)) }
            .buttonStyle(.plain)
    }
}

/// The network, the signal and the traffic on the left, the server and the protocol on the right.
struct Tiles: View {
    let now: Now, width: CGFloat
    @EnvironmentObject private var shell: Shell
    @Environment(\.room) private var room
    private var failed: Bool { now.stand == .failed }

    var body: some View {
        if room.roomy { list.framed() } else { grid.framed() }
    }
    private var grid: some View {
        let unit = (width - 2) / 336
        return HStack(spacing: 0) {
            VStack(spacing: 0) {
                HStack(spacing: 0) {
                    cell(T("Сеть", "Network"), now.kind).frame(width: 72 * unit, height: room.tile, alignment: .leading)
                    cell(T("Сигнал", "Signal"), now.signal).frame(width: 96 * unit, height: room.tile, alignment: .leading)
                }
                Traffic().padding(.top, 8).padding(.horizontal, 12).frame(width: 168 * unit, height: room.tile, alignment: .top).overlay(alignment: .top) { Rule() }
            }
            VStack(spacing: 0) {
                button(T("Сервер", "Server"), now.server) { shell.open(.server) }
                button(failed ? T("Смените протокол", "Change the protocol") : T("Протокол", "Protocol"), Texts.modeName(now.model.mode), warm: failed) { shell.open(.mode) }.overlay(alignment: .top) { Rule() }
            }
            .overlay(alignment: .leading) { Rectangle().fill(Look.line.color).frame(width: 1) }
            // The yellow frame stands inside the thin lines between the tiles, so that all its sides are seen.
            .overlay(alignment: .bottom) { if failed { warmth.frame(height: room.tile - 1).padding(.leading, 1) } }
        }
    }
    private var warmth: some View { Rectangle().strokeBorder(Look.amber.color, lineWidth: 1).allowsHitTesting(false) }
    private var list: some View {
        VStack(spacing: 0) {
            line(T("Сеть", "Network"), now.kind)
            Rule(); line(T("Сигнал", "Signal"), now.signal)
            Rule(); Traffic(wide: true).padding(.horizontal, 12).padding(.vertical, 9)
            Rule(); button(T("Сервер", "Server"), now.server) { shell.open(.server) }
            Rule(); button(failed ? T("Смените протокол", "Change the protocol") : T("Протокол", "Protocol"), Texts.modeName(now.model.mode), warm: failed) { shell.open(.mode) }.overlay { if failed { warmth } }
        }
    }
    private func cell(_ name: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Text(name).letters(10.5, row: 4 / 3).ink(Look.muted)
            Text(value).letters(14, row: 9 / 7).ink(Look.mint).monospacedDigit()
        }
        .lineLimit(1).minimumScaleFactor(0.7).padding(.leading, 12).accessibilityElement(children: .combine)
    }
    private func line(_ name: String, _ value: String) -> some View {
        HStack(alignment: .firstTextBaseline) {
            Text(name).letters(10.5, large: 21).ink(Look.muted); Spacer(minLength: 8); Text(value).letters(12).ink(Look.mint).lineLimit(1)
        }
        .padding(.horizontal, 12).padding(.vertical, 9).accessibilityElement(children: .combine)
    }
    private func button(_ name: String, _ value: String, warm: Bool = false, _ act: @escaping () -> Void) -> some View {
        Button(action: act) {
            HStack(spacing: 6) {
                VStack(alignment: .leading, spacing: 3) {
                    Text(name).letters(10.5, row: 4 / 3, large: 21).ink(warm ? Look.amber : Look.muted)
                    Text(value).letters(14, row: 9 / 7).ink(Look.mint)
                }
                .lineLimit(1).minimumScaleFactor(0.7).frame(maxWidth: .infinity, alignment: .leading)
                Icon(code: Look.down, width: 1.2)
            }
            .padding(.leading, 12).padding(.trailing, 8).padding(.vertical, room.roomy ? 12 : 0)
            .frame(maxWidth: .infinity, minHeight: room.tile, maxHeight: room.roomy ? nil : room.tile).contentShape(Rectangle())
        }
        .buttonStyle(Press()).accessibilityElement(children: .ignore).accessibilityLabel("\(name): \(value)").accessibilityAddTraits(.isButton)
    }
}

/// The traffic of the tunnel. It is counted once a second, so it is a part of its own.
struct Traffic: View {
    var wide = false
    @EnvironmentObject private var flow: Flow
    var body: some View {
        let speed = flow.down.map { Now.speed($0 + flow.up) } ?? "—", name = T("Трафик", "Traffic")
        VStack(spacing: 6) {
            HStack(alignment: .firstTextBaseline) {
                Text(name).letters(10.5, row: 4 / 3, large: 21).ink(Look.muted); Spacer(minLength: 4)
                Text(speed).letters(12, row: 14 / 12).ink(Look.text).monospacedDigit()
            }
            .lineLimit(1).minimumScaleFactor(0.7)
            if !wide { Graph(values: flow.history).frame(height: 18) }
        }
        .accessibilityElement(children: .ignore).accessibilityLabel("\(name): \(speed)")
    }
}

/// The map of the main page is one large button: it opens «Маршрут».
struct MapCard: View {
    let now: Now, whole: Bool
    @EnvironmentObject private var shell: Shell
    var body: some View {
        Button { shell.go(.route) } label: { FlatMap(sign: now.sign, server: now.place, here: now.locator.here, ink: now.ink, whole: whole, steps: shell.steps).contentShape(Rectangle()) }
            .buttonStyle(Press(under: Look.background)).framed(fill: Look.background)
            .accessibilityElement(children: .ignore).accessibilityLabel(T("Карта", "Map") + ". " + now.sight + " " + T("Открыть «Маршрут»", "Open “Route”")).accessibilityAddTraits(.isButton)
    }
}

/// The main page: the wheel with the load of the server, the state, the readings and the map.
struct HomePage: View {
    let now: Now
    @Environment(\.room) private var room
    var body: some View {
        if room.lying { lying } else {
            let plan = room.full(open: now.entered)
            if plan.fits { standing(plan).padding(.bottom, plan.below) } else {
                ScrollView(showsIndicators: false) { standing(plan).padding(.bottom, plan.below) }
            }
        }
    }
    private func standing(_ plan: Room.Full) -> some View {
        VStack(spacing: Room.gap) {
            VStack(spacing: -1) {
                Brand()
                ZStack(alignment: .top) {
                    VStack(spacing: 0) {
                        if room.roomy { HStack { Spacer(); SimpleSwitch() }.padding(.horizontal, 12).frame(minHeight: 72) }
                        WheelButton(now: now, dial: plan.dial).frame(height: plan.fits ? nil : plan.dial.side).padding(.top, plan.dial.above)
                        Saying(now: now, lines: now.entered ? 1 : 2).padding(.horizontal, 12)
                        if room.roomy, now.entered { LoadLine(now: now, wide: true).padding(.horizontal, 12).padding(.top, 5) }
                    }
                    .padding(.bottom, 9)
                    if !room.roomy { Corners(now: now) }
                }
                .framed()
            }
            if now.entered { Tiles(now: now, width: room.size.width) }
            MapCard(now: now, whole: plan.whole).frame(height: plan.map)
        }
    }
    private var lying: some View {
        let side = min(room.size.height - 44, 316), right = room.size.width - 76 - 12 - side - 2 - Room.gap
        return HStack(spacing: Room.gap) {
            ZStack(alignment: .topLeading) {
                WheelButton(now: now, dial: Room.Dial(side: side, radius: 0.3348 * side, above: 0)).frame(width: side)
                if now.entered { LoadLine(now: now).padding(.leading, 12).padding(.top, 8) }
            }
            .framed()
            VStack(spacing: Room.gap) {
                VStack(spacing: -1) { Brand(); Saying(now: now, place: .leading).padding(.horizontal, 12).padding(.vertical, 7).framed() }
                if now.entered { Tiles(now: now, width: right) }
                MapCard(now: now, whole: true).frame(minHeight: 60, maxHeight: .infinity)
            }
            .frame(width: max(0, right))
        }
    }
}

/// What stands in the two upper corners of the wheel: the load on the left, the switch of the modes on the right.
struct Corners: View {
    let now: Now
    @Environment(\.room) private var room
    var body: some View {
        HStack(alignment: .top, spacing: 8) {
            if now.entered { LoadLine(now: now) }
            Spacer(minLength: 0)
            if !room.lying { SimpleSwitch() }
        }
        .padding(.horizontal, 12).padding(.top, 8)
    }
}

/// The simple mode: one button, a few large words, and the two choices.
struct EasyPage: View {
    let now: Now
    @EnvironmentObject private var shell: Shell
    @Environment(\.room) private var room
    var body: some View {
        let plan = room.easy(open: now.entered)
        if room.lying { lying(plan) } else if plan.fits { standing(plan) } else { ScrollView(showsIndicators: false) { standing(plan) } }
    }
    private func standing(_ plan: Room.Easy) -> some View {
        VStack(spacing: -1) {
            Brand(easy: true)
            ZStack(alignment: .top) {
                VStack(spacing: 0) {
                    if room.roomy { HStack { Spacer(); SimpleSwitch() }.frame(minHeight: 74) }
                    Spacer(minLength: 0)
                    WheelButton(now: now, dial: plan.dial, simple: true).frame(minHeight: 120, idealHeight: plan.dial.side, maxHeight: plan.dial.side).padding(.top, plan.dial.above)
                    words(plan, .center).frame(minHeight: plan.words, alignment: .top).fixedSize(horizontal: false, vertical: true)
                    if room.roomy, now.entered { LoadLine(now: now, wide: true).padding(.top, 12) }
                    Spacer(minLength: 0)
                }
                .padding(EdgeInsets(top: room.roomy ? 0 : 48, leading: 14, bottom: 18, trailing: 14))
                if !room.roomy { Corners(now: now) }
            }
            .frame(maxHeight: plan.fits ? .infinity : nil).framed()
            .accessibilityHidden(shell.list != nil)
            if now.entered { EasyChoice(now: now).zIndex(2) }
        }
    }
    private func words(_ plan: Room.Easy, _ place: HorizontalAlignment) -> some View {
        let side = place == .center ? TextAlignment.center : .leading, small = plan.title < 36
        return VStack(alignment: place, spacing: small ? 5 : 9) {
            Dots(text: now.easy.title, size: plan.title, ink: now.ink, large: 42, lines: 2, place: side).padding(.top, room.lying ? 0 : small ? 8 : 17).accessibilityIdentifier("vpn-status")
            Text(now.easy.hint).letters(plan.hint, row: small ? 1.32 : 1.36, large: 34).ink(Look.text).multilineTextAlignment(side).fixedSize(horizontal: false, vertical: true)
                .accessibilityIdentifier("vpn-message")
        }
        .frame(maxWidth: .infinity, alignment: Alignment(horizontal: place, vertical: .top))
    }
    private func lying(_ plan: Room.Easy) -> some View {
        let wide = min(360, room.size.width - 86 - plan.dial.side)
        return VStack(spacing: -1) {
            Brand(easy: true)
            ZStack(alignment: .topLeading) {
                if now.entered { Corners(now: now) }
                HStack(spacing: 36) {
                    WheelButton(now: now, dial: plan.dial, simple: true).frame(width: plan.dial.side)
                    VStack(alignment: .leading, spacing: 0) {
                        Spacer(minLength: 0); words(plan, .leading).padding(.top, now.entered ? 24 : 0); Spacer(minLength: 0)
                        if now.entered { EasyChoice(now: now).zIndex(2) }
                    }
                    .frame(width: max(0, wide)).padding(.bottom, 17)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
            // The frame lies under the content here: the shade of an open list covers it together with everything else.
            .padding(1).background { Rectangle().fill(Look.surface.color).overlay(Rectangle().strokeBorder(Look.frame.color, lineWidth: 1)) }
        }
    }
}

/// The server and the protocol at the foot of the simple mode. A list opens above both of them.
struct EasyChoice: View {
    let now: Now
    @EnvironmentObject private var shell: Shell
    @Environment(\.room) private var room
    var body: some View {
        let row = room.roomy ? AnyLayout(VStackLayout(spacing: -1)) : AnyLayout(HStackLayout(spacing: -1))
        row {
            field(.server, T("Сервер", "Server"), now.server)
            field(.mode, T("Протокол", "Protocol"), Texts.modeName(now.model.mode))
        }
        // The list stands on the upper line of the fields and grows upwards.
        .overlay(alignment: .top) { if shell.list != nil { Color.clear.frame(height: 1).overlay(alignment: .bottom) { list.fixedSize(horizontal: false, vertical: true) } } }
        .background { if shell.list != nil { Look.background.thin(0.72).color.padding(-1200).onTapGesture { shell.list = nil }.accessibilityHidden(true) } }
    }
    private func field(_ which: Shell.Sheet, _ name: String, _ value: String) -> some View {
        let open = shell.list == which
        return Button { shell.list = open ? nil : which } label: {
            HStack(spacing: 4) {
                VStack(alignment: .leading, spacing: 0) {
                    Text(name).letters(16, row: 1.3, large: 27).ink(Look.muted)
                    Text(value).letters(room.size.width > 376 && !room.lying ? 22 : 19, .medium, row: 1.3, large: 34).ink(Look.mint)
                }
                .lineLimit(1).minimumScaleFactor(0.55).frame(maxWidth: .infinity, alignment: .leading)
                Icon(code: open ? Look.up : Look.down, size: 20, width: 1.8)
            }
            .padding(.top, 7).padding(.bottom, 9).padding(.leading, 12).padding(.trailing, 8).frame(minHeight: 70).contentShape(Rectangle())
        }
        .buttonStyle(Press()).framed(open ? Look.amber : Look.frame).zIndex(open ? 1 : 0)
        .accessibilityElement(children: .ignore).accessibilityLabel("\(name): \(value)").accessibilityHint(T("Открыть список", "Open the list")).accessibilityAddTraits(.isButton)
    }
    private var list: some View {
        VStack(spacing: 0) {
            if shell.list == .server {
                row(now.server, now.mesh ? T("Назначает сервис Tact VPN", "Assigned by the Tact VPN service") : T("Его задаёт файл активации", "Set by the activation file"), chosen: true, line: false) { shell.list = nil; shell.wave() }
            } else {
                ForEach(now.model.offered, id: \.self) { mode in
                    row(Texts.modeName(mode), now.protocolNote(mode), chosen: mode == now.model.mode, line: mode != now.model.offered.first) { now.choose(mode) }.disabled(!now.free)
                }
            }
        }
        .framed(Look.amber).accessibilityAction(.escape) { shell.list = nil }
    }
    private func row(_ name: String, _ note: String, chosen: Bool, line: Bool, _ act: @escaping () -> Void) -> some View {
        Button(action: act) {
            VStack(spacing: 0) {
                if line { Rule() }
                HStack(spacing: 15) {
                    Lamp(on: chosen, size: 26)
                    VStack(alignment: .leading, spacing: 0) {
                        Text(name).letters(room.lying ? 19 : 22, .medium, row: 1.3, large: 34).ink(Look.mint)
                        Text(note).letters(room.lying ? 14 : 16, row: 1.3, large: 27).ink(Look.muted)
                    }
                    .multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true).frame(maxWidth: .infinity, alignment: .leading)
                }
                .padding(.horizontal, 14).padding(.vertical, room.lying ? 6 : 8).frame(minHeight: room.lying ? 54 : 70)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(Press(under: chosen ? Look.chosen : Look.surface)).accessibilityElement(children: .combine).accessibilityAddTraits(chosen ? [.isButton, .isSelected] : .isButton)
    }
}
