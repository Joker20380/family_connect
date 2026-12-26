import SwiftUI
import UniformTypeIdentifiers

/// A window over the page: from below on a standing phone, from the right on a lying one.
struct SheetLayer: View {
    let now: Now, sheet: Shell.Sheet
    @EnvironmentObject private var shell: Shell
    @Environment(\.room) private var room
    private func close() { shell.open(nil) }

    var body: some View {
        ZStack(alignment: room.lying ? .trailing : .bottom) {
            Look.background.thin(0.8).color.padding(-600).contentShape(Rectangle()).onTapGesture(perform: close).accessibilityHidden(true)
            panel.frame(maxWidth: room.lying ? min(440, room.size.width) : .infinity, maxHeight: room.lying ? .infinity : max(200, room.size.height - 40), alignment: .bottom)
                .accessibilityElement(children: .contain).accessibilityAddTraits(.isModal).accessibilityAction(.escape, close)
        }
    }
    private var panel: some View {
        let (title, lead) = words
        return Fitting(full: room.lying) {
            VStack(alignment: .leading, spacing: 0) {
                HStack(alignment: .top, spacing: 12) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(title).letters(17, row: 1.35, large: 32).ink(Look.amber).accessibilityAddTraits(.isHeader)
                        if !lead.isEmpty { Text(lead).letters(12, row: 1.45).ink(Look.muted) }
                    }
                    .fixedSize(horizontal: false, vertical: true).frame(maxWidth: .infinity, alignment: .leading)
                    Button(action: close) { Icon(code: Look.close, ink: Look.muted, size: 20, width: 1.2).frame(width: 48, height: 48).contentShape(Rectangle()) }
                        .buttonStyle(Press()).accessibilityLabel(T("Закрыть", "Close")).keyboardShortcut(.cancelAction).padding(.vertical, -8)
                }
                .padding(EdgeInsets(top: 14, leading: 14, bottom: 10, trailing: 4))
                content
            }
            .padding(.bottom, 16)
        }
        .framed().overlay(alignment: room.lying ? .leading : .top) { Rectangle().fill(Look.amber.color).frame(width: room.lying ? 1 : nil, height: room.lying ? nil : 1) }
    }
    private var words: (String, String) {
        switch sheet {
        case .server: return (T("Сервер", "Server"), now.mesh ? T("Сервер назначает сервис Tact VPN.", "The Tact VPN service assigns the server.") : T("Сервер задаёт файл активации.", "The activation file sets the server."))
        case .mode: return (T("Протокол подключения", "Connection protocol"), now.free ? T("Обычно хватает MESH.", "MESH is usually enough.") : T("Подождите, пока подключение закончится.", "Wait until the connection is finished."))
        case .enter: return (T("Приглашение", "Invitation"), "")
        case .failure: return (T("Последняя неудача", "Last failure"), now.model.failure.map { Now.clock($0.at) } ?? "")
        case .steps: return (T("Ход подключения", "Connection steps"), now.progress)
        case .limits: return (T("Ограничения", "Limitations"), T("Что важно знать про \(Texts.product)", "What to know about \(Texts.product)"))
        #if os(macOS)
        case .save: return (Texts.diagnostics.title, "")
        case .quit: return (T("Закрыть окно?", "Close the window?"), "")
        #endif
        }
    }

    @ViewBuilder private var content: some View {
        switch sheet {
        case .server:
            Rule()
            Choice(title: now.server, note: loadWords, chosen: true, line: false, high: 62, load: now.load) { close(); shell.wave() }
            Rule()
        case .mode:
            Rule()
            ForEach(now.model.offered, id: \.self) { mode in
                Choice(title: Texts.modeName(mode), note: now.protocolNote(mode), chosen: mode == now.model.mode, line: mode != now.model.offered.first, high: 60) { now.choose(mode) }.disabled(!now.free)
            }
            Rule()
        case .enter:
            VStack(alignment: .leading, spacing: 14) {
                Prose(text: Texts.enter, place: EdgeInsets())
                Entry(now: now, kind: .go)
                if now.model.topic == .access, !now.model.message.isEmpty { Prose(text: now.model.message, ink: Look.coral, place: EdgeInsets()).accessibilityIdentifier("activation-message") }
                Prose(text: T("Приглашение выдаёт участник Tact VPN. Один код активирует одно устройство.", "A member of Tact VPN gives the invitation. One code activates one device."), size: 12, ink: Look.muted, place: EdgeInsets())
            }
            .padding(.horizontal, 14)
        case .failure: failure
        case .steps: steps
        case .limits:
            VStack(alignment: .leading, spacing: 10) { ForEach(Texts.limits, id: \.self) { Prose(text: $0, place: EdgeInsets()) } }.padding(.horizontal, 14)
        #if os(macOS)
        case .save: Saving(report: now.report)
        case .quit:
            VStack(spacing: 10) {
                Prose(text: Texts.closing, place: EdgeInsets(top: 0, leading: 0, bottom: 6, trailing: 0))
                Button(T("Закрыть окно", "Close the window")) { shell.leave?() }.buttonStyle(Key(kind: .go))
                Button(T("Остаться", "Stay"), action: close).buttonStyle(Key())
            }
            .padding(.horizontal, 14)
        #endif
        }
    }
    private var loadWords: String {
        guard now.mesh else { return T("Его адрес записан в файле \(Texts.modeName(now.model.mode))", "Its address is in the \(Texts.modeName(now.model.mode)) file") }
        return now.load?.number == nil ? T("нет данных о нагрузке", "no data about the load") : T("нагрузка ", "load ") + now.percent.text
    }

    @ViewBuilder private var failure: some View {
        if let failure = now.model.failure {
            VStack(spacing: 0) {
                line(T("Сервер", "Server"), failure.mode == "mesh" ? T("Амстердам", "Amsterdam") : T("Сервер из файла", "From the file"))
                line(T("Протокол", "Protocol"), Texts.modeName(failure.mode))
                line(T("Причина", "Reason"), failure.words())
                if !failure.stage.isEmpty { line(T("Последний шаг", "Last step"), Texts.step(failure.stage)) }
                if let code = failure.code { line(T("Код ошибки", "Error code"), code) }
            }
            .padding(.horizontal, 14)
            VStack(spacing: 10) {
                if now.model.offered.count > 1 { Button(T("Попробовать другой протокол", "Try another protocol")) { shell.open(.mode) }.buttonStyle(Key(kind: .go)) }
                #if os(macOS)
                Button(Texts.diagnostics.title) { shell.open(.save) }.buttonStyle(Key())
                #else
                ShareLink(item: now.report) { Text(Texts.diagnostics.title) }.buttonStyle(Key())
                #endif
            }
            .padding(EdgeInsets(top: 16, leading: 14, bottom: 0, trailing: 14))
        }
    }
    private func line(_ name: String, _ value: String) -> some View {
        VStack(spacing: 0) {
            Rule()
            let row = room.roomy ? AnyLayout(VStackLayout(alignment: .leading, spacing: 2)) : AnyLayout(HStackLayout(alignment: .firstTextBaseline, spacing: 14))
            row {
                Text(name).ink(Look.muted)
                Text(value).ink(Look.text).multilineTextAlignment(room.roomy ? .leading : .trailing).textSelection(.enabled).frame(maxWidth: .infinity, alignment: room.roomy ? .leading : .trailing)
            }
            .letters(13, row: 1.45).fixedSize(horizontal: false, vertical: true).frame(maxWidth: .infinity, alignment: .leading).padding(.vertical, 9)
        }
        .accessibilityElement(children: .combine)
    }
    private var steps: some View {
        VStack(spacing: 0) {
            ForEach(now.steps, id: \.name) { step in
                VStack(spacing: 0) {
                    Rule()
                    HStack(alignment: .firstTextBaseline, spacing: 14) {
                        Tag(kind: step.kind, text: step.name, tone: step.kind == .idle ? Look.muted : Look.text)
                        Spacer(minLength: 0)
                        Text(step.state).letters(12, row: 1.4).ink(step.kind == .bad ? Look.coral : step.kind == .warm ? Look.amber : step.kind == .good ? Look.mint : Look.muted)
                    }
                    .padding(.vertical, 9)
                }
                .accessibilityElement(children: .combine)
            }
        }
        .padding(.horizontal, 14)
    }
}

