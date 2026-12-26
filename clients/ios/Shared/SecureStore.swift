import Foundation
import Security

struct SafeFailure: Error, LocalizedError, CustomStringConvertible, CustomNSError {
    let message: String
    var errorDescription: String? { message }
    var description: String { message }
    static var errorDomain: String { "org.familyconnect.mesh.safe" }
    var errorCode: Int { 1 }
    var errorUserInfo: [String: Any] { [NSLocalizedDescriptionKey: message] }
}

/// A sentence that is safe to show: never a key, an address or a system dump.
func safeMessage(_ error: Error) -> String {
    if let error = error as? SafeFailure { return error.message }
    if let error = error as? BridgeFailure { return error.description }
    let system = error as NSError
    if system.domain == SafeFailure.errorDomain { return system.localizedDescription }
    if system.domain == BridgeFailure.errorDomain, let code = Int32(exactly: system.code) { return BridgeFailure(code: code).description }
    return "Системная ошибка (код \(system.code))."
}

enum KeychainOperation: Equatable { case add, read, update, delete }
protocol KeychainDriver {
    func perform(_ operation: KeychainOperation, query: [String: Any]) -> (OSStatus, Any?)
}

struct SystemKeychain: KeychainDriver {
    func perform(_ operation: KeychainOperation, query: [String: Any]) -> (OSStatus, Any?) {
        var result: CFTypeRef?
        switch operation {
        case .add: return (SecItemAdd(query as CFDictionary, nil), nil)
        case .read:
            let code = SecItemCopyMatching(query as CFDictionary, &result)
            return (code, result)
        case .update:
            var selection = query
            let data = selection.removeValue(forKey: kSecValueData as String)!
            return (SecItemUpdate(selection as CFDictionary, [kSecValueData as String: data] as CFDictionary), nil)
        case .delete: return (SecItemDelete(query as CFDictionary), nil)
        }
    }
}

/// What the application and its packet tunnel keep in their shared Keychain group.
enum StoredItem: String, CaseIterable {
    /// The 96-byte device key. Created once by the application.
    case identity = "device-identity"
    /// MESH access state. Written by the packet tunnel after each request for it.
    case meshAccess = "mesh-access"
    /// Where the gateway waits for this device in the meetings of another service, and
    /// how that has worked. Written by the packet tunnel when a session has come up and
    /// when it has ended. Anybody may enter a meeting with its link.
    case meshMeetings = "mesh-meetings"
    /// Checked HTTP/2 and HTTP/3 profiles. Written by the application on import.
    case http2 = "http2-profile"
    case http3 = "http3-profile"

    var limit: Int {
        switch self {
        case .identity: return 96
        case .meshAccess: return 70_000
        case .meshMeetings: return 8192
        case .http2, .http3: return 8192
        }
    }
}

final class SecureStore {
    private let group: String
    private let service: String
    private let driver: KeychainDriver

