import Foundation
import Network
import NetworkExtension
import Security

final class FixtureKeychain: KeychainDriver {
    var entries: [String: Data] = [:]
    var failure: OSStatus?
    var last: [String: Any] = [:]
    var added: [String: Any] = [:]
    func perform(_ operation: KeychainOperation, query: [String: Any]) -> (OSStatus, Any?) {
        last = query
        if let failure = failure { return (failure, nil) }
        guard let account = query[kSecAttrAccount as String] as? String else { return (errSecParam, nil) }
        switch operation {
        case .add:
            guard let data = query[kSecValueData as String] as? Data else { return (errSecParam, nil) }
            if entries[account] != nil { return (errSecDuplicateItem, nil) }
            entries[account] = data; added = query; return (errSecSuccess, nil)
        case .update:
            guard let data = query[kSecValueData as String] as? Data else { return (errSecParam, nil) }
            if entries[account] == nil { return (errSecItemNotFound, nil) }
            entries[account] = data; return (errSecSuccess, nil)
        case .read:
            return entries[account].map { (errSecSuccess, $0) } ?? (errSecItemNotFound, nil)
        case .delete:
            return entries.removeValue(forKey: account) == nil ? (errSecItemNotFound, nil) : (errSecSuccess, nil)
        }
    }
}

final class FixtureSettings: SettingsStore {
    var values: [String: String] = [:]
    func string(_ key: String) -> String? { values[key] }
    func set(_ value: String?, for key: String) { values[key] = value }
}

/// Answers offline questions with the real Go code and network ones from a script.
/// Everything it keeps is behind its lock.
final class FixtureControl: ControlChannel, @unchecked Sendable {
    private let lock = NSLock()
    private var scripts: [String: (ControlQuestion) -> ControlAnswer] = [:]
    private var asked: [ControlQuestion] = []
    func script(_ action: String, _ answer: ((ControlQuestion) -> ControlAnswer)?) {
        lock.lock(); scripts[action] = answer; lock.unlock()
    }
    var questions: [ControlQuestion] { lock.lock(); defer { lock.unlock() }; return asked }
    func count(_ action: String) -> Int { questions.filter { $0.action == action }.count }
    func call(_ question: ControlQuestion) -> ControlAnswer {
        lock.lock(); asked.append(question); let planned = scripts[question.action]; lock.unlock()
        if let planned = planned { return planned(question) }
        if question.action == "identity" || question.action == "describe" { return NativeControl().call(question) }
        return .refused("network_unavailable")
    }
    /// What the Friends service says to a device it knows.
    static func known(_ question: ControlQuestion) -> ControlAnswer {
        var answer = NativeControl().call(ControlQuestion(action: "describe", identity: question.identity))
        answer.access = nil; answer.registered = true; answer.revoked = false; answer.active = true
        return answer
    }
}

@MainActor final class FixtureVPN: VPNEntry {
    var provider: String?
    var configuration: [String: Any]?
    var status: NEVPNStatus = .disconnected
    var failure = ""
    var reason: Error?
    var information: Data?
    var starts = 0, stops = 0, saves = 0, reloads = 0
    var update: (() -> Void)?
    var saving: (() -> Void)?
    var reloading: (() -> Void)?
    var saved: CheckedContinuation<Void, Never>?
    func configure(_ plan: TunnelPlan, provider: String) { self.provider = provider; configuration = plan.configuration }
    func save() async throws {
        saves += 1
        if failure == "save" { throw NSError(domain: NEVPNErrorDomain, code: NEVPNError.configurationReadWriteFailed.rawValue) }
        if let saving = saving { await withCheckedContinuation { saved = $0; saving() } }
    }
    func reload() async throws {
        reloads += 1; reloading?()
        if failure == "reload" { throw SafeFailure(message: "reload rejected") }
    }
    func start() throws { if failure == "start" { throw SafeFailure(message: "start rejected") }; starts += 1 }
    func stop() { stops += 1; status = .disconnected; update?() }
    func observe(_ update: @escaping () -> Void) { self.update = update }
    func lastError() async -> Error? { reason }
    func info() async -> Data? { information }
    func report(_ next: NEVPNStatus) { status = next; update?() }
}

@MainActor final class FixturePreferences: VPNPreferences {
    var entries: [FixtureVPN] = []
    var loadFailure = false
    func load() async throws -> [VPNEntry] { if loadFailure { throw SafeFailure(message: "load rejected") }; return entries }
    func make() -> VPNEntry { let entry = FixtureVPN(); entries.append(entry); return entry }
}

enum ProductTests {
    static let group = "TESTTEAM01.org.familyconnect.fixture.materials"
    static let service = "org.familyconnect.fixture.materials"
    static let tunnel = "org.familyconnect.fixture.tunnel"