#if os(macOS)
/// The diagnostics become a file of the owner: the system asks where to keep it, and nothing is sent.
struct Saving: View {
    let report: String
    @EnvironmentObject private var shell: Shell
    @State private var choosing = false
    @State private var failed = false
    private struct Report: FileDocument {
        static let readableContentTypes = [UTType.plainText]
        let text: String
        init(_ text: String) { self.text = text }
        init(configuration: ReadConfiguration) throws { throw CocoaError(.featureUnsupported) }
        func fileWrapper(configuration: WriteConfiguration) throws -> FileWrapper { FileWrapper(regularFileWithContents: Data(text.utf8)) }
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            ForEach(Texts.saving, id: \.self) { Prose(text: $0, place: EdgeInsets()) }
            if failed { Prose(text: Texts.unsaved, ink: Look.coral, place: EdgeInsets()) }
            Button(T("Сохранить файл", "Save the file")) { choosing = true }.buttonStyle(Key(kind: .go)).padding(.top, 6)
            Button(T("Не сейчас", "Not now")) { shell.open(nil) }.buttonStyle(Key())
        }
        .padding(.horizontal, 14)
        .fileExporter(isPresented: $choosing, document: Report(report), contentType: .plainText, defaultFilename: T("Диагностика Tact VPN", "Tact VPN diagnostics")) { result in
            if case .success = result { shell.open(nil) } else { failed = true }
        }
    }
}
#endif

