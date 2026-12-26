import CoreImage.CIFilterBuiltins
import SwiftUI
import UniformTypeIdentifiers

/// A column that fills its place and goes up when it is longer.
struct Roll<Content: View>: View {
    @ViewBuilder let content: Content
    var body: some View {
        GeometryReader { box in
            #if os(macOS)
            Rolling(high: box.size.height) { content }
            #else
            let column = ScrollView(showsIndicators: false) { content.frame(maxWidth: .infinity, minHeight: box.size.height, alignment: .top) }
                .scrollDismissesKeyboard(.interactively)
            if #available(iOS 16.4, *) { column.scrollBounceBehavior(.basedOnSize) } else { column }
            #endif
        }
    }
}

#if os(macOS)
/// The same with a thin bar in the margin of the window: it tells that the page is longer, and it can be dragged.
private struct Rolling<Content: View>: View {
    let high: CGFloat
    @ViewBuilder let content: Content
    @State private var part = CGRect.zero
    @State private var from: CGFloat?
    @State private var over = false
    private struct Part: PreferenceKey { static var defaultValue: CGRect { .zero }; static func reduce(value: inout CGRect, nextValue: () -> CGRect) { let next = nextValue(); if next != .zero { value = next } } }
    var body: some View {
        let more = part.height - high, length = max(28, high * high / max(part.height, 1)), way = max(high - length, 1), at = more > 1 ? min(1, max(0, -part.minY / more)) : 0
        ScrollViewReader { reader in
            ScrollView(showsIndicators: false) {
                content.frame(maxWidth: .infinity, minHeight: high, alignment: .top).id("column")
                    .background { GeometryReader { inner in Color.clear.preference(key: Part.self, value: inner.frame(in: .named("roll"))) } }
            }
            .coordinateSpace(name: "roll").onPreferenceChange(Part.self) { part = $0 }
            .overlay(alignment: .topTrailing) {
                if more > 1 {
                    Rectangle().fill((over || from != nil ? Look.frame : Tint(0x2f514b)).color).frame(width: 4, height: length).padding(.horizontal, 3).contentShape(Rectangle()).onHover { over = $0 }
                        .gesture(DragGesture(minimumDistance: 0, coordinateSpace: .global).onChanged { move in
                            if from == nil { from = at * way }
                            reader.scrollTo("column", anchor: UnitPoint(x: 0.5, y: min(1, max(0, ((from ?? 0) + move.translation.height) / way))))
                        }.onEnded { _ in from = nil })
                        .offset(x: 10, y: at * way).accessibilityHidden(true)
                }
            }
        }
    }
}
#endif

/// A page: its name stays at the top, the frames go up under it. In a low window the name goes up together with them.
struct Leaf<Name: View, Content: View>: View {
    /// The first frame begins on the last line of the header.
    var joined = false
    @ViewBuilder let name: Name
    @ViewBuilder let content: Content
    @Environment(\.room) private var room
    var body: some View {
        let column = VStack(spacing: Room.gap) { content }.padding(.top, joined ? -1 : Room.gap).padding(.bottom, Room.gap)
        if room.low { Roll { VStack(spacing: 0) { name; column } } } else { VStack(spacing: 0) { name.zIndex(1); Roll { column } } }
    }
}

/// A page inside a section. The arrow leads back, and so does a finger from the left edge.
struct SubPage<Content: View>: View {
    let title: String
    @ViewBuilder let content: Content
    @EnvironmentObject private var shell: Shell
    private func back() { shell.go(shell.page.back) }
    var body: some View {
        let page = Leaf { Back(text: title, back: back) } content: { content }.accessibilityAction(.escape, back)
        #if os(iOS)
        page.simultaneousGesture(DragGesture(minimumDistance: 24, coordinateSpace: .global).onEnded { move in
            if move.startLocation.x < 32, move.translation.width > 80, abs(move.translation.height) < 60 { back() }
        })
        #else
        page
        #endif
    }
}

/// A row that leads to another page or opens something.
struct Way: View {
    let title: String
    var note = "", tone = Look.muted, icon = "", line = true, high: CGFloat = 54
    let act: () -> Void
    var body: some View {
        Button(action: act) {
            Row(title: title, note: note, tone: tone, line: line, high: high) { if !icon.isEmpty { Icon(code: icon, size: 22) } } tail: { Icon(code: Look.next, width: 1.2) }
        }
        .buttonStyle(Press()).accessibilityElement(children: .combine).accessibilityAddTraits(.isButton)
    }
}

