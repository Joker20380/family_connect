import SwiftUI
#if os(iOS)
import UIKit
#else
import AppKit
#endif

/// What the window itself remembers: its page, the sheet over it, how it looks. Nothing here touches the VPN.
@MainActor final class Shell: ObservableObject {
    enum Page { case home, chats, route, settings, access, connection, view, help, about, special, invite
        static let tabs = [Page.home, .chats, .route, .settings]
        /// The section of the menu a page belongs to.
        var tab: Page { Page.tabs.contains(self) ? self : .settings }
        var back: Page { self == .special ? .about : .settings }
    }
    enum Sheet: Hashable { case server, mode, enter, failure, steps, limits
        #if os(macOS)
        case save, quit
        #endif
    }

    @Published private(set) var page = Page.home
    @Published private(set) var sheet: Sheet?
    /// The list that is open over the two fields of the simple mode.
    @Published var list: Sheet?
    @Published private(set) var simple: Bool
    @Published private(set) var motion: Bool
    @Published private(set) var tongue: Tongue
    @Published private(set) var winding = Winding()
    @Published private(set) var steps = Steps()
    /// The button that has just copied something says so for a moment.
    @Published private(set) var copied = ""
    /// What is written in the field of the invitation.
    @Published var code = ""
    /// The keyboard is open on a page: the menu makes room for it.
    @Published var typing = false
    /// The owner has allowed the maps to show where this device is. Only this word is kept, never the place.
    @Published private(set) var place: Bool
    #if os(macOS)
    /// Closes the window after its question.
    var leave: (() -> Void)?
    #endif
    /// The system asks for less movement.
    var calm = false { didSet { if calm { rest() } } }
    var moves: Bool { motion && !calm }

    private let settings: SettingsStore
    init(settings: SettingsStore = DefaultsSettings()) {
        self.settings = settings
        simple = settings.string("view") == "simple"
        motion = settings.string("motion") != "off"
        tongue = Tongue(rawValue: settings.string("language") ?? "") ?? .system
        place = settings.string("place") == "yes"
        Words.russian = tongue.russian
    }

    func go(_ next: Page) { sheet = nil; list = nil; typing = false; if page != next { page = next } }
    func open(_ next: Sheet?) { list = nil; if sheet != next { sheet = next } }
    func view(simple next: Bool) { settings.set(next ? "simple" : "full", for: "view"); simple = next; go(next ? .home : page) }
    func move(_ next: Bool) { settings.set(next ? "on" : "off", for: "motion"); motion = next; if !next { rest() } }
    func speak(_ next: Tongue) { settings.set(next == .system ? nil : next.rawValue, for: "language"); Words.russian = next.russian; tongue = next }
    func show(place next: Bool) { settings.set(next ? "yes" : nil, for: "place"); place = next }

    /// Movement begins with a press only, and it ends by itself.
    func connecting() { if moves { winding.start(Date()); steps.march = Date() } }
    func ending() { winding.finish(Date()) }
    func wave() { if moves { steps.wave = Date() } }
    private func rest() { winding.end(Date()); steps = Steps() }

    func copy(_ text: String, _ mark: String) {
        Clip.text = text; copied = mark
        Task { [weak self] in
            try? await Task.sleep(nanoseconds: 2_400_000_000)
            if self?.copied == mark { self?.copied = "" }
        }
    }
}

/// The clipboard of the system.
enum Clip {
    #if os(iOS)
    static var text: String? {
        get { UIPasteboard.general.string }
        set { UIPasteboard.general.string = newValue }
    }
    #else
    static var text: String? {
        get { NSPasteboard.general.string(forType: .string) }
        set { NSPasteboard.general.clearContents(); if let newValue = newValue { NSPasteboard.general.setString(newValue, forType: .string) } }
    }
    #endif
}

/// Places outside of the application that it opens after a press.
enum Outside {
    static let support = URL(string: "https://t.me/connectfamily_bot")!
    #if os(iOS)
    static var settings: URL { URL(string: UIApplication.openSettingsURLString)! }
    /// Where the owner allows the place after a refusal.
    static var place: URL { settings }
    static let system = "iPhone"
    #else
    static let settings = URL(string: "x-apple.systempreferences:com.apple.preference.network")!
    /// Where the owner allows the place after a refusal.
    static let place = URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_LocationServices")!
    static let system = "Mac"
    #endif
}

/// What the window shows about the VPN.
enum Stand { case off, connecting, restoring, disconnecting, connected, failed, offline, closed, asking
    var busy: Bool { self == .connecting || self == .restoring || self == .disconnecting }
}

/// Everything the pages say about the VPN, in words and signs.
@MainActor struct Now {
    let model: AppModel, signals: Signals, locator: Locator, shell: Shell

