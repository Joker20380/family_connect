import Foundation
import NetworkExtension

struct BridgeFailure: Error, CustomStringConvertible, CustomNSError {
    let code: Int32
    /// The sentence for the owner. The application adds the name of the mode; the
    /// system keeps only the code after the tunnel has ended.
    var description: String {
        switch code {
        case -2: return "Подключение остановлено."
        case -5: return "Подключение заняло слишком много времени."
        case -6: return "Не удалось подключиться."
        case -7: return "Соединение прервалось. Подключитесь снова."
        case -8: return "Сеть изменилась или пропала, подключение завершено. Подключитесь снова."
        case -9: return "Данные доступа не приняты."
        case -10: return "Этому устройству не выдан доступ."
        case -11: return "Не удалось получить данные доступа: сервис Tact VPN не ответил из этой сети."
        case -12: return "Устройство не активировано или данные режима не загружены."
        case -13: return "Шлюз не ответил вовремя. Попробуйте ещё раз."
        case -14: return "Сеть прервала подключение. Попробуйте ещё раз."
        case -15: return "Соединение установлено, но данные не проходят."
        case -16: return "Данные доступа не подходят по времени. Проверьте дату и время на устройстве."
        case -17: return "Не удалось проверить защищённое соединение."
        default: return "Внутренняя ошибка подключения (код \(code))."
        }
    }
    static var errorDomain: String { "org.familyconnect.mesh.bridge" }
    var errorCode: Int { Int(code) }
    var errorUserInfo: [String: Any] { [NSLocalizedDescriptionKey: description] }
}

final class NativeSession {
    let handle: UInt64
    private let lock = NSLock()
    private var terminal: Int32?

    /// Modes: 1 and 2 are the fixtures of the isolated checks, 3 is a product session
    /// described by the JSON in `config`.
    init(config: Data = Data(), mode: Int32) throws {
        handle = config.withUnsafeBytes {
            fc_ios_start(UnsafeMutableRawPointer(mutating: $0.baseAddress), Int32($0.count), mode)
        }
        guard handle != 0 else { throw BridgeFailure(code: -1) }
    }

    var state: Int32 {
        lock.lock(); defer { lock.unlock() }
        return terminal ?? fc_ios_state(handle)
    }
    func cancel() { fc_ios_cancel(handle) }
    func commitStart() -> Int32 { fc_ios_commit_start(handle) }

    /// Receive the access state that must replace the saved one and what the next session
    /// has to know of the meetings of the gateway. Set them before the session is handed
    /// to anything else; they are called while the session lock is held.
    var cacheSink: ((Data) -> Void)?
    var meetingsSink: ((Data) -> Void)?
    private var lastInfo: Data?

    private func readInfo() -> Data? {
        var bytes = [UInt8](repeating: 0, count: 2048)
        let count = fc_ios_info(handle, &bytes, 2048)
        return count > 0 && count <= 2048 ? Data(bytes.prefix(Int(count))) : nil
    }
    private func drainCache() {
        // A buffer of one byte only asks whether anything waits, and how large it is.
        var probe: UInt8 = 0
        let needed = fc_ios_take_cache(handle, &probe, 1)
        guard needed > 1 && needed <= 72 * 1024 else { return }
        var bytes = [UInt8](repeating: 0, count: Int(needed))
        if fc_ios_take_cache(handle, &bytes, needed) == needed { cacheSink?(Data(bytes)) }
        bytes.withUnsafeMutableBytes { buffer in _ = buffer.initializeMemory(as: UInt8.self, repeating: 0) }
    }
    /// The end of a session changes the notes, so their size is not asked before.
    private func drainMeetings() {
        let limit = StoredItem.meshMeetings.limit
        var bytes = [UInt8](repeating: 0, count: limit)
        let count = Int(fc_ios_take_meetings(handle, &bytes, Int32(limit)))
        guard count > 0 && count <= limit else { return }
        meetingsSink?(Data(bytes.prefix(count)))
        bytes.withUnsafeMutableBytes { buffer in _ = buffer.initializeMemory(as: UInt8.self, repeating: 0) }
    }
    /// The status record: stage, reason and counters, as JSON. After the session was
    /// released this is its last record.
    func info() -> Data? {
        lock.lock(); defer { lock.unlock() }
        return terminal == nil ? readInfo() : lastInfo
    }
    /// Hands over what has to be stored by now.
    func drain() {
        lock.lock(); defer { lock.unlock() }
        if terminal == nil { drainCache(); drainMeetings() }
    }
    func stop() {
        lock.lock(); defer { lock.unlock() }
        guard terminal == nil else { return }
        drainCache(); drainMeetings()
        lastInfo = readInfo()
        terminal = fc_ios_stop(handle)
    }
    deinit { stop() }

    func write(_ data: Data, family: Int32) -> Int32 {
        guard data.count <= 1280 else { return -1 }
        let version: Int32
        switch family {
        case AF_INET: version = 4
        case AF_INET6: version = 6
        default: return -1
        }
        return data.withUnsafeBytes {
            fc_ios_write(handle, UnsafeMutableRawPointer(mutating: $0.baseAddress), Int32($0.count), version)
        }
    }

    func read(wait: Int32 = 100) throws -> (Data, NSNumber)? {
        var bytes = [UInt8](repeating: 0, count: 1280)
        var version: Int32 = 0
        let count = fc_ios_read(handle, &bytes, 1280, &version, wait)
        if count == -5 { return nil }
        guard count > 0 && count <= 1280 && version == 4 else { throw BridgeFailure(code: count) }
        return (Data(bytes.prefix(Int(count))), NSNumber(value: AF_INET))
    }
}

