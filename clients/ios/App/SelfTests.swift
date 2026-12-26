import Foundation

final class FixtureFlow: PacketFlow {
    private let lock = NSLock()
    private var callback: (([Data], [NSNumber]) -> Void)?
    private(set) var received: [(Data, NSNumber)] = []
    let written = DispatchSemaphore(value: 0)
    var acceptWrites = true
    private(set) var reads = 0

    func readPackets(completionHandler: @escaping ([Data], [NSNumber]) -> Void) {
        lock.lock(); reads += 1; callback = completionHandler; lock.unlock()
    }
    func writePackets(_ packets: [Data], withProtocols protocols: [NSNumber]) -> Bool {
        lock.lock()
        received += Array(zip(packets, protocols))
        let accepted = acceptWrites
        lock.unlock()
        written.signal()
        return accepted
    }
    func deliver(_ data: Data) -> Bool {
        lock.lock(); let ready = callback; callback = nil; lock.unlock()
        ready?([data], [NSNumber(value: AF_INET)])
        return ready != nil
    }
}

enum SelfTests {
    static func require(_ condition: @autoclosure () throws -> Bool, _ name: String) throws {
        if !(try condition()) { throw NSError(domain: "isolated.\(name)", code: 1) }
    }
    static func wait(_ semaphore: DispatchSemaphore) throws {
        try require(semaphore.wait(timeout: .now() + 4) == .success, "bounded-wait")
    }
    static func ready(_ native: NativeSession) throws {
        let deadline = Date().addingTimeInterval(3)
        while native.state == 1 && Date() < deadline { Thread.sleep(forTimeInterval: 0.005) }
        try require(native.state == 2, "native-ready")
    }
    static func packet() -> Data {
        var bytes = [UInt8](repeating: 0, count: 40)
        bytes.replaceSubrange(0..<10, with: [0x45, 0, 0, 40, 0, 1, 0, 0, 64, 17])
        bytes.replaceSubrange(12..<20, with: [198, 18, 0, 2, 198, 18, 0, 1])
        bytes.replaceSubrange(20..<30, with: [0xc0, 0, 0, 53, 0, 20, 0, 0, 0x12, 0x34])
        var checksum: UInt32 = 0
        for offset in stride(from: 0, to: 20, by: 2) { checksum += UInt32(bytes[offset]) << 8 | UInt32(bytes[offset+1]) }
        while checksum > 65535 { checksum = (checksum & 65535) + (checksum >> 16) }
        let value = ~UInt16(checksum)
        bytes[10] = UInt8(value >> 8); bytes[11] = UInt8(value & 255)
        return Data(bytes)
    }