    var stand: Stand { model.stand(offline: signals.offline) }
    var ink: Tint {
        switch stand { case .connected: return Look.mint; case .failed: return Look.coral; case .offline, .asking: return Look.muted; default: return Look.amber }
    }
    /// The access is there: a server and a protocol can be shown.
    var entered: Bool { stand != .closed && stand != .asking }
    var sign: RouteSign {
        switch stand {
        case .connected: return .connected
        case .connecting, .restoring: return .connecting
        case .failed: return .failed
        case .offline: return .offline
        case .closed, .asking: return .closed
        default: return .off
        }
    }
    /// MESH is served from Amsterdam. Where the server of an activation file stands, nobody has told: the application does not guess.
    var mesh: Bool { model.mode == "mesh" }
    var place: Earth.Place? { mesh ? Earth.amsterdam : nil }
    var server: String { mesh ? T("Амстердам", "Amsterdam") : T("Сервер из файла", "From the file") }
    var load: ServerLoad? { mesh && !signals.offline ? signals.load : nil }
    /// The load as it is shown: an estimate is marked, and what is not known is a dash.
    var percent: (text: String, ink: Tint) {
        guard let load = load, let number = load.number else { return ("—", Look.muted) }
        return ((load.estimated ? "≈" : "") + "\(number)%", load.high ? Look.hot : Look.load)
    }
    /// The protocol can be changed now.
    var free: Bool { entered && !model.busy && (model.idle || stand == .connected) }

    var title: String {
        switch stand {
        case .off: return T("VPN выключен", "VPN is off")
        case .connecting: return T("Подключение", "Connecting")
        case .restoring: return T("Восстанавливаем", "Reconnecting")
        case .disconnecting: return T("Отключение", "Disconnecting")
        case .connected: return T("VPN включён", "VPN is on")
        case .failed: return broken ? T("VPN отключился", "VPN has stopped") : T("Не подключилось", "Not connected")
        case .offline: return T("Нет интернета", "No internet")
        case .closed: return T("Нужно приглашение", "Invitation needed")
        case .asking: return T("Проверяем", "Checking")
        }
    }
    /// The session had been working before it ended.
    private var broken: Bool { model.failure?.stage == "on" }
    private var told: String { model.topic == .access ? model.message : "" }
    var note: String {
        switch stand {
        case .off: return T("Приложения выходят в сеть напрямую", "Apps go online directly")
        case .connecting: return model.stageLine.isEmpty ? T("Чтобы отменить, нажмите ещё раз", "Press again to cancel") : model.stageLine
        case .restoring, .disconnecting: return T("Подождите несколько секунд", "Wait a few seconds")
        case .connected:
            return model.session.fallback ? T("HTTP/3 не подключился, работаем через HTTP/2", "HTTP/3 did not connect, running over HTTP/2")
                : T("Связь проверена, протокол \(Texts.modeName(model.running))", "Connection checked, protocol \(Texts.modeName(model.running))")
        case .failed: return model.failure.map(Texts.brief) ?? ""
        case .offline: return Texts.offline.note
        case .closed: return told.isEmpty ? T("Введите код или вставьте ссылку, которую вам прислали", "Enter the code or paste the link you were sent") : told
        case .asking: return T("Спрашиваем сервис Tact VPN", "Asking the Tact VPN service")
        }
    }
    /// The same in the simple mode: large letters, few words.
    var easy: (title: String, hint: String) {
        switch stand {
        case .off: return (title, T("Нажмите на круг, чтобы подключить", "Press the circle to connect"))
        case .connecting: return (T("Подключаем VPN", "Connecting"), T("Подождите несколько секунд", "Wait a few seconds"))
        case .connected: return (title, T("Всё работает. Можно открывать другие приложения", "Everything works. You can open other apps"))
        case .failed: return (broken ? title : T("Не получилось", "It did not work"), T("Нажмите на круг ещё раз. Если не поможет, позвоните тому, кто вас пригласил", "Press the circle again. If it does not help, call the person who invited you"))
        case .offline: return (title, Texts.offline.hint)
        case .closed: return (title, T("Введите код или ссылку, которую вам прислали", "Enter the code or the link you were sent"))
        default: return (title, note)
        }
    }
    /// What the round button shows and says.
    func face(simple: Bool, large: Bool) -> WheelFace {
        var face = WheelFace(simple: simple, large: large, on: stand == .connected, busy: stand.busy, lit: entered ? Wheel.lit(load?.percent) : 0, hot: load?.high == true)
        if stand == .connected { face.mark = .closed } else if stand == .failed { face.mark = .cross } else if stand == .offline { face.mark = .noNetwork }
        if stand == .closed { face.first = T("ПОЛУЧИТЬ", "GET"); face.second = T("ДОСТУП", "ACCESS"); face.phrase = true; return face }
        let word: (String, String)
        switch stand {
        case .connected: word = ("ON", T("ОТКЛЮЧИТЬ", "DISCONNECT"))
        case .connecting, .restoring: word = ("…", simple ? T("ОТМЕНИТЬ", "CANCEL") : T("ПОДКЛЮЧАЕМ", "CONNECTING"))
        case .disconnecting: word = ("…", simple ? T("ПОДОЖДИТЕ", "WAIT") : T("ОТКЛЮЧАЕМ", "STOPPING"))
        case .asking: word = ("…", simple ? T("ПОДОЖДИТЕ", "WAIT") : T("ПРОВЕРЯЕМ", "CHECKING"))
        case .failed: word = ("OFF", T("ПОВТОРИТЬ", "TRY AGAIN"))
        case .offline: word = ("OFF", T("НЕТ СЕТИ", "NO NETWORK"))
        default: word = ("OFF", T("ПОДКЛЮЧИТЬ", "CONNECT"))
        }
        if simple { face.first = word.1 } else { face.first = word.0; face.second = word.1 }
        return face
    }
    /// What a press of the round button does, for those who hear it.
    var action: String {
        switch stand {
        case .closed: return T("Получить доступ", "Get access")
        case .failed: return T("Попробовать снова", "Try again")
        case .restoring: return T("Отключить", "Disconnect")
        case .disconnecting, .asking: return T("Подождите", "Wait")
        case .connecting: return T("Отменить подключение", "Cancel connection")
        default: return model.actionTitle
        }
    }
    func press() {
        switch stand {
        case .off, .failed, .offline: shell.connecting(); Task { await model.connect() }
        case .connecting, .connected, .restoring: shell.ending(); model.disconnect()
        case .closed: shell.open(.enter)
        case .disconnecting, .asking: break
        }
    }
    /// Takes a protocol. One that has no activation file yet leads to the page where it is loaded.
    func choose(_ mode: String) {
        shell.open(nil)
        guard model.ready.contains(mode) else { shell.go(.connection); return }
        if mode != model.mode, !model.idle { shell.connecting() }
        Task { await model.choose(mode) }
    }
    func protocolNote(_ mode: String) -> String {
        guard model.ready.contains(mode) else { return T("Нужен файл активации", "Needs an activation file") }
        switch mode {
        case "http2": return T("Выглядит как обычный сайт", "Looks like an ordinary website")
        case "http3": return T("Быстрее HTTP/2, но не в каждой сети", "Faster than HTTP/2, but not on every network")
        default: return T("Работает сразу, файл не нужен", "Works at once, no file needed")
        }
    }
    /// What the map and the globe show, in words.
    var sight: String {
        switch stand {
        case .connected: return T("\(server): устройство соединено.", "\(server): the device is connected.")
        case .connecting, .restoring: return T("Подключаемся: \(server).", "Connecting: \(server).")
        case .failed: return T("\(server): не соединилось.", "\(server): could not connect.")
        case .offline: return T("Выбран \(server). Интернета нет.", "Chosen: \(server). There is no internet.")
        case .closed, .asking: return T("Доступа пока нет.", "There is no access yet.")
        default: return T("Выбран \(server). VPN выключен.", "Chosen: \(server). The VPN is off.")
        }
    }
    /// How strong the radio is. The system of the iPhone does not tell it to applications.
    var signal: String { signals.signal.map { ($0 < 0 ? "−" : "") + "\(abs($0))\u{a0}" + T("дБм", "dBm") } ?? "—" }
    var kind: String {
        switch signals.net {
        case .wifi: return "Wi-Fi"
        case .cable: return T("Кабель", "Cable")
        case .mobile: return T("Мобильная", "Mobile")
        case .none: return T("Нет сети", "None")
        case .unknown: return "—"
        }
    }

