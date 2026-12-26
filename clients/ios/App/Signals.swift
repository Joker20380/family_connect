import Combine
import CoreLocation
import Foundation
import Network
#if os(iOS)
import UIKit
#else
import CoreWLAN
import IOKit.ps
#endif

/// The load of a server, as the service publishes it for all applications.
struct ServerLoad: Equatable {
    let at: Double, percent: Double?, estimated: Bool
    /// Older or newer than this it says nothing about now.
    func fresh(_ now: Date) -> Bool { (-15...45).contains(now.timeIntervalSince1970 - at) }
    /// The number that is shown; from 85 on it is high.
    var number: Int? { percent.map { Int($0.rounded()) } }
    var high: Bool { (number ?? 0) > 84 }

    init?(_ data: Data, place: String, now: Date) {
        guard data.count <= 8192, let root = try? JSONSerialization.jsonObject(with: data) as? [String: Any], root["schema"] as? Int == 1,
              let one = (root["gateways"] as? [String: Any])?[place] as? [String: Any], one["country"] as? String == place else { return nil }
        func number(_ key: String, _ range: ClosedRange<Double>) -> Double? {
            guard let value = one[key] as? Double ?? (one[key] as? Int).map(Double.init), range.contains(value) else { return nil }
            return value
        }
        let direction = one["capacity_direction"] as? String ?? "duplex"
        guard let at = number("observed_at", 0...1e12), let cpu = number("cpu_percent", 0...100), let rx = number("rx_mbps", 0...1e12), let tx = number("tx_mbps", 0...1e12),
              direction == "duplex" || direction == "egress" else { return nil }
        self.at = at; estimated = one["capacity_basis"] as? String == "provider-default-estimate"
        if one["capacity_mbps"] == nil || one["capacity_mbps"] is NSNull { percent = nil } else {
            guard let room = number("capacity_mbps", 0.001...1e9) else { return nil }
            percent = min(100, max(cpu, 100 * (direction == "egress" ? tx : max(rx, tx)) / room))
        }
        guard fresh(now) else { return nil }
    }
}

/// What connects the device, its battery, and the load of the server. The kind of the connection comes from the system
/// alone; the load is asked from the same service that gives access, and only while a page that shows it is open.
@MainActor final class Signals: ObservableObject {
    enum Net { case unknown, none, wifi, cable, mobile }
    @Published private(set) var net = Net.unknown
    @Published private(set) var load: ServerLoad?
    /// In percent; nil when the device has no battery or does not tell.
    @Published private(set) var battery: Int?
    /// Of Wi-Fi, in dBm; nil on another connection, and where the system does not tell it.
    @Published private(set) var signal: Int?
    var offline: Bool { net == .none }

    private let monitor = NWPathMonitor()
    private let web: URLSession = {
        let settings = URLSessionConfiguration.ephemeral
        settings.timeoutIntervalForRequest = 5; settings.timeoutIntervalForResource = 5
        settings.requestCachePolicy = .reloadIgnoringLocalCacheData; settings.urlCache = nil
        settings.httpCookieStorage = nil; settings.httpShouldSetCookies = false
        return URLSession(configuration: settings, delegate: Straight(), delegateQueue: nil)
    }()
    private static let address = URL(string: "https://185.251.89.19:8443/status/server-load.json")!
    /// An answer that sends elsewhere is not an answer.
    private final class Straight: NSObject, URLSessionTaskDelegate {
        func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse, newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) { completionHandler(nil) }
    }

    deinit { monitor.cancel(); web.invalidateAndCancel() }

    func watch() {
        guard monitor.pathUpdateHandler == nil else { return }
        monitor.pathUpdateHandler = { [weak self] path in
            // The tunnel of this application is an interface too; what carries it stands further on in the list.
            let real = path.availableInterfaces.lazy.compactMap { one -> Net? in
                switch one.type { case .wifi: return .wifi; case .wiredEthernet: return .cable; case .cellular: return .mobile; default: return nil }
            }.first
            let net = path.status == .satisfied ? real ?? .unknown : Net.none
            Task { @MainActor in self?.found(net) }
        }
        monitor.start(queue: DispatchQueue(label: "path"))
    }
    private func found(_ next: Net) { if next != net { net = next } }

    /// Asks once. A load that is too old is not shown.
    func ask() async {
        if let answer = try? await web.data(from: Signals.address), (answer.1 as? HTTPURLResponse)?.statusCode == 200, let next = ServerLoad(answer.0, place: "nl", now: Date()) { load = next }
        if let load = load, !load.fresh(Date()) { self.load = nil }
        #if os(iOS)
        UIDevice.current.isBatteryMonitoringEnabled = true
        let level = UIDevice.current.batteryLevel, next = level < 0 ? nil : Int((level * 100).rounded())
        #else
        let next = Signals.charge, strength = net == .wifi ? CWWiFiClient.shared().interface()?.rssiValue() : nil, heard = strength.flatMap { $0 < 0 ? $0 : nil }
        if heard != signal { signal = heard }
        #endif
        if next != battery { battery = next }
    }
    #if os(macOS)
    /// The battery of a portable Mac.
    private static var charge: Int? {
        guard let all = IOPSCopyPowerSourcesInfo()?.takeRetainedValue(), let list = IOPSCopyPowerSourcesList(all)?.takeRetainedValue() as? [CFTypeRef] else { return nil }
        for one in list {
            guard let about = IOPSGetPowerSourceDescription(all, one)?.takeUnretainedValue() as? [String: Any], about[kIOPSTypeKey] as? String == kIOPSInternalBatteryType,
                  let now = about[kIOPSCurrentCapacityKey] as? Int, let full = about[kIOPSMaxCapacityKey] as? Int, full > 0 else { continue }
            return min(100, now * 100 / full)
        }
        return nil
    }
    #endif

    /// Values for a picture or a check, without a network.
    func pretend(net: Net, load: ServerLoad?, battery: Int?, signal: Int? = nil) { self.net = net; self.load = load; self.battery = battery; self.signal = signal }
}