/// A row with something that can be pressed at its end.
struct Deed: View {
    let title: String
    var note = "", tone = Look.muted, line = true
    let word: String, act: () -> Void
    var body: some View {
        Button(action: act) { Row(title: title, note: note, tone: tone, line: line) { Underlined(text: word) } }
            .buttonStyle(Press()).accessibilityElement(children: .combine).accessibilityAddTraits(.isButton)
    }
}

/// One of several: the hexagon is full when it is chosen.
struct Choice: View {
    let title: String
    var note = "", chosen = false, line = true, high: CGFloat = 54
    /// The load of a server, for the bar at the end of its row.
    var load: ServerLoad?
    let act: () -> Void
    var body: some View {
        Button(action: act) { Row(title: title, note: note, line: line, high: high) { Lamp(on: chosen) } tail: { if let load = load { Loaded(load: load) } } }
            .buttonStyle(Press(under: chosen ? Look.chosen : Look.surface)).accessibilityElement(children: .combine).accessibilityAddTraits(chosen ? [.isButton, .isSelected] : .isButton)
    }
}

/// How much of a server is taken, as a small bar of ticks.
struct Loaded: View {
    let load: ServerLoad
    @Environment(\.room) private var room
    var body: some View {
        if !room.roomy, let share = load.percent { Ticks(share: share / 100, count: 20, ink: load.high ? Look.hot : Look.load, width: 1).frame(width: 60, height: 7) }
    }
}

/// Something that is known, not pressed.
struct Fact: View {
    let title, note: String
    var tone = Look.muted, line = true
    var body: some View { Row(title: title, note: note, tone: tone, line: line) { EmptyView() }.accessibilityElement(children: .combine) }
}

// MARK: - «Маршрут»

struct RoutePage: View {
    let now: Now
    @EnvironmentObject private var shell: Shell
    @Environment(\.room) private var room
    @Environment(\.openURL) private var open
    var body: some View {
        if room.lying {
            HStack(spacing: Room.gap) {
                VStack(spacing: -1) { title; globe(table: false) }.frame(width: min(338, (room.size.width - 88 - Room.gap) * 0.55))
                Roll { VStack(spacing: Room.gap) { choice; details } }
            }
        } else {
            let plan = room.globe
            Leaf(joined: true) { title } content: { globe(table: plan.table).frame(height: plan.high); choice; details }
        }
    }
    private var title: some View {
        let (kind, word): (Tag.Kind, String)
        switch now.stand {
        case .connected: (kind, word) = (.good, T("Включён", "On"))
        case .connecting, .restoring: (kind, word) = (.warm, T("Подключение", "Connecting"))
        case .disconnecting: (kind, word) = (.warm, T("Отключение", "Stopping"))
        case .failed: (kind, word) = (.bad, T("Ошибка", "Error"))
        case .offline: (kind, word) = (.idle, T("Нет сети", "No network"))
        case .closed: (kind, word) = (.idle, T("Нет доступа", "No access"))
        case .asking: (kind, word) = (.idle, T("Проверяем", "Checking"))
        case .off: (kind, word) = (.idle, T("Выключен", "Off"))
        }
        return Title(text: Sections.name(.route), tag: Tag(kind: kind, text: word))
    }
    private func globe(table: Bool) -> some View {
        Globe(sign: now.sign, server: now.place, here: now.locator.here, name: now.server, word: Texts.device, ink: now.ink, table: table, motion: shell.moves, steps: shell.steps)
            .framed(fill: Look.background).accessibilityElement(children: .ignore).accessibilityLabel(T("Глобус", "Globe") + ". " + now.sight)
    }