    static func speed(_ value: Double) -> String {
        value < 1000 ? "\(Int(value.rounded()))\u{a0}" + T("КБ/с", "KB/s") : number(value / 1024) + "\u{a0}" + T("МБ/с", "MB/s")
    }
    static func number(_ value: Double) -> String { String(format: "%.1f", value).replacingOccurrences(of: ".", with: T(",", ".")) }
    private static func written(_ at: Date, _ pattern: String) -> String {
        let format = DateFormatter()
        format.locale = Locale(identifier: T("ru_RU", "en_GB")); format.dateFormat = pattern
        return format.string(from: at)
    }
    static func clock(_ at: Date) -> String { Calendar.current.isDateInToday(at) ? T("Сегодня, ", "Today, ") + written(at, "HH:mm") : written(at, "d MMMM, HH:mm") }
    static func checked(_ at: Date) -> String {
        Calendar.current.isDateInToday(at) ? T("Проверено сегодня в ", "Checked today at ") + written(at, "HH:mm") + "." : T("Проверено ", "Checked ") + written(at, "d MMMM, HH:mm") + "."
    }
}

/// Gives a page everything it shows and draws it again when something of that changes.
struct Watch<Content: View>: View {
    @EnvironmentObject private var model: AppModel
    @EnvironmentObject private var signals: Signals
    @EnvironmentObject private var locator: Locator
    @EnvironmentObject private var shell: Shell
    @ViewBuilder let content: (Now) -> Content
    var body: some View { content(Now(model: model, signals: signals, locator: locator, shell: shell)) }
}