    static func vault(_ driver: FixtureKeychain) throws -> SecureStore { try SecureStore(group: group, service: service, driver: driver) }
    static func rejects(_ operation: () throws -> Void, _ name: String) throws { try DevelopmentTests.rejects(operation, name) }
    static func identity() throws -> Data {
        let created = NativeControl().call(ControlQuestion(action: "identity"))
        guard created.ok, let material = created.identity else { throw NSError(domain: "isolated.native-identity", code: 1) }
        return material
    }
    static func terminal(_ native: NativeSession) -> Int32 {
        let deadline = Date().addingTimeInterval(5)
        while (native.state == 1 || native.state == 2) && Date() < deadline { Thread.sleep(forTimeInterval: 0.005) }
        return native.state
    }

    static func store() throws {
        try SelfTests.require((BridgeFailure(code: -6) as NSError).code == -6 && (BridgeFailure(code: -6) as NSError).domain == BridgeFailure.errorDomain, "transport-error-survives-NSError")
        try SelfTests.require(safeMessage(NSError(domain: "private.detail", code: 7, userInfo: [NSLocalizedDescriptionKey: "secret"])) == "Системная ошибка (код 7).", "unknown-error-shows-only-code")
        try rejects({ _ = try SecureStore(group: "$(AppIdentifierPrefix)" + service, service: service, driver: FixtureKeychain()) }, "unexpanded-group")
        try rejects({ _ = try SecureStore(group: "TESTTEAM01.other", service: service, driver: FixtureKeychain()) }, "foreign-group")
        let driver = FixtureKeychain(), store = try vault(driver)
        try SelfTests.require(try store.read(.identity) == nil, "missing-item-is-nil")
        let key = Data((0..<96).map { UInt8($0) })
        try rejects({ try store.create(.identity, Data(repeating: 1, count: 95)) }, "identity-size")
        try store.create(.identity, key)
        try SelfTests.require(driver.added[kSecAttrAccessible as String] as? String == kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly as String, "keychain-after-first-unlock-device-only")
        try SelfTests.require(driver.added[kSecAttrAccessGroup as String] as? String == group, "keychain-specific-group")
        try SelfTests.require(driver.added[kSecAttrSynchronizable as String] as? Bool == false, "keychain-not-synchronized")
        #if os(macOS)
        try SelfTests.require(driver.added[kSecUseDataProtectionKeychain as String] as? Bool == true && driver.last[kSecUseDataProtectionKeychain as String] as? Bool == true, "mac-data-protection-keychain")
        #endif
        try rejects({ try store.create(.identity, Data(repeating: 9, count: 96)) }, "identity-never-replaced")
        try SelfTests.require(try store.read(.identity) == key, "identity-kept")
        try store.write(.meshAccess, Data("first".utf8)); try store.write(.meshAccess, Data("second".utf8))
        try SelfTests.require(try store.read(.meshAccess) == Data("second".utf8), "access-state-replaced")
        try rejects({ try store.write(.meshAccess, Data(repeating: 0, count: 70_001)) }, "size-limit")
        try rejects({ try store.write(.meshMeetings, Data(repeating: 0, count: 8193)) }, "meetings-size-limit")
        try rejects({ try store.write(.http2, Data()) }, "empty-record")
        driver.entries[StoredItem.identity.rawValue] = Data(repeating: 1, count: 40)
        try rejects({ _ = try store.read(.identity) }, "corrupt-keychain-record")
        driver.entries[StoredItem.identity.rawValue] = key
        for code in [errSecInteractionNotAllowed, errSecNotAvailable, errSecMissingEntitlement] {
            driver.failure = code
            try rejects({ _ = try store.read(.identity) }, "keychain-fails-closed")
            try rejects({ try store.write(.meshAccess, Data("x".utf8)) }, "keychain-write-fails-closed")
        }
        driver.failure = nil
        try store.remove(.meshAccess); try store.remove(.meshAccess)
        try SelfTests.require(try store.read(.meshAccess) == nil, "removed-item")
    }