    init(group: String, service: String, driver: KeychainDriver = SystemKeychain()) throws {
        guard !group.isEmpty, !group.contains("$("), group.hasSuffix("." + service),
              !group.contains("com.apple.managed"), !service.hasPrefix("com.apple.") else {
            throw SafeFailure(message: "Общее хранилище ключей не настроено в этой сборке.")
        }
        self.group = group; self.service = service; self.driver = driver
    }
    static func configured() throws -> SecureStore {
        guard let group = Bundle.main.object(forInfoDictionaryKey: "FCKeychainGroup") as? String,
              let service = Bundle.main.object(forInfoDictionaryKey: "FCMaterialService") as? String else {
            throw SafeFailure(message: "В сборке нет настроек хранилища ключей.")
        }
        return try SecureStore(group: group, service: service)
    }
    private func query(_ item: StoredItem) -> [String: Any] {
        let selection: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                        kSecAttrAccessGroup as String: group, kSecAttrSynchronizable as String: false,
                                        kSecAttrAccount as String: item.rawValue]
        #if os(macOS)
        // A Mac has two keychains. Only this one knows access groups, which is how the
        // application and its packet tunnel share an item, and never asks the owner.
        return selection.merging([kSecUseDataProtectionKeychain as String: true]) { _, added in added }
        #else
        return selection
        #endif
    }
    private func check(_ status: OSStatus) throws {
        if status == errSecSuccess { return }
        if status == errSecInteractionNotAllowed || status == errSecNotAvailable {
            throw SafeFailure(message: "Хранилище ключей недоступно. Разблокируйте устройство после перезагрузки и повторите.")
        }
        if status == errSecMissingEntitlement {
            throw SafeFailure(message: "Нет доступа к общему хранилищу ключей: проверьте подпись и профиль сборки.")
        }
        throw SafeFailure(message: "Ошибка хранилища ключей (код \(status)).")
    }
    /// Returns nil when the item was never stored. A damaged item is an error.
    func read(_ item: StoredItem) throws -> Data? {
        var selection = query(item)
        selection[kSecReturnData as String] = true
        selection[kSecMatchLimit as String] = kSecMatchLimitOne
        let (status, result) = driver.perform(.read, query: selection)
        if status == errSecItemNotFound { return nil }
        try check(status)
        guard let data = result as? Data, !data.isEmpty, data.count <= item.limit,
              item != .identity || data.count == item.limit else {
            throw SafeFailure(message: "Запись в хранилище ключей повреждена.")
        }
        return data
    }
    func write(_ item: StoredItem, _ data: Data) throws {
        guard !data.isEmpty, data.count <= item.limit, item != .identity || data.count == item.limit else {
            throw SafeFailure(message: "Данные не подходят для хранилища ключей.")
        }
        var entry = query(item)
        entry[kSecValueData as String] = data
        let status = driver.perform(.update, query: entry).0
        if status != errSecItemNotFound { try check(status); return }
        // After the first unlock the packet tunnel can start without the application; the
        // item never leaves this device and is not part of a backup to another one.
        entry[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        try check(driver.perform(.add, query: entry).0)
    }
    /// Stores an item that must never replace an existing one: the device key.
    func create(_ item: StoredItem, _ data: Data) throws {
        guard !data.isEmpty, data.count <= item.limit, item != .identity || data.count == item.limit else {
            throw SafeFailure(message: "Данные не подходят для хранилища ключей.")
        }
        var entry = query(item)
        entry[kSecValueData as String] = data
        entry[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        let status = driver.perform(.add, query: entry).0
        if status == errSecDuplicateItem { throw SafeFailure(message: "В хранилище ключей уже есть такая запись.") }
        try check(status)
    }
    func remove(_ item: StoredItem) throws {
        let status = driver.perform(.delete, query: query(item)).0
        if status != errSecItemNotFound { try check(status) }
    }
}

/// What the application leaves in the saved VPN configuration: the mode and nothing
/// else. Keys and profiles stay in the Keychain.
struct TunnelPlan: Equatable {
    static let modes = ["mesh", "http2", "http3"]
    /// The modes this build can run and therefore offers, in the order they are shown.
    static let offered = ["mesh", "http2", "http3"]
    let mode: String
    var configuration: [String: Any] { ["version": 2, "mode": mode] }
    init(mode: String) throws {
        guard TunnelPlan.modes.contains(mode) else { throw SafeFailure(message: "Неизвестный режим подключения.") }
        self.mode = mode
    }
    init(configuration: [String: Any]?) throws {
        guard let config = configuration, Set(config.keys) == Set(["version", "mode"]),
              config["version"] as? Int == 2, let mode = config["mode"] as? String else {
            throw SafeFailure(message: "Конфигурация VPN создана другой версией приложения. Откройте Tact VPN и подключитесь заново.")
        }
        try self.init(mode: mode)
    }
}

/// Builds the start request of a product session from what is stored.
enum SessionRequest {
    /// The start mode of a product session: 3 on the iPhone, 6 on a Mac, where the
    /// library allows more connections at a time and sets no memory limit.
    #if os(macOS)
    static let productMode: Int32 = 6
    #else
    static let productMode: Int32 = 3
    #endif

    static func make(plan: TunnelPlan, interface: String, store: SecureStore, version: String, build: Int64, attempt: Int64) throws -> Data {
        guard let identity = try store.read(.identity) else { throw BridgeFailure(code: -12) }
        var request: [String: Any] = ["transport": plan.mode, "interface": interface, "identity": identity.base64EncodedString(),
                                      "version": version, "build": build, "attempt": attempt]
        switch plan.mode {
        case "mesh":
            // A damaged saved state must not stop a session that can get a new one.
            if let cached = try? store.read(.meshAccess) { request["cached"] = cached.base64EncodedString() }
            if let meetings = try? store.read(.meshMeetings) { request["meetings"] = meetings.base64EncodedString() }
        case "http2":
            guard let profile = try store.read(.http2) else { throw BridgeFailure(code: -12) }
            request["profile"] = profile.base64EncodedString()
        default:
            guard let profile = try store.read(.http3) else { throw BridgeFailure(code: -12) }
            request["profile"] = profile.base64EncodedString()
            if let spare = try? store.read(.http2) { request["spare"] = spare.base64EncodedString() }
        }
        return try JSONSerialization.data(withJSONObject: request)
    }
    static func bundleVersion() -> (String, Int64) {
        let version = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "0.0.0"
        let build = Int64(Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "") ?? 1
        return (version, build)
    }
}
