import Foundation
import NetworkExtension

/// One picture that a build takes of the real pages. Only the fixtures of the checks stand behind them: nothing is asked of the
/// system, the Keychain or the network, and the device key is made for the picture and thrown away.
struct Shot {
    enum VPN { case off, busy, on, fail, offline, new }
    let name: String
    var vpn = VPN.on, page = Shell.Page.home, sheet: Shell.Sheet?, list: Shell.Sheet?
    var simple = false, files = false, place = true, russian = true, load = 34.0
    /// Text twice as large; a phone that lies on its side.
    var large = false, lying = false

    static let all: [Shot] = [
        Shot(name: "home"), Shot(name: "home-off", vpn: .off), Shot(name: "home-busy", vpn: .busy), Shot(name: "home-fail", vpn: .fail), Shot(name: "home-offline", vpn: .offline),
        Shot(name: "home-new", vpn: .new), Shot(name: "home-hot", load: 91), Shot(name: "home-noplace", place: false),
        Shot(name: "easy", simple: true), Shot(name: "easy-off", vpn: .off, simple: true), Shot(name: "easy-busy", vpn: .busy, simple: true), Shot(name: "easy-fail", vpn: .fail, simple: true),
        Shot(name: "easy-offline", vpn: .offline, simple: true), Shot(name: "easy-new", vpn: .new, simple: true),
        Shot(name: "easy-server", list: .server, simple: true), Shot(name: "easy-mode", list: .mode, simple: true, files: true),
        Shot(name: "route", page: .route), Shot(name: "route-off", vpn: .off, page: .route), Shot(name: "route-busy", vpn: .busy, page: .route), Shot(name: "route-fail", vpn: .fail, page: .route),
        Shot(name: "route-offline", vpn: .offline, page: .route), Shot(name: "route-noplace", page: .route, place: false),
        Shot(name: "chats", page: .chats), Shot(name: "settings", page: .settings), Shot(name: "access", page: .access), Shot(name: "access-new", vpn: .new, page: .access),
        Shot(name: "connection", page: .connection), Shot(name: "connection-files", page: .connection, files: true), Shot(name: "view", page: .view), Shot(name: "help", page: .help),
        Shot(name: "help-fail", vpn: .fail, page: .help), Shot(name: "about", page: .about), Shot(name: "special", page: .special), Shot(name: "invite", page: .invite),
        Shot(name: "sheet-server", sheet: .server), Shot(name: "sheet-mode", sheet: .mode, files: true), Shot(name: "sheet-enter", vpn: .new, sheet: .enter), Shot(name: "sheet-failure", vpn: .fail, sheet: .failure),
        Shot(name: "sheet-steps", page: .special, sheet: .steps), Shot(name: "sheet-limits", page: .connection, sheet: .limits),
        Shot(name: "home-en", vpn: .off, russian: false), Shot(name: "easy-en", vpn: .off, simple: true, russian: false), Shot(name: "route-en", page: .route, russian: false),
        Shot(name: "chats-en", page: .chats, russian: false), Shot(name: "settings-en", page: .settings, russian: false), Shot(name: "access-en", page: .access, russian: false),
        Shot(name: "connection-en", page: .connection, russian: false), Shot(name: "view-en", page: .view, russian: false), Shot(name: "help-en", page: .help, russian: false),
        Shot(name: "special-en", page: .special, russian: false), Shot(name: "invite-en", page: .invite, russian: false),
        Shot(name: "home-large", vpn: .off, large: true), Shot(name: "home-fail-large", vpn: .fail, large: true), Shot(name: "easy-large", vpn: .off, simple: true, large: true),
        Shot(name: "route-large", page: .route, large: true), Shot(name: "settings-large", page: .settings, large: true), Shot(name: "connection-large", page: .connection, large: true),
        Shot(name: "help-large", page: .help, large: true), Shot(name: "sheet-mode-large", sheet: .mode, large: true),
        Shot(name: "home-lying", lying: true), Shot(name: "easy-lying", simple: true, lying: true), Shot(name: "easy-mode-lying", list: .mode, simple: true, lying: true),
        Shot(name: "route-lying", page: .route, lying: true), Shot(name: "chats-lying", page: .chats, lying: true), Shot(name: "settings-lying", page: .settings, lying: true),
        Shot(name: "access-lying", page: .access, lying: true), Shot(name: "sheet-mode-lying", vpn: .fail, sheet: .mode, lying: true),
    ]

    static func load(_ percent: Double) -> ServerLoad? {
        ServerLoad(Data(#"{"schema":1,"gateways":{"nl":{"country":"nl","observed_at":\#(Date().timeIntervalSince1970),"cpu_percent":5,"rx_mbps":\#(percent),"tx_mbps":5,"capacity_mbps":100}}}"#.utf8), place: "nl", now: Date())
    }

    /// Everything the window works with, brought into the state of this picture the way the owner would bring it there.
    @MainActor func tact() async throws -> Tact {
        let driver = FixtureKeychain(), settings = FixtureSettings(), control = FixtureControl(), preferences = FixturePreferences(), store = try ProductTests.vault(driver)
        settings.values = ["language": russian ? "ru" : "en", "view": simple ? "simple" : "full", "motion": "off", "mode": "mesh"]
        if place { settings.values["place"] = "yes" }
        if vpn != .new {
            let identity = try ProductTests.identity()
            try store.create(.identity, identity)
            if files { try store.write(.http2, Data("record".utf8)); try store.write(.http3, Data("record".utf8)) }
            settings.values["activated"] = control.call(ControlQuestion(action: "describe", identity: identity)).device
        }
        control.script("status", FixtureControl.known)
        control.script("refer") { _ in ControlAnswer(ok: true, link: "https://185.251.89.19:8443/invite/#" + String(repeating: "7c04e1d9", count: 8), left: 487) }
        let tact = Tact(model: AppModel(control: control, preferences: preferences, provider: ProductTests.tunnel, settings: settings, store: { store }), shell: Shell(settings: settings)), model = tact.model
        await model.launch()
        if vpn == .busy || vpn == .on || vpn == .fail {
            await model.connect()
            guard let entry = preferences.entries.first else { throw SafeFailure(message: "no fixture configuration") }
            entry.information = Data(#"{"transport":"mesh","stage":"\#(vpn == .on ? "on" : "gateway")","reason":0,"source":"FRESH","fallback":false,"received":5242880,"sent":1048576}"#.utf8)
            entry.report(vpn == .on ? .connected : .connecting)
            await model.poll()
            if vpn == .fail {
                entry.reason = BridgeFailure(code: -10) as NSError; entry.report(.disconnected)
                for _ in 0..<200 where !model.failed { try? await Task.sleep(nanoseconds: 10_000_000) }
            }
        }
        if page == .access, vpn != .new { await model.checkAccess() }
        if page == .invite { await model.invite() }
        #if os(macOS)
        let signal: Int? = vpn == .offline ? nil : -52
        #else
        let signal: Int? = nil      // An iPhone tells no application how strong its signal is.
        #endif
        tact.signals.pretend(net: vpn == .offline ? .none : .wifi, load: Shot.load(load), battery: 82, signal: signal)
        if vpn == .on { tact.flow.pretend(down: 236, up: 40) }
        if place { tact.locator.pretend(Earth.at(69, 41)) }
        tact.shell.go(page)
        if let sheet = sheet { tact.shell.open(sheet) }
        tact.shell.list = list
        return tact
    }
}
