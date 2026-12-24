import Foundation

private final class FixturePath: PathWatcher {
    var callback: ((String?) -> Void)?
    var stopped = false
    func start(_ update: @escaping (String?) -> Void) { callback = update; update("synthetic0") }
    func stop() { stopped = true }
}

enum DevelopmentTests {
    static func rejects(_ operation: () throws -> Void, _ name: String) throws {
        do { try operation() } catch { return }
        throw NSError(domain: "isolated.\(name)", code: 1)
    }
    static func terminal(_ native: NativeSession) throws {
        let deadline = Date().addingTimeInterval(3)
        while (native.state == 1 || native.state == 2) && Date() < deadline { Thread.sleep(forTimeInterval: 0.005) }
        try SelfTests.require(native.state == 4 || native.state < 0, "native-terminal")
    }
    static func startup() throws {
        let native = try NativeSession(mode: 1); try SelfTests.ready(native)
        let control = DispatchQueue(label: "fixture.control"), worker = DispatchQueue(label: "fixture.worker")
        worker.suspend()
        let bridge = PacketBridge(native: native, control: control, worker: worker)
        let done = DispatchSemaphore(value: 0), stopped = DispatchSemaphore(value: 0)
        let flow = FixtureFlow()
        var configured = false, error: Error?
        bridge.start(flow: flow, configure: { configured = true; $0(nil) }, completion: { error = $0; done.signal() }, failed: { _ in })
        control.sync {}; control.suspend(); worker.resume(); worker.sync {}
        native.cancel()
        do { try terminal(native) } catch { control.resume(); throw error }
        control.resume(); try SelfTests.wait(done)
        bridge.stop { stopped.signal() }; try SelfTests.wait(stopped)
        try SelfTests.require(error != nil && !configured && flow.reads == 0, "stale-worker-ready-rejected")
        let failed = PacketBridge(native: try NativeSession(mode: 1))
        let failedFlow = FixtureFlow()
        failed.start(flow: failedFlow, configure: { $0(BridgeFailure(code: -71)); $0(nil) }, completion: { error = $0; done.signal() }, failed: { _ in })
        try SelfTests.wait(done); failed.stop { stopped.signal() }; try SelfTests.wait(stopped)
        try SelfTests.require((error as? BridgeFailure)?.code == -71 && failedFlow.reads == 0, "network-settings-error-preserved")
        try SelfTests.require(done.wait(timeout: .now() + 0.05) == .timedOut && fc_ios_handles() == 0, "configure-double-callback-cleanup")
    }
    static func provider() throws {
        let owner = ProviderLifecycle(), path = FixturePath(), flow = FixtureFlow()
        let entered = DispatchSemaphore(value: 0), completed = DispatchSemaphore(value: 0), stopped = DispatchSemaphore(value: 0)
        var configureReply: ((Error?) -> Void)?, error: Error?
        var native: NativeSession?
        let rejectedPath = FixturePath()
        owner.start(flow: flow, watcher: rejectedPath, makeNative: { _ in throw BridgeFailure(code: -81) }, configure: { $0(nil) },
                    completion: { error = $0; completed.signal() }, failed: { _ in completed.signal() })
        try SelfTests.wait(completed)
        try SelfTests.require((error as? BridgeFailure)?.code == -81 && rejectedPath.stopped && fc_ios_handles() == 0, "provider-material-failure-cleans")
        owner.start(flow: flow, watcher: path, makeNative: { _ in let session = try NativeSession(mode: 1); native = session; return session },
                    configure: { configureReply = $0; entered.signal() }, completion: { error = $0; completed.signal() }, failed: { _ in completed.signal() })
        try SelfTests.wait(entered)
        native?.cancel(); try terminal(native!)
        configureReply?(nil); try SelfTests.wait(completed)
        try SelfTests.require(error != nil && path.stopped && flow.reads == 0 && fc_ios_handles() == 0, "provider-error-cleans-before-reply")
        let second = FixturePath()
        owner.start(flow: flow, watcher: second, makeNative: { _ in try NativeSession(mode: 1) },
                    configure: { configureReply = $0; entered.signal() }, completion: { error = $0; completed.signal() }, failed: { _ in completed.signal() })
        try SelfTests.wait(entered)
        owner.stop { stopped.signal() }; try SelfTests.wait(stopped); try SelfTests.wait(completed)
        try SelfTests.require(fc_ios_handles() == 0 && second.stopped, "provider-stop-joins")
        owner.start(flow: flow, watcher: FixturePath(), makeNative: { _ in try NativeSession(mode: 1) }, configure: { $0(nil) },
                    completion: { error = $0; completed.signal() }, failed: { _ in })
        try SelfTests.wait(completed); try SelfTests.require(error != nil, "pending-settings-prevents-overlap")
        configureReply?(nil)
        owner.start(flow: flow, watcher: FixturePath(), makeNative: { _ in try NativeSession(mode: 1) }, configure: { $0(nil) },
                    completion: { error = $0; completed.signal() }, failed: { _ in completed.signal() })
        try SelfTests.wait(completed); try SelfTests.require(error == nil, "provider-recreated-after-callback")
        path.callback?(nil); second.callback?(nil); configureReply?(BridgeFailure(code: -71))
        try SelfTests.require(completed.wait(timeout: .now() + 0.05) == .timedOut, "old-generation-ignored")
        owner.stop { stopped.signal() }; try SelfTests.wait(stopped)
        try SelfTests.require(fc_ios_handles() == 0, "provider-final-cleanup")

        // A slow session: the start is reported at once, a late refusal ends the tunnel.
        let patient = ProviderLifecycle(grace: 0.05)
        var late: Error?
        native = nil
        patient.start(flow: flow, watcher: FixturePath(), makeNative: { _ in let session = try NativeSession(mode: 4); native = session; return session },
                      configure: { $0(nil) }, completion: { error = $0; completed.signal() }, failed: { late = $0; completed.signal() })
        try SelfTests.wait(completed)
        try SelfTests.require(error == nil && native?.state == 1, "provider-reports-slow-start")
        try SelfTests.ready(native!)
        patient.stop { stopped.signal() }; try SelfTests.wait(stopped)
        try SelfTests.require(late == nil && fc_ios_handles() == 0, "provider-slow-start-stops-cleanly")
        let refusedPath = FixturePath()
        patient.start(flow: flow, watcher: refusedPath, makeNative: { _ in try NativeSession(mode: 5) },
                      configure: { $0(nil) }, completion: { error = $0; completed.signal() }, failed: { late = $0; completed.signal() })
        try SelfTests.wait(completed); try SelfTests.wait(completed)
        try SelfTests.require(error == nil && (late as? BridgeFailure)?.code == -13 && refusedPath.stopped && fc_ios_handles() == 0, "provider-late-refusal-ends-tunnel")
    }
}
