import Foundation
import NetworkExtension
import Combine

@MainActor protocol VPNEntry: AnyObject {
    var provider: String? { get }
    var configuration: [String: Any]? { get }
    var status: NEVPNStatus { get }
    func configure(_ plan: TunnelPlan, provider: String)
    func save() async throws
    func reload() async throws
    func start() throws
    func stop()
    func observe(_ update: @escaping () -> Void)
    func lastError() async -> Error?
    func info() async -> Data?
}

@MainActor protocol VPNPreferences {
    func load() async throws -> [VPNEntry]
    func make() -> VPNEntry
}

/// Small values that are not secrets: the chosen mode and which device was activated.
protocol SettingsStore: AnyObject {
    func string(_ key: String) -> String?
    func set(_ value: String?, for key: String)
}

final class DefaultsSettings: SettingsStore {
    func string(_ key: String) -> String? { UserDefaults.standard.string(forKey: "fc." + key) }
    func set(_ value: String?, for key: String) {
        if let value = value { UserDefaults.standard.set(value, forKey: "fc." + key) }
        else { UserDefaults.standard.removeObject(forKey: "fc." + key) }
    }
}

/// Resumes a continuation once, whichever of its callers comes first. Callers come
/// from different queues; the lock is what makes that safe.
final class Once<Value>: @unchecked Sendable {
    private let lock = NSLock()
    private var body: ((Value) -> Void)?
    init(_ body: @escaping (Value) -> Void) { self.body = body }
    func fire(_ value: Value) {
        lock.lock(); let first = body; body = nil; lock.unlock()
        first?(value)
    }
}

@MainActor final class SystemVPNEntry: VPNEntry {
    private let manager: NETunnelProviderManager
    private var observation: NSObjectProtocol?
    init(_ manager: NETunnelProviderManager) { self.manager = manager }
    deinit { if let observation = observation { NotificationCenter.default.removeObserver(observation) } }
    var provider: String? { (manager.protocolConfiguration as? NETunnelProviderProtocol)?.providerBundleIdentifier }
    var configuration: [String: Any]? { (manager.protocolConfiguration as? NETunnelProviderProtocol)?.providerConfiguration }
    var status: NEVPNStatus { manager.connection.status }
    func configure(_ plan: TunnelPlan, provider: String) {
        let settings = NETunnelProviderProtocol()
        settings.providerBundleIdentifier = provider
        settings.providerConfiguration = plan.configuration
        settings.serverAddress = "Tact VPN"
        settings.includeAllNetworks = false; settings.enforceRoutes = false
        #if os(macOS)
        // A session does not outlive the sleep of the computer: its connections are gone
        // when it wakes. The system ends the VPN instead of leaving a tunnel that carries nothing.
        settings.disconnectOnSleep = true
        #endif
        manager.protocolConfiguration = settings
        manager.localizedDescription = "Tact VPN"
        manager.isEnabled = true; manager.isOnDemandEnabled = false; manager.onDemandRules = []
    }
    func save() async throws {
        try await withCheckedThrowingContinuation { (reply: CheckedContinuation<Void, Error>) in
            manager.saveToPreferences { error in if let error = error { reply.resume(throwing: error) } else { reply.resume() } }
        }
    }
    func reload() async throws {
        try await withCheckedThrowingContinuation { (reply: CheckedContinuation<Void, Error>) in
            manager.loadFromPreferences { error in if let error = error { reply.resume(throwing: error) } else { reply.resume() } }
        }
    }
    func start() throws {
        guard let session = manager.connection as? NETunnelProviderSession else { throw SafeFailure(message: Texts.startRefused) }
        try session.startTunnel(options: nil)
    }
    func stop() { manager.connection.stopVPNTunnel() }
    func lastError() async -> Error? {
        await withCheckedContinuation { reply in
            manager.connection.fetchLastDisconnectError { reply.resume(returning: $0) }
        }
    }
    func info() async -> Data? {
        guard let session = manager.connection as? NETunnelProviderSession else { return nil }
        return await withCheckedContinuation { (reply: CheckedContinuation<Data?, Never>) in
            // A tunnel that is going away may never answer; the caller must not wait for it.
            let once = Once<Data?> { reply.resume(returning: $0) }
            do { try session.sendProviderMessage(Data([1])) { once.fire($0) } } catch { once.fire(nil) }
            DispatchQueue.global().asyncAfter(deadline: .now() + 2) { once.fire(nil) }
        }
    }
    func observe(_ update: @escaping () -> Void) {
        if let observation = observation { NotificationCenter.default.removeObserver(observation) }
        observation = NotificationCenter.default.addObserver(forName: .NEVPNStatusDidChange, object: manager.connection, queue: .main) { _ in
            Task { @MainActor in update() }
        }
    }
}