/// As high as its content; what does not fit goes up.
struct Fitting<Content: View>: View {
    /// Takes the whole height whatever is inside.
    var full = false
    @ViewBuilder let content: Content
    @State private var high: CGFloat?
    private struct High: PreferenceKey { static var defaultValue: CGFloat { 0 }; static func reduce(value: inout CGFloat, nextValue: () -> CGFloat) { value = max(value, nextValue()) } }
    var body: some View {
        let column = ScrollView(showsIndicators: false) {
            content.background { GeometryReader { box in Color.clear.preference(key: High.self, value: box.size.height) } }
        }
        .onPreferenceChange(High.self) { high = $0 }.frame(maxHeight: full ? .infinity : high)
        if #available(iOS 16.4, macOS 13.3, *) { column.scrollBounceBehavior(.basedOnSize) } else { column }
    }
}

extension Failure {
    /// The number that helps the person who looks into it.
    var code: String? {
        switch kind {
        case .session(let code): return "\(code)".replacingOccurrences(of: "-", with: "−")
        case .system(let code): return code.map { "\($0)".replacingOccurrences(of: "-", with: "−") }
        case .permission: return nil
        }
    }
}

extension Now {
    /// The beginning and the end of something long; both are enough to recognise it.
    static func short(_ text: String, _ first: Int, _ last: Int) -> String { text.count > first + last + 1 ? text.prefix(first) + "…" + text.suffix(last) : text }