    static func request() throws {
        let plan = try TunnelPlan(mode: "mesh")
        try SelfTests.require(Set(plan.configuration.keys) == Set(["version", "mode"]), "preferences-hold-mode-only")
        try SelfTests.require(try TunnelPlan(configuration: plan.configuration) == plan, "plan-round-trip")
        try rejects({ _ = try TunnelPlan(mode: "awg") }, "unknown-mode")
        try rejects({ _ = try TunnelPlan(configuration: ["version": 1, "materialReference": "x", "configurationID": "y"]) }, "reject-lab-configuration")
        try rejects({ _ = try TunnelPlan(configuration: ["version": 2, "mode": "mesh", "profile": Data()]) }, "reject-cleartext-profile")
        try rejects({ _ = try TunnelPlan(configuration: ["version": 1, "mode": "mesh"]) }, "reject-other-version")
        try rejects({ _ = try TunnelPlan(configuration: nil) }, "reject-missing-configuration")

        let driver = FixtureKeychain(), store = try vault(driver)
        func make(_ mode: String) throws -> [String: Any] {
            let data = try SessionRequest.make(plan: try TunnelPlan(mode: mode), interface: "en0", store: store, version: "0.1.0", build: 3, attempt: 7)
            return try JSONSerialization.jsonObject(with: data) as? [String: Any] ?? [:]
        }
        func refused(_ mode: String, _ name: String) throws {
            do { _ = try make(mode) } catch let error as BridgeFailure { try SelfTests.require(error.code == -12, name); return }
            throw NSError(domain: "isolated.\(name)", code: 1)
        }
        try refused("mesh", "no-key-no-session")
        let key = try identity()
        try store.create(.identity, key)
        var built = try make("mesh")
        try SelfTests.require(Set(built.keys) == Set(["transport", "interface", "identity", "version", "build", "attempt"]), "mesh-request-fields")
        try SelfTests.require(built["transport"] as? String == "mesh" && built["identity"] as? String == key.base64EncodedString() && built["attempt"] as? Int == 7, "mesh-request-values")
        try store.write(.meshAccess, Data("saved".utf8))
        built = try make("mesh")
        try SelfTests.require(built["cached"] as? String == Data("saved".utf8).base64EncodedString(), "saved-access-travels")
        driver.entries[StoredItem.meshAccess.rawValue] = Data(repeating: 0, count: 70_001)
        try SelfTests.require(try make("mesh")["cached"] == nil, "damaged-saved-access-is-dropped")
        try store.write(.meshMeetings, Data("notes".utf8))
        try SelfTests.require(try make("mesh")["meetings"] as? String == Data("notes".utf8).base64EncodedString(), "meetings-travel")
        driver.entries[StoredItem.meshMeetings.rawValue] = Data(repeating: 0, count: 8193)
        try SelfTests.require(try make("mesh")["meetings"] == nil, "damaged-meetings-are-dropped")
        try store.write(.meshMeetings, Data("notes".utf8))
        try refused("http2", "http2-needs-profile"); try refused("http3", "http3-needs-profile")
        try store.write(.http3, Data("third".utf8))
        built = try make("http3")
        try SelfTests.require(built["profile"] as? String == Data("third".utf8).base64EncodedString() && built["spare"] == nil && built["meetings"] == nil, "http3-request")
        try store.write(.http2, Data("second".utf8))
        try SelfTests.require(try make("http3")["spare"] as? String == Data("second".utf8).base64EncodedString(), "http3-carries-http2-spare")
        try SelfTests.require(try make("http2")["profile"] as? String == Data("second".utf8).base64EncodedString(), "http2-request")
    }