/// The traffic of the tunnel: what the running session has counted, second by second.
@MainActor final class Flow: ObservableObject {
    nonisolated static let past = 49
    /// Kilobytes a second; nil while nothing is known.
    @Published private(set) var down: Double?
    @Published private(set) var up = 0.0
    @Published private(set) var history: [Double] = []
    private var last: (at: Date, received: UInt64, sent: UInt64)?

    func count(_ session: SessionInfo, _ now: Date = Date()) {
        guard session.stage == "on" else { last = nil; if down != nil { forget() }; return }
        if let last = last, now > last.at, session.received >= last.received, session.sent >= last.sent {
            let part = 1 / now.timeIntervalSince(last.at) / 1024
            let down = Double(session.received - last.received) * part, up = Double(session.sent - last.sent) * part
            self.down = down; self.up = up; history = (history + [down + up]).suffix(Flow.past)
        } else if down != nil { forget() }
        last = (now, session.received, session.sent)
    }
    private func forget() { down = nil; up = 0; history = [] }
    func pretend(down: Double, up: Double) {
        self.down = down; self.up = up
        let all = down + up
        history = (0..<Flow.past).map { second in
            let at = Double(second), wave: Double = 0.62 * sin(at * 0.47) + 0.38 * sin(at * 1.7)
            return all * (0.16 + 0.84 * abs(wave))
        }
    }
}

/// The approximate place of this device, only for the map and the globe. It is asked for after a press; the system decides
/// itself whether to answer. The place lives in the memory of the application: it is never saved, sent or logged.
@MainActor final class Locator: NSObject, ObservableObject, CLLocationManagerDelegate {
    enum Answer { case none, asking, found, denied, unknown }
    @Published private(set) var here: Earth.Place?
    @Published private(set) var answer = Answer.none
    private var manager: CLLocationManager?

    func ask() {
        guard answer != .asking else { return }
        let manager = self.manager ?? CLLocationManager()
        if self.manager == nil { self.manager = manager; manager.desiredAccuracy = kCLLocationAccuracyReduced; manager.delegate = self }
        switch manager.authorizationStatus {
        case .notDetermined: answer = .asking; manager.requestWhenInUseAuthorization()
        case .denied, .restricted: answer = .denied
        default: answer = .asking; manager.requestLocation()
        }
    }
    func forget() { here = nil; answer = .none }
    func pretend(_ place: Earth.Place?) { here = place; answer = place == nil ? .none : .found }

    nonisolated func locationManagerDidChangeAuthorization(_ manager: CLLocationManager) { Task { @MainActor in allowed() } }
    nonisolated func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        guard let place = locations.last?.coordinate else { return }
        // About ten kilometres: enough for a dot on the map.
        let lon = (place.longitude * 10).rounded() / 10, lat = (place.latitude * 10).rounded() / 10
        Task { @MainActor in if answer == .asking { here = Earth.at(lon, lat); answer = .found } }
    }
    nonisolated func locationManager(_ manager: CLLocationManager, didFailWithError error: Error) {
        let refused = (error as? CLError)?.code == .denied
        Task { @MainActor in if answer == .asking { answer = refused ? .denied : .unknown } }
    }
    private func allowed() {
        guard answer == .asking, let manager = manager else { return }
        switch manager.authorizationStatus {
        case .notDetermined: return
        case .denied, .restricted: answer = .denied
        default: manager.requestLocation()
        }
    }
}