@MainActor struct SystemVPNPreferences: VPNPreferences {
    func load() async throws -> [VPNEntry] {
        let managers: [NETunnelProviderManager] = try await withCheckedThrowingContinuation { reply in
            NETunnelProviderManager.loadAllFromPreferences { managers, error in
                if let error = error { reply.resume(throwing: error) }
                else { reply.resume(returning: managers ?? []) }
            }
        }
        return managers.map { SystemVPNEntry($0) }
    }
    func make() -> VPNEntry { SystemVPNEntry(NETunnelProviderManager()) }
}

/// A connection that did not come up or broke: what can be told about it afterwards. It is kept in memory only.
struct Failure {
    /// The code of the session, a permission that was not given, or a refusal of the system with its code.
    enum Kind: Equatable { case session(Int), permission, system(Int?) }
    let kind: Kind, mode: String, at: Date
    /// The last step the session had reached.
    let stage: String
    /// The whole sentence, in the language that is chosen now.
    let words: () -> String
}

/// A link with which a friend gets access, and how many of them are left for everybody.
struct Invitation: Equatable { let link: String, left: Int }

/// The state of the application and everything the owner can ask it to do.
@MainActor final class AppModel: ObservableObject {
    enum Screen: Equatable { case loading, activation, main }
    /// What a message is about: every page shows only its own.
    enum Topic { case access, files, link, connection }

    @Published private(set) var screen: Screen = .loading
    @Published private(set) var busy = false
    /// Kept as words that are said anew, so a message follows the language of the application.
    @Published private var words: () -> String = { "" }
    var message: String { words() }
    @Published private(set) var topic = Topic.connection
    /// The message tells that something has worked.
    @Published private(set) var good = false
    /// The last connection that failed since the application was opened.
    @Published private(set) var failure: Failure?
    /// The last attempt failed, and nothing has been tried since.
    @Published private(set) var failed = false
    /// The configuration is being prepared: the owner has pressed the button, the system has not been asked yet.
    @Published private(set) var preparing = false
    /// The last step of the present or the previous attempt.
    @Published private(set) var reached = ""
    /// The protocol of that attempt.
    var tried: String { activeMode }
    /// When the service last said that the access is open.
    @Published private(set) var checked: Date?
    @Published private(set) var invitation: Invitation?
    @Published private(set) var inviting = false
    @Published private(set) var device = ""
    @Published private(set) var deviceCode = ""
    @Published private(set) var status: NEVPNStatus = .invalid
    /// The owner asked to connect and the system has not reported anything yet.
    @Published private(set) var starting = false
    @Published private(set) var session = SessionInfo.none
    @Published private(set) var ready: Set<String> = ["mesh"]
    @Published var mode: String { didSet { if mode != oldValue { settings.set(mode, for: "mode") } } }
    /// The modes the owner can choose from, in the order they are shown.
    let offered: [String]

    private let control: ControlChannel
    private let preferences: VPNPreferences
    private let store: () throws -> SecureStore
    private let settings: SettingsStore
    private let provider: String
    private var entry: VPNEntry?
    private var stoppedByOwner = false
    private var activeMode = "mesh"
    private var generation = 0
    /// How long a start may stay unanswered by the system, in nanoseconds.
    var startPatience: UInt64 = 8_000_000_000

    init(control: ControlChannel = NativeControl(), preferences: VPNPreferences? = nil, provider: String? = nil,
         settings: SettingsStore = DefaultsSettings(), store: @escaping () throws -> SecureStore = SecureStore.configured,
         offered: [String] = TunnelPlan.offered) {
        self.control = control; self.settings = settings; self.store = store
        self.preferences = preferences ?? SystemVPNPreferences()
        self.provider = provider ?? (Bundle.main.object(forInfoDictionaryKey: "FCTunnelBundleID") as? String ?? "")
        self.offered = offered.filter { TunnelPlan.modes.contains($0) }
        let saved = settings.string("mode") ?? "mesh"
        mode = self.offered.contains(saved) ? saved : "mesh"
    }
    var offersHTTP: Bool { offered.contains("http2") || offered.contains("http3") }