    static func nativeBoundary() throws {
        let pending = try NativeSession(mode: 2)
        defer { pending.stop() }
        for _ in 0..<64 { try require(pending.write(packet(), family: AF_INET) == 0, "queue-admission") }
        try require(pending.write(packet(), family: AF_INET) == -3, "queue-full")
        pending.cancel()
        pending.stop()
        try require(pending.state == -2, "removed-handle")
        do { _ = try NativeSession(mode: 0); throw NSError(domain: "isolated.unknown-mode", code: 1) }
        catch let error as BridgeFailure { try require(error.code == -1, "unknown-mode-rejected") }
        for _ in 0..<8 {
            let native = try NativeSession(mode: 1)
            defer { native.stop() }
            var stored: [Data] = []
            native.meetingsSink = { stored.append($0) }
            try ready(native)
            native.drain(); native.drain()
            var data = packet()
            try require(native.write(data, family: AF_INET) == 0, "write")
            data.resetBytes(in: 0..<data.count)
            guard let (answer, family) = try native.read(wait: 1000) else { throw BridgeFailure(code: -5) }
            try require(answer.count == 40 && answer[28] == 0x12 && answer[29] == 0x34 && answer[30] & 0x80 != 0, "real-dns-copy")
            try require(family.int32Value == AF_INET && Array(answer[12..<20]) == [198,18,0,1,198,18,0,2], "response-family-address")
            try require(native.write(packet(), family: AF_INET6) == -1, "mismatched-family")
            var ipv6 = Data(repeating: 0, count: 40); ipv6[0] = 0x60
            try require(native.write(ipv6, family: AF_INET6) == -4, "ipv6-denied")
            native.cancel()
            do { _ = try native.read(); throw NSError(domain: "read-not-cancelled", code: 1) }
            catch let error as BridgeFailure { try require(error.code == -2, "cancelled-read") }
            native.stop()
            try require(stored == [Data(#"{"fixture":true}"#.utf8)], "meetings-handed-over-once")
        }
    }

    static func packetFlowBoundary() throws {
        let flow = FixtureFlow()
        let bridge = PacketBridge(native: try NativeSession(mode: 1))
        let started = DispatchSemaphore(value: 0)
        let stopped = DispatchSemaphore(value: 0)
        let failed = DispatchSemaphore(value: 0)
        var startupError: Error?
        bridge.start(flow: flow, configure: { $0(nil) }, completion: { startupError = $0; started.signal() }, failed: { _ in failed.signal() })
        try wait(started)
        try require(startupError == nil, "pump-start")
        let deadline = Date().addingTimeInterval(2)
        while !flow.deliver(packet()) && Date() < deadline { Thread.sleep(forTimeInterval: 0.005) }
        try wait(flow.written)
        try require(flow.received.first?.1.int32Value == AF_INET, "flow-protocol")
        bridge.stop { stopped.signal() }
        try wait(stopped)
        _ = flow.deliver(packet())
        try require(flow.written.wait(timeout: .now() + 0.05) == .timedOut, "late-flow-callback")
        try require(failed.wait(timeout: .now() + 0.05) == .timedOut, "stop-not-failure")
    }

    static func cancelConfiguration() throws {
        let bridge = PacketBridge(native: try NativeSession(mode: 1))
        let configuring = DispatchSemaphore(value: 0)
        let completed = DispatchSemaphore(value: 0)
        let stopped = DispatchSemaphore(value: 0)
        var configureReply: ((Error?) -> Void)?
        var startupError: Error?
        bridge.start(flow: FixtureFlow(), configure: { configureReply = $0; configuring.signal() },
                     completion: { startupError = $0; completed.signal() }, failed: { _ in })
        try wait(configuring)
        bridge.stop { stopped.signal() }
        try wait(completed); try wait(stopped)
        try require(startupError != nil, "cancel-config-not-ready")
        configureReply?(nil)
        try require(completed.wait(timeout: .now() + 0.05) == .timedOut, "exactly-once-start")
    }

    static func writeFailure() throws {
        let flow = FixtureFlow(); flow.acceptWrites = false
        let bridge = PacketBridge(native: try NativeSession(mode: 1))
        let started = DispatchSemaphore(value: 0)
        let failed = DispatchSemaphore(value: 0)
        let stopped = DispatchSemaphore(value: 0)
        bridge.start(flow: flow, configure: { $0(nil) }, completion: { _ in started.signal() }, failed: { _ in failed.signal() })
        try wait(started)
        let deadline = Date().addingTimeInterval(2)
        while !flow.deliver(packet()) && Date() < deadline { Thread.sleep(forTimeInterval: 0.005) }
        try wait(failed)
        bridge.stop { stopped.signal() }; try wait(stopped)
    }

    static func nativeEndsDuringConfiguration() throws {
        let native = try NativeSession(mode: 1)
        let bridge = PacketBridge(native: native)
        let flow = FixtureFlow()
        let configuring = DispatchSemaphore(value: 0)
        let completed = DispatchSemaphore(value: 0)
        let stopped = DispatchSemaphore(value: 0)
        var configureReply: ((Error?) -> Void)?
        var startupError: Error?
        bridge.start(flow: flow, configure: { configureReply = $0; configuring.signal() },
                     completion: { startupError = $0; completed.signal() }, failed: { _ in })
        try wait(configuring)
        native.cancel()
        let deadline = Date().addingTimeInterval(3)
        while native.state == 1 || native.state == 2 {
            try require(Date() < deadline, "native-terminal-bounded")
            Thread.sleep(forTimeInterval: 0.005)
        }
        configureReply?(nil)
        try wait(completed)
        bridge.stop { stopped.signal() }; try wait(stopped)
        try require(startupError != nil, "cancelled-native-must-not-start-successfully")
        try require(flow.reads == 0, "cancelled-native-no-pump")
        try require(completed.wait(timeout: .now() + 0.05) == .timedOut, "native-end-exactly-once")
        try require(fc_ios_handles() == 0, "native-end-cleanup")
    }

    /// The system allows a start one minute. A slower session continues behind a tunnel
    /// that is already configured and carries nothing until the session is ready.
    static func slowStart() throws {
        let flow = FixtureFlow()
        let native = try NativeSession(mode: 4)
        let bridge = PacketBridge(native: native, grace: 0.05)
        let started = DispatchSemaphore(value: 0), stopped = DispatchSemaphore(value: 0), failed = DispatchSemaphore(value: 0)
        var startupError: Error?
        var stateAtStart: Int32 = 0
        bridge.start(flow: flow, configure: { $0(nil) }, completion: { startupError = $0; stateAtStart = native.state; started.signal() },
                     failed: { _ in failed.signal() })
        try wait(started)
        try require(startupError == nil && stateAtStart == 1, "tunnel-configured-before-slow-session")
        var deadline = Date().addingTimeInterval(0.5)
        while !flow.deliver(packet()) && Date() < deadline { Thread.sleep(forTimeInterval: 0.005) }
        try require(native.state == 1 && flow.written.wait(timeout: .now() + 0.1) == .timedOut, "early-packet-gets-no-answer")
        try ready(native)
        deadline = Date().addingTimeInterval(3)
        var answered = false
        while !answered && Date() < deadline {
            if flow.deliver(packet()) { answered = flow.written.wait(timeout: .now() + 1) == .success }
            else { Thread.sleep(forTimeInterval: 0.005) }
        }
        try require(answered, "packets-pass-after-admission")
        Thread.sleep(forTimeInterval: 0.1)
        try require(flow.received.count == 1, "early-packet-was-not-held")
        guard let record = native.info().flatMap({ String(data: $0, encoding: .utf8) }) else { throw NSError(domain: "isolated.slow-info", code: 1) }
        try require(record.contains(#""stage":"on""#), "slow-session-reports-on")
        bridge.stop { stopped.signal() }; try wait(stopped)
        try require(failed.wait(timeout: .now() + 0.05) == .timedOut, "slow-start-is-not-a-failure")

        // A slow start that ends in a refusal, and one that never ends.
        for (mode, limit, code) in [(Int32(5), 180.0, Int32(-13)), (Int32(2), 0.3, Int32(-5))] {
            let refused = try NativeSession(mode: mode)
            let late = PacketBridge(native: refused, grace: 0.05, limit: limit)
            var startup: Error?, reason: Error?
            late.start(flow: FixtureFlow(), configure: { $0(nil) }, completion: { startup = $0; started.signal() }, failed: { reason = $0; failed.signal() })
            try wait(started); try wait(failed)
            try require(startup == nil && (reason as? BridgeFailure)?.code == code, "late-failure-keeps-its-reason")
            late.stop { stopped.signal() }; try wait(stopped)
            try require(started.wait(timeout: .now() + 0.05) == .timedOut && failed.wait(timeout: .now() + 0.05) == .timedOut, "late-failure-reported-once")
        }
        try require(fc_ios_handles() == 0, "slow-start-cleanup")
    }

    static func run() -> [String: Any] {
        var completed: [String] = []
        // The checks compare Russian sentences, whatever language the machine speaks.
        Words.russian = true
        do {
            try nativeBoundary(); completed.append("Swift-C-Go-copy-family-queue-cancel-recreate")
            try packetFlowBoundary(); completed.append("async-flow-real-gvisor-wholedevice-DNS")
            try cancelConfiguration(); completed.append("cancel-config-late-completion")
            try writeFailure(); completed.append("write-error-propagation")
            try nativeEndsDuringConfiguration(); completed.append("native-end-during-configure")
            try slowStart(); completed.append("slow-start-behind-configured-tunnel")
            try DevelopmentTests.startup(); completed.append("stale-worker-control-config-error")
            try DevelopmentTests.provider(); completed.append("provider-generation-cleanup-settings-lease")
            try ProductTests.store(); completed.append("keychain-store-device-key-never-replaced")
            try ProductTests.request(); completed.append("mode-only-preferences-session-request")
            try ProductTests.native(); completed.append("control-and-product-start-Swift-C-Go-offline")
            try ProductTests.model(); completed.append("activation-VPN-preferences-status-model")
            try LookTests.words(); completed.append("words-in-two-languages")
            try LookTests.wheel(); try LookTests.sections(); completed.append("three-rounds-and-the-sections-of-the-wheel")
            try LookTests.sizes(); completed.append("pages-in-windows-of-many-sizes")
            try LookTests.maps(); completed.append("globe-and-flat-map")
            try LookTests.load(); completed.append("load-of-the-server")
            try require(fc_ios_handles() == 0, "handle-release")
            return ["passed": true, "checks": completed, "handles": fc_ios_handles(), "scope": "isolated-not-system-TUN-or-Telemost"]
        } catch {
            return ["passed": false, "checks": completed, "error": String(describing: error), "handles": fc_ios_handles()]
        }
    }
}