    private var choice: some View {
        Panel {
            here
            if now.entered {
                Button { shell.wave() } label: {
                    Row(title: now.server, note: now.mesh ? "" : T("Его задаёт файл активации", "Set by the activation file")) { Lamp(on: true) } tail: { load }
                }
                .buttonStyle(Press(under: Look.chosen)).accessibilityElement(children: .combine).accessibilityAddTraits([.isButton, .isSelected])
            }
            Rule()
            Button(word, action: press).buttonStyle(Key(kind: now.stand == .connected ? .mint : .amber)).disabled(now.stand == .asking || now.stand == .disconnecting)
                .padding(EdgeInsets(top: 10, leading: 12, bottom: 12, trailing: 12))
        }
    }
    @ViewBuilder private var load: some View {
        HStack(spacing: 13) {
            if let load = now.load { Loaded(load: load) }
            Text(now.percent.text).letters(12, row: 1.4).monospacedDigit().ink(now.load?.high == true ? Look.hot : Look.muted).frame(minWidth: 30, alignment: .trailing)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(T("Нагрузка сервера", "Load of the server") + ": " + (now.load?.number == nil ? T("нет данных", "no data") : now.percent.text))
    }
    private var word: String {
        switch now.stand {
        case .connected, .restoring: return T("Отключить", "Disconnect")
        case .connecting: return T("Отменить", "Cancel")
        case .failed: return T("Попробовать снова", "Try again")
        case .offline: return Texts.offline.act
        case .closed: return T("Получить доступ", "Get access")
        case .asking, .disconnecting: return T("Подождите", "Wait")
        case .off: return T("Подключить", "Connect")
        }
    }
    private func press() { if now.stand == .offline { open(Outside.settings) } else { now.press() } }

    /// The approximate place of this device. It is asked for after a press, and a second press takes it away again.
    private var here: some View {
        let title: String, note: String, answer = now.locator.answer, shown = now.locator.here != nil
        switch answer {
        case _ where shown: (title, note) = (T("Приблизительное место", "Approximate place"), T("Не сохраняется и никуда не отправляется", "Never saved and never sent"))
        case .asking: (title, note) = (T("Показать моё место", "Show my place"), T("Спрашиваем \(Outside.system)…", "Asking \(Outside.system)…"))
        case .denied: (title, note) = (T("Показать моё место", "Show my place"), T("\(Outside.system) не разрешает. Нажмите, чтобы открыть настройки", "\(Outside.system) does not allow it. Press to open Settings"))
        case .unknown: (title, note) = (T("Показать моё место", "Show my place"), T("\(Outside.system) не знает, где он сейчас", "\(Outside.system) does not know where it is"))
        default: (title, note) = (T("Показать моё место", "Show my place"), T("\(Outside.system) спросит разрешение", "\(Outside.system) will ask for permission"))
        }
        return Button {
            if shown { now.locator.forget(); shell.show(place: false) } else if answer == .denied { open(Outside.place) } else { shell.show(place: true); now.locator.ask() }
        } label: {
            Row(title: title, note: note, line: false) { Icon(code: Look.place, ink: shown ? Look.mint : Look.amber, size: 20, width: 1.2) } tail: { EmptyView() }
        }
        .buttonStyle(Press()).accessibilityElement(children: .combine).accessibilityAddTraits(.isButton)
        .accessibilityHint(shown ? T("Нажмите, чтобы убрать место с карты", "Press to take the place off the map") : "")
    }

    private var details: some View {
        let running = Texts.modeName(now.model.running), way: String
        switch now.stand {
        case .connected: way = now.model.session.fallback ? T("\(running), потому что HTTP/3 не подключился", "\(running), because HTTP/3 did not connect") : running
        case .connecting, .restoring: way = T("Соединяемся: ", "Connecting: ") + running
        default: way = T("VPN выключен", "The VPN is off")
        }
        return Panel {
            Heading(T("Подробности соединения", "Connection details"))
            Fact(title: T("Протокол сейчас", "Protocol in use"), note: way)
            Fact(title: T("Сеть", "Network"), note: now.signals.net == .unknown ? T("Нет данных", "No data") : now.signals.signal == nil ? now.kind : now.kind + T(", сигнал ", ", signal ") + now.signal,
                 tone: now.signals.offline ? Look.coral : Look.muted)
            Passing()
            if let battery = now.signals.battery { Fact(title: T("Батарея", "Battery"), note: "\(battery)%") }
            Rule()
            Prose(text: Texts.globe, size: 12, ink: Look.muted, place: EdgeInsets(top: 11, leading: 14, bottom: 13, trailing: 14))
        }
    }
}

/// The traffic of the tunnel with its last minute.
struct Passing: View {
    @EnvironmentObject private var flow: Flow
    @Environment(\.room) private var room
    var body: some View {
        let down = Now.speed(flow.down ?? 0), up = Now.speed(flow.down == nil ? 0 : flow.up)
        Row(title: T("Трафик через VPN", "Traffic through the VPN"), note: T("Приём \(down), отдача \(up)", "In \(down), out \(up)")) {
            if !room.roomy { Graph(values: flow.history, width: 0.9).frame(width: 112, height: 28) }
        }
        .accessibilityElement(children: .combine)
    }
}

// MARK: - «Чаты»

struct ChatsPage: View {
    var body: some View {
        Leaf { Title(text: Sections.name(.chats)) } content: {
            Panel {
                VStack(alignment: .leading, spacing: 8) {
                    Text(T("Чатов здесь пока нет", "No chats here yet")).letters(18, row: 1.3, large: 32).ink(Look.mint).accessibilityAddTraits(.isHeader)
                    Text(Texts.chats).letters(15, row: 1.4).ink(Look.text)
                }
                .fixedSize(horizontal: false, vertical: true).padding(14)
            }
        }
    }
}

// MARK: - «Настройки»

struct SettingsPage: View {
    let now: Now
    @EnvironmentObject private var shell: Shell
    @Environment(\.room) private var room
    private var rows: [(page: Shell.Page, title: String, note: String, tone: Tint, icon: String)] {
        let look = [shell.simple ? T("Простой", "Simple") : T("Расширенный", "Full"), T("русский", "English"), shell.motion ? T("с анимацией", "animation on") : T("без анимации", "no animation")]
        return [
            (.access, T("Подписка", "Subscription"), now.entered ? T("Доступ открыт", "Access is open") : T("Нет доступа", "No access"), now.entered ? Look.mint : Look.amber, Look.access),
            (.connection, T("Подключение", "Connection"), T("Через VPN: ", "Through VPN: ") + Texts.everything.short, Look.muted, Look.connection),
            (.view, T("Вид", "Appearance"), look.joined(separator: ", "), Look.muted, Look.view),
            (.help, T("Помощь", "Help"), now.model.device.isEmpty ? T("Написать в поддержку", "Write to support") : T("Номер ", "Number ") + now.model.device.prefix(8), Look.muted, Look.help),
            (.about, T("О приложении", "About"), T("Версия ", "Version ") + SessionRequest.bundleVersion().0, Look.muted, Look.about),
        ]
    }
    var body: some View {
        let rows = rows, high: CGFloat = room.lying || room.size.height < 680 ? 56 : 62
        Leaf { Title(text: Sections.name(.settings)) } content: {
            Button { shell.go(.invite) } label: { invite }.buttonStyle(Press()).framed(Look.amber).disabled(!now.entered).accessibilityElement(children: .combine).accessibilityAddTraits(.isButton)
            Panel {
                if room.lying {
                    ForEach(Array(stride(from: 0, to: rows.count, by: 2)), id: \.self) { first in
                        HStack(spacing: 0) {
                            way(rows[first], high, line: first > 0)
                            if first + 1 < rows.count { way(rows[first + 1], high, line: first > 0) } else { Color.clear.frame(height: high).overlay(alignment: .top) { Rule() } }
                        }
                    }
                } else {
                    ForEach(rows.indices, id: \.self) { index in way(rows[index], high, line: index > 0) }
                }
            }
        }
    }
    private func way(_ row: (page: Shell.Page, title: String, note: String, tone: Tint, icon: String), _ high: CGFloat, line: Bool) -> some View {
        Way(title: row.title, note: row.note, tone: row.tone, icon: row.icon, line: line, high: high) { shell.go(row.page) }
    }
    private var invite: some View {
        HStack(spacing: 14) {
            SmallCode().frame(width: 40, height: 40)
            VStack(alignment: .leading, spacing: 0) {
                Text(T("Пригласить друга", "Invite a friend")).letters(14.5).ink(Look.amber)
                Text(T("QR-код и ссылка", "QR code and link")).letters(12, row: 1.4).ink(Look.muted)
            }
            .fixedSize(horizontal: false, vertical: true).frame(maxWidth: .infinity, alignment: .leading)
            Icon(code: Look.next, width: 1.2)
        }
        .padding(.horizontal, 14).padding(.vertical, 12).contentShape(Rectangle())
    }
}

struct AccessPage: View {
    let now: Now
    @EnvironmentObject private var shell: Shell
    @Environment(\.openURL) private var open
    var body: some View {
        let entered = now.entered, model = now.model, asking = now.stand == .asking || model.busy
        SubPage(title: T("Подписка", "Subscription")) {
            Panel {
                VStack(alignment: .leading, spacing: 0) {
                    if entered { Tag(kind: .good, text: T("Доступ открыт", "Access is open")) } else if asking { Tag(kind: .idle, text: T("Проверяем", "Checking")) }
                    else { Tag(kind: .idle, text: T("Нет доступа", "No access")) }
                    Text(entered ? T("VPN доступен", "VPN is available") : T("Нужно приглашение", "Invitation needed")).letters(25, .light, row: 1.25, large: 38).ink(Look.text).padding(.top, 4)
                    Ticks(share: entered ? 1 : 0, count: 60).frame(height: 9).padding(.top, 11).padding(.bottom, 9)
                    Text(entered ? (model.checked.map { Now.checked($0) + "\n" } ?? "") + T("До какого числа, приложение не знает: это подскажет поддержка.", "The app does not know the end date: support can tell it.")
                        : T("Введите код приглашения или вставьте ссылку ниже.", "Enter the invitation code or paste the link below.")).letters(13, row: 1.45).ink(Look.muted)
                    if model.topic == .access, !model.message.isEmpty { Text(model.message).letters(13, row: 1.45).ink(model.good ? Look.mint : Look.coral).padding(.top, 9).accessibilityIdentifier("activation-message") }
                    if entered { Button(asking ? T("Проверяем…", "Checking…") : T("Проверить сейчас", "Check now")) { Task { await model.checkAccess() } }.buttonStyle(Key()).disabled(model.busy).padding(.top, 14) }
                }
                .fixedSize(horizontal: false, vertical: true).frame(maxWidth: .infinity, alignment: .leading).padding(EdgeInsets(top: 14, leading: 14, bottom: 12, trailing: 14))
            }
            Panel {
                Heading(T("Если доступ закончился", "If access has ended"))
                Prose(text: T("Напишите в поддержку или тому, кто вас пригласил.", "Write to support or to the person who invited you."))
                Way(title: T("Написать в поддержку", "Write to support"), note: Texts.telegram) { open(Outside.support) }
            }
            Panel {
                Heading(T("Новое приглашение", "New invitation"))
                Prose(text: Texts.enter)
                Entry(now: now).padding(EdgeInsets(top: 0, leading: 14, bottom: 14, trailing: 14))
            }
        }
    }
}

/// The field for an invitation with its two buttons, on the page and in the sheet.
struct Entry: View {
    let now: Now
    var kind = Key.Kind.plain
    @EnvironmentObject private var shell: Shell
    @Environment(\.room) private var room
    @FocusState private var focus: Bool
    private var empty: Bool { shell.code.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
    var body: some View {
        VStack(spacing: 10) {
            let row = room.roomy ? AnyLayout(VStackLayout(spacing: Room.gap)) : AnyLayout(HStackLayout(spacing: Room.gap))
            row {
                Field(hint: T("FC-XXXX-… или ссылка", "FC-XXXX-… or a link"), name: T("Код или ссылка из приглашения", "Code or link from the invitation"), text: $shell.code, focus: $focus).onSubmit(go)
                Button(T("Вставить", "Paste")) { if let text = Clip.text { shell.code = text.trimmingCharacters(in: .whitespacesAndNewlines) } }.buttonStyle(Key(narrow: !room.roomy)).disabled(now.model.busy)
            }
            Button(now.model.busy ? T("Проверяем…", "Checking…") : T("Активировать доступ", "Activate access"), action: go).buttonStyle(Key(kind: kind)).disabled(now.model.busy || empty)
        }
        .onChange(of: focus) { shell.typing = $0 }.onDisappear { shell.typing = false }
    }
    private func go() {
        guard !now.model.busy, !empty else { return }
        focus = false
        Task {
            await now.model.activate(shell.code)
            if now.model.screen == .main, now.model.message.isEmpty { shell.code = ""; if shell.sheet == .enter { shell.open(nil) } }
        }
    }
}

struct ConnectionPage: View {
    let now: Now
    @EnvironmentObject private var shell: Shell
    @State private var importing = false
    var body: some View {
        let model = now.model
        SubPage(title: T("Подключение", "Connection")) {
            Panel {
                Heading(Texts.everything.title)
                Row(title: Texts.everything.name, note: Texts.everything.note, chosen: true) { Lamp(on: true) } tail: { EmptyView() }.accessibilityElement(children: .combine)
                Rule()
                Prose(text: Texts.everything.only, size: 12, ink: Look.muted, place: EdgeInsets(top: 11, leading: 14, bottom: 0, trailing: 14))
                Button { shell.open(.limits) } label: { Underlined(text: Texts.limited).frame(minHeight: 48).contentShape(Rectangle()) }.buttonStyle(.plain).padding(.horizontal, 14)
            }
            if model.offersHTTP {
                Panel {
                    Heading(T("Протоколы HTTP/2 и HTTP/3", "HTTP/2 and HTTP/3 protocols"))
                    Prose(text: T("Для них нужен файл активации. Передайте код устройства тому, кто вас пригласил, и загрузите файл, который он пришлёт.",
                                  "They need an activation file. Give the device code to the person who invited you and load the file they send."))
                    ForEach(["http2", "http3"].filter(model.offered.contains), id: \.self) { mode in file(mode, model.ready.contains(mode)) }
                    Deed(title: T("Код устройства", "Device code"), note: Now.short(model.deviceCode, 12, 8), word: shell.copied == "code" ? T("Скопировано", "Copied") : T("Скопировать", "Copy")) { shell.copy(model.deviceCode, "code") }
                        .disabled(model.deviceCode.isEmpty)
                    Way(title: T("Загрузить файл активации", "Load the activation file"), note: Texts.files) { importing = true }.disabled(model.busy || !now.entered)
                    Way(title: T("Вставить из буфера обмена", "Paste from the clipboard"), note: T("Если активацию прислали текстом", "If you were sent the activation as text")) {
                        let text = Clip.text ?? ""
                        Task { await model.importActivation(text) }
                    }
                    .disabled(model.busy || !now.entered)
                    if model.topic == .files, !model.message.isEmpty {
                        Rule()
                        Prose(text: model.message, ink: model.good ? Look.mint : Look.coral, place: EdgeInsets(top: 11, leading: 14, bottom: 13, trailing: 14)).accessibilityIdentifier("activation-message")
                    }
                }
            }
        }
        .fileImporter(isPresented: $importing, allowedContentTypes: [.json, .plainText, .data]) { result in
            if case .success(let url) = result { Task { await model.importFile(url) } }
        }
    }
    private func file(_ mode: String, _ stored: Bool) -> some View {
        Row(title: Texts.modeName(mode)) {
            Text(stored ? T("Файл загружен", "File loaded") : T("Файла нет", "No file")).letters(12, row: 1.4).ink(stored ? Look.mint : Look.muted)
        }
        .accessibilityElement(children: .combine)
    }
}

struct ViewPage: View {
    @EnvironmentObject private var shell: Shell
    var body: some View {
        let name = T("Движение после нажатия", "Movement after a press")
        SubPage(title: T("Вид", "Appearance")) {
            Panel {
                Heading(T("Режим приложения", "App mode"))
                Choice(title: T("Простой", "Simple"), note: T("Одна большая кнопка и крупные слова", "One large button and large words"), chosen: shell.simple) { shell.view(simple: true) }
                Choice(title: T("Расширенный", "Full"), note: T("Показания, карта, чаты и настройки", "Readings, map, chats and settings"), chosen: !shell.simple) { shell.view(simple: false) }
            }
            Panel {
                Heading(T("Язык", "Language"))
                Choice(title: Texts.sameLanguage, chosen: shell.tongue == .system) { shell.speak(.system) }
                Choice(title: "Русский", chosen: shell.tongue == .ru) { shell.speak(.ru) }
                Choice(title: "English", chosen: shell.tongue == .en) { shell.speak(.en) }
            }
            Panel {
                Heading(T("Анимация", "Animation"))
                Button { shell.move(!shell.motion) } label: {
                    Row(title: name, note: T("Три круга, потом всё останавливается", "Three rounds, then everything stops")) { Flip(on: shell.motion) }
                }
                .buttonStyle(Press()).accessibilityRepresentation { Toggle(name, isOn: Binding(get: { shell.motion }, set: { shell.move($0) })) }
            }
        }
    }
}

struct HelpPage: View {
    let now: Now
    @EnvironmentObject private var shell: Shell
    @Environment(\.openURL) private var open
    var body: some View {
        let model = now.model
        SubPage(title: T("Помощь", "Help")) {
            Panel {
                VStack(alignment: .leading, spacing: 8) {
                    Button(T("Написать в поддержку", "Write to support")) { open(Outside.support) }.buttonStyle(Key(kind: .go))
                    Text(Texts.telegram).letters(12, row: 1.45).ink(Look.muted)
                }
                .padding(.horizontal, 14).padding(.vertical, 12)
            }
            if !model.device.isEmpty {
                Panel {
                    Heading(T("Номер устройства", "Device number"))
                    VStack(alignment: .leading, spacing: 0) {
                        Text(Now.short(model.device, 8, 8)).letters(22, .light, row: 1.25, large: 31).monospacedDigit().tracking(0.4).ink(Look.text).lineLimit(1).minimumScaleFactor(0.6)
                        Text(T("Назовите его в переписке, чтобы поддержка нашла ваше устройство.", "Give it to support so that they can find your device.")).letters(12, row: 1.45).ink(Look.muted)
                            .fixedSize(horizontal: false, vertical: true).padding(.top, 2).padding(.bottom, 12)
                        Button(shell.copied == "device" ? T("Скопировано", "Copied") : T("Скопировать", "Copy")) { shell.copy(model.device, "device") }.buttonStyle(Key(kind: .go))
                    }
                    .padding(EdgeInsets(top: 0, leading: 14, bottom: 14, trailing: 14))
                }
            }
            Panel {
                if let failure = model.failure {
                    Way(title: T("Последняя неудача", "Last failure"), note: Now.clock(failure.at) + ". " + Texts.brief(failure), tone: Look.coral, line: false) { shell.open(.failure) }
                } else {
                    Fact(title: T("Последняя неудача", "Last failure"), note: T("С открытия приложения не было", "None since the app was opened"), line: false)
                }
                #if os(macOS)
                Way(title: Texts.diagnostics.title, note: Texts.diagnostics.note) { shell.open(.save) }
                #else
                ShareLink(item: now.report) { Row(title: Texts.diagnostics.title, note: Texts.diagnostics.note) { Icon(code: Look.next, width: 1.2) } }
                    .buttonStyle(Press()).accessibilityElement(children: .combine).accessibilityAddTraits(.isButton)
                #endif
            }
        }
    }
}

struct AboutPage: View {
    let now: Now
    @EnvironmentObject private var shell: Shell
    var body: some View {
        let version = SessionRequest.bundleVersion()
        SubPage(title: T("О приложении", "About")) {
            Panel {
                HStack(spacing: 16) {
                    Logo(size: 66)
                    VStack(alignment: .leading, spacing: 4) {
                        Face.solid.text("Tact VPN", 25).foregroundColor(Look.text.color).lineLimit(1).minimumScaleFactor(0.6)
                        Text(T("Связь на высоких скоростях", "Connectivity at high speed")).letters(12, row: 1.45).ink(Look.muted).fixedSize(horizontal: false, vertical: true)
                    }
                }
                .padding(.horizontal, 14).padding(.vertical, 16)
            }
            Panel { Fact(title: T("Версия", "Version"), note: T("\(version.0), сборка \(version.1)", "\(version.0), build \(version.1)"), line: false) }
            Panel { Prose(text: Texts.key, size: 12, ink: Look.muted, place: EdgeInsets(top: 12, leading: 14, bottom: 12, trailing: 14)) }
            Spacer(minLength: 0)
            Panel { Way(title: T("Для специалистов", "For specialists"), note: T("Ход подключения и проверки", "Connection steps and checks"), line: false) { shell.go(.special) } }
        }
    }
}

struct SpecialPage: View {
    let now: Now
    @EnvironmentObject private var shell: Shell
    var body: some View {
        let model = now.model, told = model.topic == .access && !model.message.isEmpty
        SubPage(title: T("Для специалистов", "For specialists")) {
            Panel {
                Prose(text: T("Эти настройки нужны, только если о них попросила поддержка.", "You need these settings only if support asks for them."), size: 12, ink: Look.muted,
                      place: EdgeInsets(top: 12, leading: 14, bottom: 12, trailing: 14))
            }
            Panel {
                Heading(T("Проверки", "Checks"))
                Way(title: T("Ход подключения", "Connection steps"), note: now.progress) { shell.open(.steps) }
                Deed(title: T("Обычный доступ Tact VPN", "Normal Tact VPN access"), note: told ? model.message : T("Спросить у сервиса, открыт ли доступ", "Ask the service whether access is open"),
                     tone: told ? (model.good ? Look.mint : Look.coral) : Look.muted, word: model.busy ? T("Проверяем", "Checking") : T("Проверить", "Check")) { Task { await model.checkAccess() } }
                    .disabled(model.busy || !now.entered)
            }
            Panel {
                Heading(T("Техническая строка", "Technical line"))
                Prose(text: model.diagnostics.isEmpty ? T("Появится, когда VPN включён", "Appears while the VPN is on") : model.diagnostics, ink: model.diagnostics.isEmpty ? Look.muted : Look.text)
                    .monospacedDigit().textSelection(.enabled)
            }
        }
    }
}

struct InvitePage: View {
    let now: Now
    @EnvironmentObject private var shell: Shell
    var body: some View {
        let model = now.model
        SubPage(title: T("Пригласить друга", "Invite a friend")) {
            Panel {
                VStack(spacing: 0) {
                    Prose(text: T("Покажите код другу: откроется страница, где можно скачать приложение.", "Show this code to a friend: it opens the page where they can download the app."), place: EdgeInsets())
                    if let invitation = model.invitation {
                        Look.text.color.frame(width: 232, height: 232).overlay {
                            if let code = Code.picture(invitation.link) { Image(decorative: code, scale: 1).interpolation(.none).resizable().frame(width: 212, height: 212) }
                        }
                        .accessibilityElement(children: .ignore).accessibilityLabel(T("QR-код со ссылкой-приглашением", "QR code with the invitation link")).accessibilityAddTraits(.isImage).padding(.vertical, 16)
                        Button(shell.copied == "link" ? T("Скопировано", "Copied") : T("Скопировать ссылку", "Copy link")) { shell.copy(invitation.link, "link") }.buttonStyle(Key(kind: .go))
                        Text(T("В общем пуле осталось приглашений: \(invitation.left)", "Invitations left in the shared pool: \(invitation.left)")).letters(12, row: 1.45).ink(Look.muted).multilineTextAlignment(.center).padding(.top, 12)
                    } else if model.topic == .link, !model.message.isEmpty {
                        Prose(text: model.message, ink: Look.coral, place: EdgeInsets(top: 16, leading: 0, bottom: 16, trailing: 0))
                        Button(T("Попробовать снова", "Try again")) { Task { await model.invite() } }.buttonStyle(Key())
                    } else {
                        Text(T("Готовим ссылку…", "Preparing the link…")).letters(13, row: 1.45).ink(Look.muted).frame(maxWidth: .infinity, minHeight: 232).padding(.vertical, 16)
                    }
                }
                .padding(EdgeInsets(top: 14, leading: 14, bottom: 16, trailing: 14))
            }
        }
        .task { await model.invite() }
    }
}

/// A QR code in the colours of the look.
enum Code {
    static func picture(_ text: String) -> CGImage? {
        let code = CIFilter.qrCodeGenerator(), ink = CIFilter.falseColor()
        code.message = Data(text.utf8); code.correctionLevel = "M"
        ink.inputImage = code.outputImage
        ink.color0 = CIColor(red: Look.background.red, green: Look.background.green, blue: Look.background.blue)
        ink.color1 = CIColor(red: Look.text.red, green: Look.text.green, blue: Look.text.blue)
        // Sixteen dots for a square of the code: its edges stay sharp whatever smooths the picture on its way to the screen.
        guard let large = ink.outputImage?.samplingNearest().transformed(by: CGAffineTransform(scaleX: 16, y: 16)) else { return nil }
        return CIContext().createCGImage(large, from: large.extent)
    }
}

/// The small sign of a QR code on the card of the settings.
struct SmallCode: View {
    /// Fifteen rows of small squares; the three corners are drawn by themselves.
    private static let rows: [UInt16] = [0x100, 0x100, 0x100, 0xc0, 0x100, 0x100, 0x1bf0, 0x30f5, 0x1ace, 0xf5, 0x15e, 0xb2, 0x1bd, 0xc3, 0x64]
    var body: some View {
        Canvas { board, size in
            let one = size.width / 102, amber = GraphicsContext.Shading.color(Look.amber.color)
            var part = board, squares = Path()
            part.scaleBy(x: one, y: one); part.translateBy(x: 6, y: 6)
            for (y, row) in SmallCode.rows.enumerated() { for x in 0..<15 where row >> UInt16(14 - x) & 1 == 1 { squares.addRect(CGRect(x: x * 6, y: y * 6, width: 6, height: 6)) } }
            part.fill(squares, with: amber)
            part.fill(Sign.path("M0 0h30v30h-30zM5 5v20h20v-20zM10 10h10v10h-10zM60 0h30v30h-30zM65 5v20h20v-20zM70 10h10v10h-10zM0 60h30v30h-30zM5 65v20h20v-20zM10 70h10v10h-10z"),
                      with: amber, style: FillStyle(eoFill: true))
            part.stroke(Sign.path("M-5 14V-5H14M76-5H95V14M95 76V95H76M14 95H-5V76"), with: amber, lineWidth: 1 / one)
        }
        .accessibilityHidden(true)
    }
}