    private var resting: Bool { status == .disconnected || status == .invalid }
    var idle: Bool { resting && !starting }
    /// What the owner is told. The system calls a tunnel connected as soon as it is
    /// configured; the session behind it may still be coming up.
    private var shown: NEVPNStatus {
        if resting { return starting ? .connecting : .disconnected }
        return status == .connected && session.pending ? .connecting : status
    }
    var headline: String { Texts.headline(shown) }
    var stageLine: String { resting ? "" : Texts.stage(session, mode: activeMode) }
    var actionTitle: String { Texts.action(shown) }
    /// What the window shows about the VPN. `offline`: the device has no network at all.
    func stand(offline: Bool) -> Stand {
        switch screen {
        case .loading: return .asking
        case .activation: return busy ? .asking : .closed
        case .main: break
        }
        switch shown {
        case .connected: return .connected
        case .connecting: return .connecting
        case .reasserting: return .restoring
        case .disconnecting: return .disconnecting
        default: return preparing ? .connecting : offline ? .offline : failed ? .failed : .off
        }
    }
    /// The protocol that carries the session now, or the one that will.
    var running: String { resting || session.transport.isEmpty ? (resting ? mode : activeMode) : session.transport }
    var version: String {
        let (version, build) = SessionRequest.bundleVersion()
        return "\(version) (\(build))"
    }
    /// One technical line for the person who helps the owner. No addresses or keys.
    var diagnostics: String {
        guard !resting, !session.stage.isEmpty else { return "" }
        var parts = [T("этап \(session.stage)", "stage \(session.stage)")]
        if let detail = session.detail, !detail.isEmpty { parts.append(detail) }
        if let source = session.source, !source.isEmpty {
            parts.append(source == "FRESH" ? T("доступ получен сейчас", "access received now") : T("доступ из сохранённых данных", "access from stored data"))
        }
        if session.received > 0 || session.sent > 0 {
            parts.append(T("получено \(session.received / 1024) КБ, отправлено \(session.sent / 1024) КБ", "received \(session.received / 1024) KB, sent \(session.sent / 1024) KB"))
        }
        return parts.joined(separator: " · ")
    }

    private func tell(_ topic: Topic, good: Bool = false, _ words: @escaping () -> String) { self.topic = topic; self.good = good; self.words = words }
    private func hush() { words = { "" }; good = false }
    private func fail(_ kind: Failure.Kind, mode: String, _ words: @escaping () -> String) {
        tell(.connection, words)
        failure = Failure(kind: kind, mode: mode, at: Date(), stage: reached, words: words)
        failed = true
    }

    private func ask(_ question: ControlQuestion) async -> ControlAnswer {
        let channel = control
        return await withCheckedContinuation { reply in
            DispatchQueue.global(qos: .userInitiated).async { reply.resume(returning: channel.call(question)) }
        }
    }

    private func refreshModes(_ vault: SecureStore) {
        var available: Set<String> = ["mesh"]
        if offered.contains("http2"), (try? vault.read(.http2)) != nil { available.insert("http2") }
        if offered.contains("http3"), (try? vault.read(.http3)) != nil { available.insert("http3") }
        ready = available
    }

    /// Reads what is stored and decides which screen the owner sees first.
    func launch() async {
        do {
            let vault = try store()
            if let identity = try vault.read(.identity) {
                let described = await ask(ControlQuestion(action: "describe", identity: identity))
                guard described.ok, let reference = described.device, let code = described.code else {
                    throw SafeFailure(message: Texts.friends("identity_rejected"))
                }
                device = reference; deviceCode = code
                refreshModes(vault)
                if settings.string("activated") == reference {
                    screen = .main
                } else {
                    // The key outlives a reinstall, the note about activation does not.
                    screen = .activation
                    busy = true
                    let known = await ask(ControlQuestion(action: "status", identity: identity))
                    busy = false
                    if known.ok && known.active == true {
                        settings.set(reference, for: "activated")
                        screen = .main
                    }
                }
            } else {
                screen = .activation
            }
        } catch {
            tell(.access) { Texts.plain(error) }
            screen = .activation
        }
        await refreshTunnel()
    }

    func activate(_ invitation: String) async {
        guard !busy else { return }
        busy = true; defer { busy = false }
        hush()
        do {
            let vault = try store()
            var identity = try vault.read(.identity)
            if identity == nil {
                let created = await ask(ControlQuestion(action: "identity"))
                guard created.ok, let material = created.identity, material.count == StoredItem.identity.limit else {
                    throw SafeFailure(message: Texts.friends("identity_unavailable"))
                }
                try vault.create(.identity, material)
                identity = try vault.read(.identity)
            }
            guard let material = identity else { throw SafeFailure(message: Texts.friends("identity_unavailable")) }
            let answer = await ask(ControlQuestion(action: "activate", identity: material, invitation: invitation))
            guard answer.ok, let reference = answer.device, let code = answer.code else {
                tell(.access) { Texts.friends(answer.error ?? "service_unavailable") }
                return
            }
            device = reference; deviceCode = code
            settings.set(reference, for: "activated")
            refreshModes(vault)
            checked = Date()
            screen = .main
        } catch { tell(.access) { Texts.plain(error) } }
    }