    /// The control call and the product start cross Swift, C and Go for real, offline.
    static func native() throws {
        let created = NativeControl().call(ControlQuestion(action: "identity"))
        guard created.ok, let key = created.identity, let device = created.device, let code = created.code else {
            throw NSError(domain: "isolated.control-identity", code: 1)
        }
        try SelfTests.require(key.count == 96 && device.count == 32 && code.hasPrefix("FC1-") && code.count == 68 && code == code.uppercased(), "identity-shape")
        let described = NativeControl().call(ControlQuestion(action: "describe", identity: key))
        try SelfTests.require(described.ok && described.device == device && described.code == code && described.access == "MISSING", "describe-is-stable")
        try SelfTests.require(NativeControl().call(ControlQuestion(action: "describe", identity: Data(repeating: 1, count: 40))).error == "identity_rejected", "damaged-key-rejected")
        try SelfTests.require(NativeControl().call(ControlQuestion(action: "erase", identity: key)).error == "invalid_request", "unknown-action-rejected")
        try SelfTests.require(NativeControl().call(ControlQuestion(action: "activate", identity: key, invitation: "не код")).error == "invalid_invitation", "bad-invitation-stops-before-network")
        var small = [UInt8](repeating: 0, count: 8)
        let body = Array(#"{"action":"identity"}"#.utf8)
        let size = body.withUnsafeBytes { fc_ios_control(UnsafeMutableRawPointer(mutating: $0.baseAddress), Int32($0.count), &small, 8) }
        try SelfTests.require(size == -3 && small.allSatisfy { $0 == 0 }, "short-buffer-gets-nothing")
        fc_ios_control_cancel()
        try SelfTests.require(NativeControl().call(ControlQuestion(action: "describe", identity: key)).ok, "control-works-after-cancel")

        try rejects({ _ = try NativeSession(config: Data("{}".utf8), mode: 3) }, "empty-start-rejected")
        try rejects({ _ = try NativeSession(config: Data(#"{"transport":"mesh","extra":1}"#.utf8), mode: 3) }, "unknown-start-field-rejected")
        try rejects({ _ = try NativeSession(config: Data(#"{"transport":"awg"}"#.utf8), mode: 3) }, "unknown-transport-rejected")

        let damaged = try NativeSession(config: Data(#"{"transport":"mesh","interface":"synthetic0","identity":"AAAA","version":"0.1.0","build":3,"attempt":1}"#.utf8), mode: 3)
        try SelfTests.require(terminal(damaged) == -12, "damaged-key-ends-as-not-activated")
        guard let first = damaged.info().flatMap({ SessionInfo($0) }) else { throw NSError(domain: "isolated.session-info", code: 1) }
        try SelfTests.require(first.transport == "mesh" && first.stage == "failed" && first.reason == -12 && first.detail == "IDENTITY", "failure-record-names-the-reason")
        damaged.stop()
        try SelfTests.require(damaged.info().flatMap({ SessionInfo($0) }) == first, "last-record-survives-release")
        // The session of a computer (mode 6) reads the same request and refuses the same way.
        try rejects({ _ = try NativeSession(config: Data("{}".utf8), mode: 6) }, "desktop-empty-start-rejected")
        try rejects({ _ = try NativeSession(config: Data(#"{"transport":"http2","extra":1}"#.utf8), mode: 6) }, "desktop-unknown-start-field-rejected")
        let desktop = try NativeSession(config: Data(#"{"transport":"http2","interface":"synthetic0","identity":"AAAA","version":"0.1.0","build":1,"attempt":1}"#.utf8), mode: 6)
        try SelfTests.require(terminal(desktop) == -12, "desktop-session-reads-the-same-request")
        desktop.stop()
        #if os(macOS)
        try SelfTests.require(SessionRequest.productMode == 6 && SystemPathWatcher.physical(.wiredEthernet) && !SystemPathWatcher.physical(.cellular), "mac-session-and-networks")
        #else
        try SelfTests.require(SessionRequest.productMode == 3 && SystemPathWatcher.physical(.cellular) && !SystemPathWatcher.physical(.wiredEthernet), "phone-session-and-networks")
        #endif
        try SelfTests.require(SystemPathWatcher.physical(.wifi) && !SystemPathWatcher.physical(.other) && !SystemPathWatcher.physical(.loopback), "session-networks")

        let driver = FixtureKeychain(), store = try vault(driver)
        try store.create(.identity, key)
        try store.write(.meshMeetings, Data("notes nobody can read".utf8))
        let start = try SessionRequest.make(plan: try TunnelPlan(mode: "mesh"), interface: "synthetic0", store: store, version: "0.1.0", build: 3, attempt: 1)
        let offline = try NativeSession(config: start, mode: 3)
        var stored = 0
        offline.cacheSink = { _ in stored += 1 }
        offline.meetingsSink = { _ in stored += 1 }
        // No physical interface: the session must end before it asks anything of the network.
        try SelfTests.require(terminal(offline) == -8, "swift-request-accepted-and-stopped-without-network")
        offline.drain(); offline.stop()
        try SelfTests.require(offline.state == -8, "terminal-error-after-release")
        try SelfTests.require(stored == 0 && fc_ios_handles() == 0, "nothing-to-store-and-released")
        try SelfTests.require(Texts.failure(BridgeFailure(code: -8) as NSError, mode: "mesh") == Texts.failure(code: -8, mode: "mesh"), "system-error-maps-to-sentence")

        // HTTP/2 and HTTP/3, offline: the real code refuses a file nobody signed for this
        // device, and a session does not start on a stored record that does not open.
        for text in ["", "{}", #"{"version":3,"devicePublicKey":"x"}"#, String(repeating: "A", count: 9000)] {
            let unsigned = NativeControl().call(ControlQuestion(action: "http-import", identity: key, activation: text))
            try SelfTests.require(!unsigned.ok && unsigned.error == "activation_rejected" && unsigned.record == nil && unsigned.kind == nil, "unsigned-activation-rejected")
        }
        try store.write(.http2, Data("not a signed record".utf8))
        try store.write(.http3, Data("not a signed record".utf8))
        for mode in ["http2", "http3"] {
            let request = try SessionRequest.make(plan: try TunnelPlan(mode: mode), interface: "synthetic0", store: store, version: "0.2.0", build: 4, attempt: 1)
            let forged = try NativeSession(config: request, mode: 3)
            try SelfTests.require(terminal(forged) == -12, "forged-profile-ends-as-not-activated")
            guard let refusal = forged.info().flatMap({ SessionInfo($0) }) else { throw NSError(domain: "isolated.http-session-info", code: 1) }
            try SelfTests.require(refusal.transport == mode && refusal.stage == "failed" && refusal.reason == -12 && refusal.detail == "PROFILE", "forged-profile-is-named")
            forged.stop()
        }
        try SelfTests.require(fc_ios_handles() == 0, "http-sessions-released")
        try SelfTests.require(Texts.failure(BridgeFailure(code: -12) as NSError, mode: "http3") == "Для протокола HTTP/3 нужен файл активации.", "http-refusal-maps-to-sentence")
    }

    static func model() throws {
        let done = DispatchSemaphore(value: 0)
        var failure: Error?
        Task { @MainActor in
            do { try await access(); try await tunnel(); try await profiles(); try await friend(); try LookTests.flow(); try await LookTests.pages() } catch { failure = error }
            done.signal()
        }
        try SelfTests.require(done.wait(timeout: .now() + 30) == .success, "model-bounded")
        if let failure = failure { throw failure }
    }

    @MainActor private static func settle(_ name: String, _ condition: () -> Bool) async throws {
        let deadline = Date().addingTimeInterval(3)
        while !condition() {
            try SelfTests.require(Date() < deadline, name)
            try? await Task.sleep(nanoseconds: 5_000_000)
        }
    }

    @MainActor private static func access() async throws {
        let driver = FixtureKeychain(), settings = FixtureSettings(), control = FixtureControl(), preferences = FixturePreferences()
        func app() -> AppModel { AppModel(control: control, preferences: preferences, provider: tunnel, settings: settings, store: { try vault(driver) }) }
        let first = app()
        await first.launch()
        try SelfTests.require(first.screen == .activation && control.questions.isEmpty && first.status == .invalid, "fresh-install-asks-for-invitation")
        control.script("activate") { _ in .refused("access_rejected") }
        await first.activate("FC-0000")
        try SelfTests.require(first.screen == .activation && first.message == Texts.friends("access_rejected") && !first.busy, "refused-invitation-is-explained")
        try SelfTests.require(first.topic == .access && !first.good && first.stand(offline: false) == .closed, "refusal-belongs-to-the-page-of-the-access")
        Words.russian = false
        try SelfTests.require(first.message == "The invitation did not work: the code is wrong, already used or revoked.", "message-follows-the-language")
        Words.russian = true
        guard let key = driver.entries[StoredItem.identity.rawValue] else { throw NSError(domain: "isolated.key-created-once", code: 1) }
        try SelfTests.require(settings.values["activated"] == nil, "refusal-does-not-activate")
        control.script("activate", FixtureControl.known)
        await first.activate("  FC-0000  ")
        try SelfTests.require(first.screen == .main && first.message.isEmpty && first.device.count == 32 && first.deviceCode.hasPrefix("FC1-"), "activation-opens-main-screen")
        try SelfTests.require(driver.entries[StoredItem.identity.rawValue] == key && control.count("identity") == 1, "second-attempt-keeps-the-key")
        try SelfTests.require(control.questions.last?.identity == key && settings.values["activated"] == first.device, "activation-recorded")

        let asked = control.questions.count
        let second = app()
        await second.launch()
        try SelfTests.require(second.screen == .main && second.device == first.device && second.ready == ["mesh"], "relaunch-opens-main-screen")
        try SelfTests.require(control.questions.count == asked + 1 && control.questions.last?.action == "describe", "relaunch-needs-no-network")

        // A reinstall keeps the Keychain and loses the settings.
        settings.values = [:]
        control.script("status", FixtureControl.known)
        let third = app()
        await third.launch()
        try SelfTests.require(third.screen == .main && settings.values["activated"] == first.device && !third.busy, "reinstall-recovers-known-device")
        settings.values = [:]
        control.script("status", nil)
        let fourth = app()
        await fourth.launch()
        try SelfTests.require(fourth.screen == .activation && settings.values["activated"] == nil, "unreachable-service-does-not-activate")

        await third.checkAccess()
        try SelfTests.require(third.message == Texts.friends("network_unavailable") && third.screen == .main, "status-failure-keeps-access")
        control.script("status", FixtureControl.known)
        await third.checkAccess()
        try SelfTests.require(third.message == Texts.accessActive && third.good && third.topic == .access && third.checked != nil, "status-active")
        control.script("status") { var answer = FixtureControl.known($0); answer.active = false; answer.revoked = true; return answer }
        await third.checkAccess()
        try SelfTests.require(third.screen == .activation && third.message == Texts.accessRevoked && settings.values["activated"] == nil, "revoked-device-returns-to-invitation")

        driver.entries[StoredItem.identity.rawValue] = Data(repeating: 0, count: 12)
        let damaged = app()
        await damaged.launch()
        try SelfTests.require(damaged.screen == .activation && !damaged.message.isEmpty, "damaged-key-is-reported")
    }

    @MainActor private static func active(_ driver: FixtureKeychain, _ settings: FixtureSettings, _ control: FixtureControl, _ preferences: FixturePreferences,
                                          offered: [String] = TunnelPlan.modes) async throws -> AppModel {
        if driver.entries[StoredItem.identity.rawValue] == nil { try vault(driver).create(.identity, try identity()) }
        let described = control.call(ControlQuestion(action: "describe", identity: driver.entries[StoredItem.identity.rawValue]))
        settings.values["activated"] = described.device
        let model = AppModel(control: control, preferences: preferences, provider: tunnel, settings: settings, store: { try vault(driver) }, offered: offered)
        await model.launch()
        try SelfTests.require(model.screen == .main, "activated-model")
        return model
    }

    private static func record(_ stage: String, transport: String = "mesh", fallback: Bool = false) -> Data {
        Data(#"{"transport":"\#(transport)","stage":"\#(stage)","reason":0,"source":"FRESH","fallback":\#(fallback),"received":4096,"sent":2048}"#.utf8)
    }

    @MainActor private static func tunnel() async throws {
        let driver = FixtureKeychain(), settings = FixtureSettings(), control = FixtureControl(), preferences = FixturePreferences()
        let model = try await active(driver, settings, control, preferences)
        try SelfTests.require(model.idle && model.headline == "Отключено" && model.actionTitle == "Подключить" && model.stageLine.isEmpty, "resting-screen")

        await model.connect()
        try SelfTests.require(preferences.entries.count == 1, "configuration-created-once")
        let entry = preferences.entries[0]
        try SelfTests.require(entry.provider == tunnel && (try? TunnelPlan(configuration: entry.configuration))?.mode == "mesh", "configuration-holds-mode")
        try SelfTests.require(entry.saves == 1 && entry.reloads == 1 && entry.starts == 1 && model.message.isEmpty, "save-reload-start")
        try SelfTests.require(model.starting && !model.idle && model.headline == "Подключаемся…" && model.actionTitle == "Отменить подключение", "start-shown-before-system-reports")
        try SelfTests.require(model.stand(offline: false) == .connecting && !model.failed && model.failure == nil && model.reached.isEmpty, "a-start-is-shown-as-connecting")
        await model.connect()
        try SelfTests.require(entry.starts == 1, "second-press-does-not-start-twice")
        entry.report(.connecting)
        try SelfTests.require(!model.starting && model.status == .connecting, "system-status-notification")
        entry.information = record("gateway"); await model.poll()
        try SelfTests.require(model.stageLine == "Соединяемся со шлюзом MESH…" && model.diagnostics.contains("gateway"), "stage-is-shown")
        try SelfTests.require(model.reached == "gateway" && model.tried == "mesh", "steps-are-counted")
        // The system calls the tunnel connected after a minute at most; MESH may need longer.
        entry.report(.connected); await model.poll()
        try SelfTests.require(model.headline == "Подключаемся…" && model.actionTitle == "Отменить подключение" && model.stageLine == "Соединяемся со шлюзом MESH…", "slow-start-is-not-called-connected")
        entry.information = record("on"); await model.poll()
        try SelfTests.require(model.headline == "Подключено" && model.stageLine == "Работаем через MESH." && model.actionTitle == "Отключить", "connected-screen")
        try SelfTests.require(model.diagnostics.contains("получено 4 КБ"), "counters-are-shown")
        try SelfTests.require(model.stand(offline: false) == .connected && model.stand(offline: true) == .connected && model.running == "mesh" && model.reached == "on", "connected-on-every-page")

        entry.reason = BridgeFailure(code: -10) as NSError
        entry.report(.disconnected)
        try await settle("failure-reason-shown") { model.message == Texts.failure(code: -10, mode: "mesh") }
        try SelfTests.require(model.idle && model.session == .none && model.stageLine.isEmpty, "failure-returns-to-rest")
        try SelfTests.require(model.failed && model.failure?.kind == .session(-10) && model.failure?.mode == "mesh" && model.failure?.stage == "on" && model.topic == .connection, "failure-is-remembered")
        try SelfTests.require(model.stand(offline: false) == .failed && model.stand(offline: true) == .offline && model.failure?.words() == model.message, "failure-is-shown")

        await model.connect()
        try SelfTests.require(entry.starts == 2 && model.message.isEmpty && preferences.entries.count == 1, "reconnect-reuses-configuration")
        try SelfTests.require(!model.failed && model.failure != nil && model.reached.isEmpty, "a-new-attempt-keeps-the-last-failure-to-read")
        entry.report(.connecting); entry.report(.connected)
        model.disconnect()
        try SelfTests.require(entry.stops == 1 && model.idle && model.stand(offline: false) == .off, "owner-stop")
        try? await Task.sleep(nanoseconds: 60_000_000)
        try SelfTests.require(model.message.isEmpty, "owner-stop-shows-no-error")

        // The system accepts the start and then says nothing.
        entry.reason = nil
        model.startPatience = 30_000_000
        await model.connect()
        try SelfTests.require(model.starting, "silent-start-pending")
        try await settle("silent-start-ends") { !model.starting && model.message == Texts.startRefused }
        model.startPatience = 8_000_000_000

        let starts = entry.starts
        entry.failure = "save"; await model.connect()
        try SelfTests.require(entry.starts == starts && !model.busy && model.message.contains("Разрешить"), "permission-refusal-explained")
        try SelfTests.require(model.failure?.kind == .permission && model.failure.map(Texts.brief) == "Нужно ваше разрешение." && !model.preparing, "permission-refusal-in-short")
        entry.failure = "reload"; await model.connect()
        try SelfTests.require(entry.starts == starts && model.message == "reload rejected", "reload-failure-no-start")
        entry.failure = "start"; await model.connect()
        try SelfTests.require(entry.starts == starts && model.message == Texts.startRefused && model.idle, "start-refusal-explained")
        entry.failure = ""
        entry.saving = { model.disconnect(); entry.saved?.resume(); entry.saved = nil }
        await model.connect()
        try SelfTests.require(entry.starts == starts, "disconnect-during-save-cancels-start")
        entry.saving = nil
        entry.reloading = { model.disconnect() }
        await model.connect()
        try SelfTests.require(entry.starts == starts, "disconnect-during-reload-cancels-start")
        entry.reloading = nil
        preferences.loadFailure = true; await model.connect()
        try SelfTests.require(entry.starts == starts && model.message == "load rejected", "load-failure-no-start")
        preferences.loadFailure = false

        // A session the owner started in the system settings, in another mode.
        entry.configuration = try TunnelPlan(mode: "http3").configuration
        entry.status = .connected
        let reopened = try await active(driver, settings, control, preferences)
        entry.information = record("on", transport: "http2", fallback: true); await reopened.poll()
        try SelfTests.require(reopened.status == .connected && reopened.stageLine.contains("Работаем через HTTP/2"), "running-session-found-at-launch")
        await reopened.connect()
        try SelfTests.require(entry.starts == starts, "running-session-is-not-restarted")
        reopened.disconnect()
        try SelfTests.require(reopened.idle, "running-session-can-be-stopped")

        // The configuration the laboratory build left behind is taken over, not duplicated.
        entry.configuration = ["version": 1, "materialReference": "x", "configurationID": "y"]
        let upgraded = try await active(driver, settings, control, preferences)
        await upgraded.connect()
        try SelfTests.require(preferences.entries.count == 1 && (try? TunnelPlan(configuration: entry.configuration))?.mode == "mesh" && entry.starts == starts + 1, "lab-configuration-taken-over")
        upgraded.disconnect()

        // Removed in the system settings while the application was away.
        preferences.entries = []
        await upgraded.refreshTunnel()
        try SelfTests.require(upgraded.status == .invalid && upgraded.idle, "removed-configuration-noticed")
        await upgraded.connect()
        try SelfTests.require(preferences.entries.count == 1 && preferences.entries[0].starts == 1, "configuration-recreated")
    }

    @MainActor private static func profiles() async throws {
        let driver = FixtureKeychain(), settings = FixtureSettings(), control = FixtureControl(), preferences = FixturePreferences()
        settings.values["mode"] = "wireguard"
        let model = try await active(driver, settings, control, preferences)
        try SelfTests.require(model.mode == "mesh" && model.ready == ["mesh"], "unknown-saved-mode-falls-back")
        model.mode = "http3"
        try SelfTests.require(settings.values["mode"] == "http3", "mode-is-remembered")
        await model.connect()
        try SelfTests.require(preferences.entries.isEmpty && model.message == Texts.modeNotReady("http3"), "mode-without-profile-does-not-start")

        control.script("http-import") { _ in .refused("activation_expired") }
        await model.importActivation("{}")
        try SelfTests.require(model.message == Texts.friends("activation_expired") && model.ready == ["mesh"], "refused-activation-file-stores-nothing")
        control.script("http-import") { _ in ControlAnswer(ok: true, kind: "http3", record: Data("third".utf8)) }
        await model.importActivation("signed-file")
        try SelfTests.require(model.ready == ["mesh", "http3"] && driver.entries[StoredItem.http3.rawValue] == Data("third".utf8), "activation-file-stored")
        try SelfTests.require(control.questions.last?.activation == "signed-file" && control.questions.last?.http3 == nil, "first-import-has-no-predecessor")
        control.script("http-import") { _ in ControlAnswer(ok: true, kind: "http2", record: Data("second".utf8)) }
        await model.importActivation("another-file")
        try SelfTests.require(control.questions.last?.http3 == Data("third".utf8) && model.ready == ["mesh", "http2", "http3"], "stored-records-guard-against-rollback")
        control.script("http-import") { _ in ControlAnswer(ok: true, kind: "awg", record: Data("x".utf8)) }
        await model.importActivation("odd-file")
        try SelfTests.require(driver.entries.count == 3 && !model.message.isEmpty, "unknown-kind-stores-nothing")

        await model.connect()
        try SelfTests.require(preferences.entries.count == 1 && (try? TunnelPlan(configuration: preferences.entries[0].configuration))?.mode == "http3", "http3-configuration")
        preferences.entries[0].report(.connecting)
        try SelfTests.require(!model.idle, "picker-locked-while-connecting")
        let entry = preferences.entries[0]
        entry.information = record("on", transport: "http2", fallback: true); entry.report(.connected); await model.poll()
        try SelfTests.require(model.running == "http2" && model.mode == "http3", "the-spare-protocol-carries-the-session")

        // Another protocol while the VPN is on: this session ends, and the next one starts with it.
        let starts = entry.starts, stops = entry.stops
        await model.choose("awg"); await model.choose("http3")
        try SelfTests.require(entry.starts == starts && entry.stops == stops && model.mode == "http3", "nothing-to-choose-changes-nothing")
        await model.choose("http2")
        try SelfTests.require(entry.stops == stops + 1 && entry.starts == starts + 1 && (try? TunnelPlan(configuration: entry.configuration))?.mode == "http2" && !model.failed, "chosen-protocol-starts-at-once")
        model.disconnect()
        await model.choose("http3")
        try SelfTests.require(entry.starts == starts + 1 && settings.values["mode"] == "http3", "choosing-does-not-switch-the-VPN-on")

        let again = try await active(driver, settings, control, preferences)
        try SelfTests.require(again.mode == "http3" && again.ready == ["mesh", "http2", "http3"], "mode-and-profiles-survive-relaunch")

        // A build that offers MESH only ignores what another build stored and chose.
        let narrow = try await active(driver, settings, control, preferences, offered: ["mesh"])
        try SelfTests.require(narrow.mode == "mesh" && narrow.ready == ["mesh"] && !narrow.offersHTTP, "unoffered-modes-are-not-selectable")
        let before = control.count("http-import")
        await narrow.importActivation("signed-file")
        try SelfTests.require(control.count("http-import") == before, "unoffered-import-is-not-attempted")
    }

    /// The link for a friend: only the service gives it, once for a launch, and it is kept nowhere.
    @MainActor private static func friend() async throws {
        let driver = FixtureKeychain(), settings = FixtureSettings(), control = FixtureControl(), preferences = FixturePreferences()
        let model = try await active(driver, settings, control, preferences), link = "https://185.251.89.19:8443/invite/#" + String(repeating: "0a", count: 32)
        await model.invite()
        try SelfTests.require(model.invitation == nil && !model.inviting && model.topic == .link && model.message == Texts.friends("network_unavailable"), "no-link-without-the-service")
        control.script("refer") { question in question.identity == driver.entries[StoredItem.identity.rawValue] ? ControlAnswer(ok: true, link: link, left: 12) : .refused("identity_rejected") }
        await model.invite()
        try SelfTests.require(model.invitation == Invitation(link: link, left: 12) && model.message.isEmpty, "link-for-a-friend")
        let asked = control.count("refer"), kept = driver.entries, saved = settings.values
        await model.invite()
        try SelfTests.require(control.count("refer") == asked && driver.entries == kept && settings.values == saved && !saved.values.contains(link), "link-is-asked-for-once-and-not-stored")
        let again = try await active(driver, settings, control, preferences)
        try SelfTests.require(again.invitation == nil, "link-does-not-outlive-the-application")
    }
}
