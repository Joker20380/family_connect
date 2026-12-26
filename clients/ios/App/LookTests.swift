import Foundation
import NetworkExtension

/// Isolated checks of what the look works out by itself: the words in both languages, the movement and the sizes of the
/// pages, the maps, and the answer about the load of the server. Nothing is drawn, and nothing is asked of the network.
enum LookTests {
    private static func cyrillic(_ text: String) -> Bool { text.unicodeScalars.contains { (0x400...0x4ff).contains($0.value) } }
    private static func bad(_ code: Int, _ mode: String) -> Failure { Failure(kind: .session(code), mode: mode, at: Date(), stage: "", words: { "" }) }

    /// Every sentence about a code, in the language that is set.
    private static func sentences() -> [String] {
        let statuses: [NEVPNStatus] = [.invalid, .disconnected, .connecting, .connected, .reasserting, .disconnecting]
        var said = statuses.flatMap { [Texts.headline($0), Texts.action($0)] } + Texts.stages.map(Texts.step) + Texts.limits
        for mode in TunnelPlan.modes {
            var info = SessionInfo()
            info.transport = mode
            for stage in Texts.stages { info.stage = stage; said.append(Texts.stage(info, mode: mode)) }
            for code in [-5, -6, -7, -8, -10, -11, -12, -13, -14, -15, -16, -17, -99] { said += [Texts.failure(code: code, mode: mode), Texts.brief(bad(code, mode))] }
            said += [Texts.modeNotReady(mode), Texts.fileStored(mode)]
        }
        for code in ["access_rejected", "invalid_invitation", "rate_limited", "service_unavailable", "invalid_response", "clock_mismatch", "request_timeout", "tls_failed",
                     "network_unavailable", "cancelled", "identity_rejected", "activation_rejected", "activation_expired", "activation_rollback", "activation_unsupported", "never_heard_of"] {
            said.append(Texts.friends(code))
        }
        let all = Texts.everything
        return said + [Texts.accessActive, Texts.accessRevoked, Texts.accessUnknown, Texts.alreadyActive, Texts.startRefused, Texts.configurationMismatch, Texts.fileRejected,
                       Texts.device, all.title, all.name, all.note, all.only, all.short, Texts.limited, Texts.files, Texts.key, Texts.sameLanguage, Texts.globe,
                       Texts.telegram, Texts.enter, Texts.chats, Texts.permission(NSError(domain: "x", code: 3))]
    }

    static func words() throws {
        defer { Words.russian = true }
        Words.russian = true
        let russian = sentences()
        Words.russian = false
        let english = sentences()
        try SelfTests.require(russian.count == english.count && russian.count > 150, "two-languages-say-the-same-things")
        for (one, other) in zip(russian, english) { try SelfTests.require(cyrillic(one) && !other.isEmpty && !cyrillic(other), "translated: " + one) }
        try SelfTests.require(Texts.plain(SafeFailure(message: "Неизвестный режим подключения.")) == "Unknown protocol.", "words-of-the-tunnel-are-translated")
        try SelfTests.require(Tongue.first(["ru-RU", "en"]) && Tongue.first(["RU"]) && !Tongue.first(["en-US", "ru"]) && !Tongue.first([]), "language-of-the-system")
        try SelfTests.require(Tongue.ru.russian && !Tongue.en.russian, "chosen-language-counts-more")
    }