    /// What became of every step of the present or the previous attempt.
    var steps: [(name: String, state: String, kind: Tag.Kind)] {
        let all = Texts.steps(model.reached.isEmpty ? model.mode : model.tried), at = all.firstIndex(of: model.reached), done = stand == .connected || model.reached == "on"
        return all.enumerated().map { index, stage in
            let name = Texts.step(stage)
            guard let at = at else { return (name, stand.busy ? (index == 0 ? T("сейчас", "now") : "") : T("не начинался", "not started"), stand.busy && index == 0 ? .warm : .idle) }
            if index < at || done { return (name, T("готово", "done"), .good) }
            if index > at { return (name, stand.busy ? "" : T("не дошло", "not reached"), .idle) }
            if stand == .failed { return (name, T("остановилось", "stopped here"), .bad) }
            return stand.busy ? (name, T("сейчас", "now"), .warm) : (name, T("прервано", "cancelled"), .idle)
        }
    }
    /// The same in one line.
    var progress: String {
        let steps = steps, all = steps.count, done = steps.filter { $0.kind == .good }.count
        if model.reached.isEmpty && !stand.busy { return T("Подключения ещё не было", "No connection yet") }
        if done == all { return stand == .connected ? T("\(all) шагов из \(all)", "\(all) of \(all) steps") : T("Прошлый раз: \(all) шагов из \(all)", "Last time: \(all) of \(all) steps") }
        if stand == .failed { return T("Остановилось на шаге \(done + 1) из \(all)", "Stopped at step \(done + 1) of \(all)") }
        return T("Шаг \(done + 1) из \(all)", "Step \(done + 1) of \(all)")
    }

    /// What support needs in order to understand a failure. No addresses, keys, invitations or place are in it.
    var report: String {
        let system = ProcessInfo.processInfo.operatingSystemVersion
        var lines = [T("Диагностика Tact VPN", "Tact VPN diagnostics"), T("Приложение: ", "App: ") + "\(Texts.product) \(model.version)",
                     T("Система: ", "System: ") + "\(system.majorVersion).\(system.minorVersion).\(system.patchVersion)"]
        if !model.device.isEmpty { lines.append(T("Номер устройства: ", "Device number: ") + model.device) }
        lines.append(T("Сеть: ", "Network: ") + kind)
        lines.append(T("Протокол: ", "Protocol: ") + Texts.modeName(model.running))
        lines.append(T("Состояние: ", "State: ") + title)
        lines.append(T("Ход подключения: ", "Connection steps: ") + progress)
        if !model.diagnostics.isEmpty { lines.append(T("Техническая строка: ", "Technical line: ") + model.diagnostics) }
        if let failure = model.failure {
            let parts = [Now.clock(failure.at), Texts.modeName(failure.mode), failure.words(), failure.stage.isEmpty ? "" : T("шаг \(failure.stage)", "step \(failure.stage)"), failure.code.map { T("код ", "code ") + $0 } ?? ""]
            lines.append(T("Последняя неудача: ", "Last failure: ") + parts.filter { !$0.isEmpty }.joined(separator: ", "))
        }
        return lines.joined(separator: "\n")
    }
}

// MARK: - The whole window

/// The page that is open, the menu, and a sheet over both of them.
struct TactView: View {
    @EnvironmentObject private var shell: Shell
    @Environment(\.dynamicTypeSize) private var type
    @Environment(\.accessibilityReduceMotion) private var calm
    #if os(iOS)
    @Environment(\.verticalSizeClass) private var height
    private var lying: Bool { height == .compact }
    #else
    private let lying = false
    #endif