    func checkAccess() async {
        guard !busy else { return }
        busy = true; defer { busy = false }
        hush()
        do {
            guard let identity = try store().read(.identity) else { screen = .activation; return }
            let answer = await ask(ControlQuestion(action: "status", identity: identity))
            guard answer.ok else { tell(.access) { Texts.friends(answer.error ?? "service_unavailable") }; return }
            if answer.active == true {
                checked = Date()
                tell(.access, good: true) { Texts.accessActive }
            } else {
                settings.set(nil, for: "activated")
                tell(.access) { answer.revoked == true ? Texts.accessRevoked : Texts.accessUnknown }
                screen = .activation
            }
        } catch { tell(.access) { Texts.plain(error) } }
    }

    /// Asks the service for a link for a friend. It is asked for once and is not stored anywhere.
    func invite() async {
        guard !inviting, invitation == nil else { return }
        inviting = true; defer { inviting = false }
        if topic == .link { hush() }
        do {
            guard let identity = try store().read(.identity) else { screen = .activation; return }
            let answer = await ask(ControlQuestion(action: "refer", identity: identity))
            guard answer.ok, let link = answer.link, let left = answer.left else { tell(.link) { Texts.friends(answer.error ?? "service_unavailable") }; return }
            invitation = Invitation(link: link, left: left)
        } catch { tell(.link) { Texts.plain(error) } }
    }

    /// Checks an activation file for HTTP/2 or HTTP/3 and stores what it grants.
    func importActivation(_ text: String) async {
        guard !busy, offersHTTP else { return }
        busy = true; defer { busy = false }
        hush()
        do {
            let vault = try store()
            guard let identity = try vault.read(.identity) else { screen = .activation; return }
            var question = ControlQuestion(action: "http-import", identity: identity, activation: text)
            question.http2 = try vault.read(.http2)
            question.http3 = try vault.read(.http3)
            let answer = await ask(question)
            guard answer.ok, let kind = answer.kind, let record = answer.record, kind == "http2" || kind == "http3", offered.contains(kind) else {
                tell(.files) { Texts.friends(answer.error ?? "activation_rejected") }
                return
            }
            try vault.write(kind == "http3" ? .http3 : .http2, record)
            refreshModes(vault)
            tell(.files, good: true) { Texts.fileStored(kind) }
        } catch { tell(.files) { Texts.plain(error) } }
    }

    func importFile(_ url: URL) async {
        let scoped = url.startAccessingSecurityScopedResource()
        defer { if scoped { url.stopAccessingSecurityScopedResource() } }
        guard let file = try? FileHandle(forReadingFrom: url) else { tell(.files) { Texts.fileRejected }; return }
        defer { try? file.close() }
        guard let data = try? file.read(upToCount: StoredItem.http2.limit + 1), !data.isEmpty, data.count <= StoredItem.http2.limit,
              let text = String(data: data, encoding: .utf8) else { tell(.files) { Texts.fileRejected }; return }
        await importActivation(text)
    }

    private func owned() async throws -> VPNEntry? {
        guard !provider.isEmpty else { throw SafeFailure(message: T("В сборке не указан идентификатор туннеля.", "This build does not name its tunnel.")) }
        return try await preferences.load().first { $0.provider == provider }
    }

    private func attach(_ found: VPNEntry) {
        entry = found; status = found.status
        found.observe { [weak self, weak found] in
            guard let self = self, let found = found, self.entry === found else { return }
            self.statusChanged(found)
        }
    }

    private func statusChanged(_ found: VPNEntry) {
        let previous = status
        status = found.status
        guard resting else {
            starting = false; failed = false
            if previous == .disconnected || previous == .invalid { reached = "" }
            // Ask at once what the session is doing, so the headline is not guessed.
            Task { @MainActor [weak self] in await self?.poll() }
            return
        }
        // A notification that repeats the resting state says nothing about a start in progress.
        guard !(previous == .disconnected || previous == .invalid) else { return }
        session = .none
        starting = false
        // The owner's stop explains one ending; a later session speaks for itself.
        let byOwner = stoppedByOwner
        stoppedByOwner = false
        if !byOwner { explain(found) { "" } }
    }