    static func wheel() throws {
        let start = Date(timeIntervalSinceReferenceDate: 800_000_000)
        func after(_ seconds: Double) -> Date { start.addingTimeInterval(seconds) }
        var winding = Winding()
        try SelfTests.require(!winding.moving(start) && winding.time(start) == 0, "wheel-stands-until-a-press")
        winding.start(start)
        try SelfTests.require(winding.moving(after(26.9)) && !winding.moving(after(27)) && winding.time(after(500)) == 27 && winding.end == after(27), "three-rounds-and-no-more")
        winding.start(after(10))
        try SelfTests.require(winding.end == after(36), "another-press-begins-three-rounds-again")
        winding.finish(after(12))
        try SelfTests.require(winding.end == after(18) && !winding.moving(after(18)), "disconnecting-ends-with-the-round")
        winding.finish(after(100))
        try SelfTests.require(!winding.moving(after(100)), "a-wheel-at-rest-stays-at-rest")
        winding.start(after(200)); winding.end(after(201))
        try SelfTests.require(!winding.moving(after(201)) && Winding.marks(winding.time(after(300))) == 0, "movement-switched-off")
        let moments = Array(Frames(end: after(2)).entries(from: start, mode: .normal))
        try SelfTests.require(moments.last == after(2) && (120...123).contains(moments.count) && Array(Frames(end: start).entries(from: after(1), mode: .normal)).count == 1, "nothing-is-drawn-after-the-end")
        var steps = Steps()
        steps.march = start; steps.wave = start
        try SelfTests.require(steps.gone(after(1)) > 0 && steps.gone(after(4.3)) == 0 && steps.ring(after(1)) != nil && steps.ring(after(4)) == nil && steps.end == after(4.2), "three-waves-and-no-more")

        let lit = [(nil, 0), (0, 0), (1, 1), (34, 22), (50, 32), (84, 54), (100, 64), (140, 64)] as [(Double?, Int)]
        try SelfTests.require(lit.allSatisfy { Wheel.lit($0.0) == $0.1 }, "sections-show-the-load")
        // Words stay inside of the innermost ring and are never too small to read.
        for word in ["ПОДКЛЮЧИТЬ", "ПОДКЛЮЧАЕМ", "ПРОВЕРЯЕМ", "ОТКЛЮЧИТЬ", "ПОВТОРИТЬ", "НЕТ СЕТИ", "DISCONNECT", "NO NETWORK", "TRY AGAIN", "ПОДОЖДИТЕ"] {
            for r in stride(from: CGFloat(79), through: 128, by: 7) {
                for (simple, large) in [(false, false), (false, true), (true, false), (true, true)] {
                    let place = Wheel.places(r, simple: simple, phrase: false, large: large), line = (simple ? place.firstLine : place.secondLine) * r
                    let size = Wheel.fit(word, (simple ? place.first : place.second) * r, line: line, r: r), half = CGFloat(word.count) * 0.3 * size
                    try SelfTests.require(size >= 10 && (half * half + line * line).squareRoot() <= 0.72 * r, "word-in-the-wheel: \(word) \(r)")
                }
            }
        }
    }

    static func sizes() throws {
        for width in stride(from: CGFloat(296), through: 420, by: 31) {
            for open in [true, false] {
                var before: Room.Full?
                for height in stride(from: CGFloat(520), through: 940, by: 7) {
                    let room = Room(size: CGSize(width: width, height: height)), full = room.full(open: open), easy = room.easy(open: open), name = "\(width) x \(height)"
                    try SelfTests.require(!room.roomy && !room.low, "usual-window: " + name)
                    try SelfTests.require(full.dial.side >= 236 && full.dial.side <= min(width, 376) && 2 * full.dial.radius * Wheel.reach + 8 <= full.dial.side, "wheel-is-whole: " + name)
                    try SelfTests.require(full.map == 98 && !full.whole || full.whole && full.map >= 98 && full.map <= width * 0.45, "map-fits: " + name)
                    if let before = before { try SelfTests.require(full.map >= before.map && (full.fits || !before.fits) && full.whole || !before.whole, "more-room-shows-more: " + name) }
                    try SelfTests.require(easy.dial.side >= 200 && easy.dial.side <= 380 && 2 * easy.dial.radius * Wheel.reach <= easy.dial.side, "the-one-button-is-large: " + name)
                    before = full
                }
            }
            let large = Room(size: CGSize(width: width, height: 757), scale: 2)
            try SelfTests.require(large.roomy && !large.full(open: true).fits && large.tile > Room(size: large.size).tile, "large-text-goes-up")
        }
        // Where everything has to fit without moving: a usual phone, the smallest one, and the window of a computer.
        try SelfTests.require([(369, 757), (351, 631), (360, 640)].allSatisfy { Room(size: CGSize(width: $0.0, height: $0.1)).full(open: true).fits }, "main-page-fits")
        try SelfTests.require(Room(size: CGSize(width: 734, height: 360), lying: true).low && Look.size(14, 1) == 14 && Look.size(14, 2) == 28 && Look.size(22, 2, large: 36) == 36, "sizes-of-text")
    }