protocol PacketFlow: AnyObject {
    func readPackets(completionHandler: @escaping ([Data], [NSNumber]) -> Void)
    func writePackets(_ packets: [Data], withProtocols protocols: [NSNumber]) -> Bool
}

extension NEPacketTunnelFlow: PacketFlow {}

final class PacketBridge {
    private let native: NativeSession
    private let control: DispatchQueue
    private let worker: DispatchQueue
    private let grace: TimeInterval
    private let limit: TimeInterval
    private var stopped = false
    private var started = false
    private var admitted = false
    private var startup: ((Error?) -> Void)?
    private var failure: ((Error) -> Void)?
    private var dropped = 0

    /// The system ends a tunnel whose start takes more than a minute. `grace` is how long
    /// a session may take to come up or fail before the tunnel is configured without it;
    /// `limit` is how long it may take at all.
    init(native: NativeSession, control: DispatchQueue = DispatchQueue(label: "family.mesh.control"),
         worker: DispatchQueue = DispatchQueue(label: "family.mesh.receive"), grace: TimeInterval = 20, limit: TimeInterval = 180) {
        self.native = native; self.control = control; self.worker = worker; self.grace = grace; self.limit = limit
    }

    /// Runs on the worker. Access data fetched meanwhile is stored at once, whether or
    /// not the session comes up, and what it knows of the meetings as soon as it has.
    private func wait(until deadline: Date) {
        var stored = Date()
        while native.state == 1 && Date() < deadline {
            Thread.sleep(forTimeInterval: 0.01)
            if Date().timeIntervalSince(stored) >= 1 { native.drain(); stored = Date() }
        }
        native.drain()
    }

    func start(flow: PacketFlow, configure: @escaping (@escaping (Error?) -> Void) -> Void,
               completion: @escaping (Error?) -> Void, failed: @escaping (Error) -> Void) {
        control.async {
            guard !self.started && !self.stopped else { completion(BridgeFailure(code: -2)); return }
            self.started = true
            self.startup = completion
            self.failure = failed
            let begun = Date()
            self.worker.async {
                self.wait(until: begun.addingTimeInterval(self.grace))
                self.control.async {
                    guard !self.stopped else { return }
                    let state = self.native.state
                    guard state == 1 || state == 2 else { self.terminate(BridgeFailure(code: state < 0 ? state : -2)); return }
                    configure { [weak self] error in
                        guard let self = self else { return }
                        self.control.async {
                            guard !self.stopped && self.startup != nil else { return }
                            let state = self.native.state
                            if let error = error {
                                self.terminate(state < 0 && state != -2 ? BridgeFailure(code: state) : error)
                                return
                            }
                            switch state {
                            case 2:
                                guard self.admit(flow) else { return }
                                self.finishStartup(nil)
                                self.readFlow(flow)
                            case 1:
                                // A slow start: the tunnel exists and carries nothing until the session is ready.
                                self.finishStartup(nil)
                                self.readFlow(flow)
                                self.worker.async {
                                    self.wait(until: begun.addingTimeInterval(self.limit))
                                    self.control.async {
                                        guard !self.stopped else { return }
                                        let state = self.native.state
                                        guard state == 2 else { self.terminate(BridgeFailure(code: state < 0 ? state : state == 1 ? -5 : -2)); return }
                                        _ = self.admit(flow)
                                    }
                                }
                            default:
                                self.terminate(BridgeFailure(code: state < 0 ? state : -2))
                            }
                        }
                    }
                }
            }
        }
    }

    /// Lets packets through in both directions; called once, on the control queue, when
    /// the session is ready.
    private func admit(_ flow: PacketFlow) -> Bool {
        let admission = native.commitStart()
        guard admission == 0 else { terminate(BridgeFailure(code: admission)); return false }
        admitted = true
        worker.async { self.receive(flow) }
        return true
    }

    private func finishStartup(_ error: Error?) {
        let completion = startup
        startup = nil
        completion?(error)
    }

    private func terminate(_ error: Error) {
        guard !stopped else { return }
        stopped = true
        native.cancel()
        if startup != nil { finishStartup(error) } else { failure?(error) }
        failure = nil
        worker.async { self.native.stop() }
    }

    private func readFlow(_ flow: PacketFlow) {
        guard !stopped else { return }
        flow.readPackets { [weak self] packets, families in
            guard let self = self else { return }
            self.control.async {
                guard !self.stopped else { return }
                guard packets.count == families.count else { self.terminate(BridgeFailure(code: -1)); return }
                // Before the session is admitted a packet has nowhere to go, and holding it
                // would only deliver it late.
                guard self.admitted else { self.dropped += packets.count; self.readFlow(flow); return }
                for (packet, family) in zip(packets, families) {
                    let code = self.native.write(packet, family: family.int32Value)
                    if code == -3 || code == -4 { self.dropped += 1 }
                    else if code != 0 { self.terminate(BridgeFailure(code: code)); return }
                }
                self.readFlow(flow)
            }
        }
    }

    private func receive(_ flow: PacketFlow) {
        do {
            while native.state == 2 {
                if let (packet, family) = try native.read() {
                    var accepted = true
                    control.sync {
                        if !self.stopped { accepted = flow.writePackets([packet], withProtocols: [family]) }
                    }
                    if !accepted { throw BridgeFailure(code: -7) }
                }
            }
            let state = native.state
            throw BridgeFailure(code: state < 0 ? state : -2)
        } catch {
            control.async { self.terminate(error) }
        }
    }

    func stop(completion: @escaping () -> Void) {
        control.async {
            self.stopped = true
            self.native.cancel()
            self.finishStartup(BridgeFailure(code: -2))
            self.failure = nil
            self.worker.async {
                self.native.stop()
                completion()
            }
        }
    }
}