    /// Shows why the last session ended, if the system kept a reason.
    private func explain(_ found: VPNEntry, fallback: @escaping () -> String) {
        let token = generation
        Task { @MainActor [weak self, weak found] in
            guard let self = self, let found = found else { return }
            let error = await found.lastError()
            guard self.entry === found, self.generation == token, self.resting, !self.starting else { return }
            let mode = self.activeMode, words = { error.map { Texts.failure($0, mode: mode) } ?? fallback() }
            guard !words().isEmpty else { return }
            let system = error as NSError?, own = system?.domain == BridgeFailure.errorDomain
            self.fail(own ? .session(system?.code ?? 0) : .system(system?.domain == SafeFailure.errorDomain ? nil : system?.code), mode: mode, words)
        }
    }

    /// Looks at the saved VPN configuration again, for example after the application
    /// returned to the screen.
    func refreshTunnel() async {
        do {
            if let found = try await owned() {
                if let current = entry { status = current.status } else { attach(found) }
                if let plan = try? TunnelPlan(configuration: found.configuration), !resting { activeMode = plan.mode }
            } else {
                entry = nil; status = .invalid; starting = false
            }
        } catch { tell(.connection) { Texts.plain(error) } }
    }

    func connect() async {
        guard !busy, idle, screen == .main else { return }
        let mode = self.mode
        reached = ""
        guard ready.contains(mode) else { fail(.session(-12), mode: mode) { Texts.modeNotReady(mode) }; return }
        generation += 1
        let token = generation
        busy = true; preparing = true; defer { busy = false; preparing = false }
        hush(); failed = false
        var refusal = Failure.Kind.system(nil)
        do {
            let plan = try TunnelPlan(mode: mode)
            guard try store().read(.identity) != nil else { screen = .activation; return }
            let existing = try await owned()
            guard token == generation else { return }
            let found = existing ?? preferences.make()
            attach(found)
            guard resting else { tell(.connection) { Texts.alreadyActive }; return }
            found.configure(plan, provider: provider)
            do { try await found.save() } catch {
                if Texts.unpermitted(error) { refusal = .permission }
                throw SafeFailure(message: Texts.permission(error))
            }
            guard token == generation else { return }
            try await found.reload()
            guard token == generation else { return }
            guard found.provider == provider, (try? TunnelPlan(configuration: found.configuration)) == plan else {
                throw SafeFailure(message: Texts.configurationMismatch)
            }
            attach(found)
            activeMode = plan.mode
            stoppedByOwner = false
            do { try found.start() } catch { throw SafeFailure(message: Texts.startRefused) }
            status = found.status
            starting = resting
            if starting { watchStart(found, token: token) }
        } catch { fail(refusal, mode: mode) { Texts.plain(error) } }
    }

    /// Takes another protocol. A session that runs is ended first and starts again with the new one.
    func choose(_ next: String) async {
        guard next != mode, offered.contains(next), ready.contains(next), !busy else { return }
        let running = !idle
        mode = next
        guard running else { return }
        disconnect()
        let token = generation
        for _ in 0..<100 where !resting { try? await Task.sleep(nanoseconds: 100_000_000) }
        // Whatever the owner has pressed in the meantime counts more.
        guard token == generation, resting else { return }
        await connect()
    }

    /// The system normally reports "connecting" at once. If it reports nothing, the
    /// button must not stay on "cancel" for ever.
    private func watchStart(_ found: VPNEntry, token: Int) {
        let patience = startPatience
        Task { @MainActor [weak self, weak found] in
            try? await Task.sleep(nanoseconds: patience)
            guard let self = self, let found = found, self.generation == token, self.starting, self.resting else { return }
            self.starting = false
            self.explain(found) { Texts.startRefused }
        }
    }

    func disconnect() {
        generation += 1
        stoppedByOwner = true
        starting = false; failed = false
        entry?.stop()
        status = entry?.status ?? .invalid
        if resting { session = .none }
    }

    /// Asks the running tunnel what it is doing. Called about once a second while the
    /// application is on screen.
    func poll() async {
        guard let found = entry, !resting else {
            if session != .none { session = .none }
            return
        }
        guard let data = await found.info(), let info = SessionInfo(data), !resting else { return }
        if info != session { session = info }
        if Texts.stages.contains(info.stage), info.stage != reached { reached = info.stage }
    }
}