    static func maps() throws {
        try SelfTests.require(Earth.dots.count == 6694 && Earth.shores.count == 473, "maps-are-in-the-application")
        func far(_ a: Earth.Place, _ b: Earth.Place) -> Double { acos(max(-1, min(1, (a * b).sum()))) / Earth.degree }
        func land(_ lon: Double, _ lat: Double) -> Double { Earth.dots.map { far($0, Earth.at(lon, lat)) }.min() ?? 180 }
        try SelfTests.require(land(4.9, 52.4) < 1.5 && land(37.6, 55.8) < 1 && land(-150, 0) > 5 && land(-30, 40) > 3, "land-is-where-it-is")
        let place = Earth.at(-73.5, 40.7)
        try SelfTests.require(abs(Earth.longitude(place) + 73.5) < 1e-9 && abs(Earth.latitude(place) - 40.7) < 1e-9, "place-goes-there-and-back")
        let way = Earth.way(place, Earth.amsterdam, parts: 40, lift: 0.1)
        try SelfTests.require(way.count == 41 && far(way[0], place) < 1e-3 && far(way[40], Earth.amsterdam) < 1e-3 && way.allSatisfy { ($0 * $0).sum() > 0.9999 }, "route-goes-over-the-ground")
        for here in [nil, place, Earth.at(151, -34), Earth.at(-179, 60)] as [Earth.Place?] { try SelfTests.require(Earth.Turn.start(Earth.amsterdam, here).place(Earth.amsterdam).z > 0.3, "server-is-on-the-seen-side") }
        // The flat map: Amsterdam stands where it should, and the land covers a third of the frame.
        let world = FlatMap.world(CGSize(width: 367, height: 154), true), spot = FlatMap.spot(world, Earth.amsterdam)
        try SelfTests.require(abs(spot.x - world.minX - world.width * 0.5136) < 0.5 && abs(spot.y - world.minY - world.height * 0.225) < 0.5, "server-on-the-flat-map")
        let dots = FlatMap.land(world.size, shown: 999), all = world.width / FlatMap.step * world.height / FlatMap.row
        try SelfTests.require((0.25...0.45).contains(CGFloat(dots.count) / all) && dots.allSatisfy { $0.x >= 0 && $0.x <= world.width && $0.y >= 0 && $0.y <= world.height }, "land-inside-of-the-frame")
        try SelfTests.require(FlatMap.land(world.size, shown: 60).count < dots.count, "a-strip-shows-less")
    }

    static func load() throws {
        let now = Date(timeIntervalSince1970: 1_800_000_000)
        func answer(_ change: [String: Any] = [:], schema: Int = 1, more: String = "") -> ServerLoad? {
            var one: [String: Any] = ["country": "nl", "observed_at": 1_800_000_000.0 - 5, "cpu_percent": 7.5, "rx_mbps": 340, "tx_mbps": 120.5, "capacity_mbps": 1000]
            for (key, value) in change { one[key] = value }
            var root: [String: Any] = ["schema": schema, "gateways": ["nl": one]]
            if !more.isEmpty { root["more"] = more }
            return (try? JSONSerialization.data(withJSONObject: root)).flatMap { ServerLoad($0, place: "nl", now: now) }
        }
        try SelfTests.require(answer()?.number == 34 && answer()?.high == false && answer()?.estimated == false, "load-is-the-busiest-part")
        try SelfTests.require(answer(["cpu_percent": 91.0])?.number == 91 && answer(["cpu_percent": 91.0])?.high == true, "a-busy-processor-counts")
        try SelfTests.require(answer(["cpu_percent": 84.4])?.high == false && answer(["cpu_percent": 84.5])?.high == true, "orange-above-84")
        try SelfTests.require(answer(["capacity_direction": "egress"])?.number == 12 && answer(["rx_mbps": 5000])?.number == 100, "directions-and-the-limit")
        try SelfTests.require(answer(["capacity_basis": "provider-default-estimate"])?.estimated == true, "an-estimate-is-marked")
        let unknown = answer(["capacity_mbps": NSNull()])
        try SelfTests.require(unknown != nil && unknown?.number == nil && unknown?.high == false, "no-capacity-no-number")
        try SelfTests.require(answer(["observed_at": 1_800_000_000.0 - 46]) == nil && answer(["observed_at": 1_800_000_000.0 + 16]) == nil, "old-numbers-are-not-shown")
        for wrong in [["country": "ru"], ["cpu_percent": 101], ["cpu_percent": "7"], ["rx_mbps": -1], ["tx_mbps": NSNull()], ["capacity_mbps": 0], ["capacity_direction": "sideways"]] as [[String: Any]] {
            try SelfTests.require(answer(wrong) == nil, "wrong-answer-is-refused: \(wrong)")
        }
        try SelfTests.require(answer(schema: 2) == nil && answer(more: String(repeating: "x", count: 9000)) == nil && ServerLoad(Data("[]".utf8), place: "nl", now: now) == nil, "unknown-answer-is-refused")
    }