    var body: some View {
        ZStack {
            Look.background.color.ignoresSafeArea()
            // The keyboard covers the main page, because the sheet above it moves up; the page with a field gives way itself.
            place { room in Frame().environment(\.room, room) }.ignoresSafeArea(.keyboard, edges: shell.page == .access ? [] : .bottom).accessibilityHidden(shell.sheet != nil)
            if let sheet = shell.sheet { place { room in Watch { SheetLayer(now: $0, sheet: sheet) }.environment(\.room, room) } }
        }
        .environment(\.textScale, Look.scale(type)).id(Words.russian).environment(\.locale, Locale(identifier: T("ru", "en"))).preferredColorScheme(.dark)
        .onAppear { shell.calm = calm }.onChange(of: calm) { shell.calm = $0 }
    }
    /// The part of the window where the frames may stand. On a tablet it is as wide as a large phone and stands in the middle.
    private func place<Content: View>(@ViewBuilder _ content: @escaping (Room) -> Content) -> some View {
        GeometryReader { box in
            let margins = Room.margins(box.safeAreaInsets, lying: lying), high = max(0, box.size.height - margins.top - margins.bottom), wide = max(0, box.size.width - margins.leading - margins.trailing)
            let size = CGSize(width: lying ? wide : min(wide, 440), height: lying ? high : min(high, 940))
            content(Room(size: size, lying: lying, scale: Look.scale(type))).frame(width: size.width, height: size.height)
                .padding(EdgeInsets(top: margins.top + (high - size.height) / 2, leading: margins.leading + (wide - size.width) / 2, bottom: 0, trailing: 0))
        }
    }

    /// The page with its menu. In the simple mode the main page needs no menu.
    private struct Frame: View {
        @EnvironmentObject private var shell: Shell
        @Environment(\.room) private var room
        var body: some View {
            if shell.simple && shell.page == .home { Watch { EasyPage(now: $0) } } else if room.lying {
                HStack(spacing: 12) { Sections(); pages.frame(maxWidth: .infinity) }
            } else {
                VStack(spacing: -1) { pages.frame(maxHeight: .infinity); if !shell.typing { Sections().zIndex(1) } }
            }
        }
        private var pages: some View {
            Watch { now in
                switch shell.page {
                case .home: HomePage(now: now)
                case .chats: ChatsPage()
                case .route: RoutePage(now: now)
                case .settings: SettingsPage(now: now)
                case .access: AccessPage(now: now)
                case .connection: ConnectionPage(now: now)
                case .view: ViewPage()
                case .help: HelpPage(now: now)
                case .about: AboutPage(now: now)
                case .special: SpecialPage(now: now)
                case .invite: InvitePage(now: now)
                }
            }
        }
    }
}

/// Everything the window works with. The real one asks the system and the service; a preview gives it fixtures.
@MainActor final class Tact: ObservableObject {
    let model: AppModel, shell: Shell, signals = Signals(), flow = Flow(), locator = Locator()
    init(model: AppModel? = nil, shell: Shell? = nil) { self.model = model ?? AppModel(); self.shell = shell ?? Shell() }
}

/// The window of a real application: it starts everything once and asks again while it is on screen.
struct Living: View {
    @ObservedObject var tact: Tact
    /// The window can be seen. While it cannot, nothing is asked.
    let seen: Bool
    @ObservedObject private var shell: Shell
    init(_ tact: Tact, seen: Bool) { self.tact = tact; self.seen = seen; shell = tact.shell }
    /// A page that shows the load is open.
    private var reading: Bool { seen && (shell.page == .home || shell.page == .route) }

    var body: some View {
        TactView().tact(tact)
            .task { await tact.model.launch() }
            .task {
                tact.signals.watch()
                if tact.shell.place { tact.locator.ask() }
            }
            .onChange(of: seen) { if $0 { Task { await tact.model.refreshTunnel() } } }
            .task(id: seen) {
                while seen, !Task.isCancelled {
                    await tact.model.poll(); tact.flow.count(tact.model.session)
                    try? await Task.sleep(nanoseconds: 1_000_000_000)
                }
            }
            .task(id: reading) {
                while reading, !Task.isCancelled { await tact.signals.ask(); try? await Task.sleep(nanoseconds: 15_000_000_000) }
            }
    }
}
extension View {
    @MainActor func tact(_ tact: Tact) -> some View {
        environmentObject(tact.model).environmentObject(tact.shell).environmentObject(tact.signals).environmentObject(tact.flow).environmentObject(tact.locator)
    }
}