    @MainActor static func flow() throws {
        let flow = Flow(), start = Date(timeIntervalSinceReferenceDate: 800_000_000)
        func session(_ received: UInt64, _ sent: UInt64, _ stage: String = "on") -> SessionInfo { var info = SessionInfo(); info.stage = stage; info.received = received; info.sent = sent; return info }
        flow.count(session(1024, 0), start)
        try SelfTests.require(flow.down == nil, "one-number-is-no-speed")
        flow.count(session(1024 + 4096, 2048), start.addingTimeInterval(2))
        try SelfTests.require(flow.down == 2 && flow.up == 1 && flow.history == [3], "speed-between-two-numbers")
        for step in 1...60 { flow.count(session(UInt64(5120 + step * 1024), 2048), start.addingTimeInterval(2 + Double(step))) }
        try SelfTests.require(flow.history.count == Flow.past && flow.down == 1 && flow.up == 0, "the-graph-has-an-end")
        flow.count(session(0, 0), start.addingTimeInterval(63))
        try SelfTests.require(flow.down == nil && flow.history.isEmpty, "a-new-session-begins-anew")
        flow.count(session(1024, 0), start.addingTimeInterval(64)); flow.count(session(0, 0, "gateway"), start.addingTimeInterval(65))
        try SelfTests.require(flow.down == nil && flow.history.isEmpty, "no-session-no-speed")
    }

    /// Every section of the wheel is seen, and so is the gap after it; nothing stands out of the ring.
    static func sections() throws {
        func at(_ angle: Double, _ away: CGFloat) -> CGPoint { CGPoint(x: away * CGFloat(cos(angle * .pi / 180)), y: away * CGFloat(sin(angle * .pi / 180))) }
        for r in [CGFloat(79), 112, 128] {
            let width = 0.105 * r, all = Wheel.pieces(r, Wheel.sections, width: width), taken = Wheel.pieces(r, Wheel.lit(34), width: width)
            for index in 0..<Wheel.sections {
                let middle = -90 + Double(index) * Wheel.step + Wheel.wide / 2, gap = middle + Wheel.step / 2
                for away in [r - 0.42 * width, r, r + 0.42 * width] {
                    try SelfTests.require(all.contains(at(middle, away)) && !all.contains(at(gap, away)), "sections-stay-apart: \(index)")
                    try SelfTests.require(taken.contains(at(middle, away)) == (index < 22), "sections-show-the-load: \(index)")
                }
                try SelfTests.require([middle, gap].allSatisfy { !all.contains(at($0, r - 0.56 * width)) && !all.contains(at($0, r + 0.56 * width)) }, "nothing-out-of-the-ring: \(index)")
            }
        }
    }

    /// What the pages say about the VPN in every state that a build takes a picture of, in both languages.
    @MainActor static func pages() async throws {
        defer { Words.russian = true }
        try SelfTests.require(Set(Shot.all.map(\.name)).count == Shot.all.count, "every-picture-has-its-name")
        let stands: [(Shot.VPN, Stand)] = [(.off, .off), (.busy, .connecting), (.on, .connected), (.fail, .failed), (.offline, .offline), (.new, .closed)]
        for (vpn, stand) in stands {
            let tact = try await Shot(name: "words", vpn: vpn).tact(), now = Now(model: tact.model, signals: tact.signals, locator: tact.locator, shell: tact.shell)
            try SelfTests.require(now.stand == stand, "state-of-the-picture: \(stand)")
            for russian in [true, false] {
                Words.russian = russian
                for simple in [true, false] {
                    let face = now.face(simple: simple, large: false)
                    try SelfTests.require(!face.first.isEmpty && (russian || !cyrillic(face.first + face.second)), "words-in-the-wheel: \(stand)")
                }
                for text in [now.title, now.note, now.easy.title, now.easy.hint, now.sight, now.action, now.server, now.progress] {
                    try SelfTests.require(!text.isEmpty && cyrillic(text) == russian, "words-of-the-state: \(stand) \(text)")
                }
                try SelfTests.require(russian || !cyrillic(now.report), "report-in-english: \(stand)")
                for secret in [tact.model.deviceCode, "185.251", "invite/"] where !secret.isEmpty { try SelfTests.require(!now.report.contains(secret), "report-holds-nothing-private") }
            }
            Words.russian = true
        }
    }
}
