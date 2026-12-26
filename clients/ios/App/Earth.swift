import SwiftUI

/// What the map and the globe say about the VPN. Every state has its own sign and its own line, not only a colour.
enum RouteSign { case off, connecting, connected, failed, offline, closed }

/// The Earth of the route, the same as in the Android application (Globe.java): places, the land and turning. A place is
/// a point of a ball of radius 1: x points to 90 degrees east, y to the North Pole, z to Greenwich on the equator.
enum Earth {
    typealias Place = SIMD3<Double>
    static let degree = Double.pi / 180
    /// The centre of the city: nobody promises that a server stands in this very street.
    static let amsterdam = at(4.9, 52.37)
    static let dots = land(read("land-dots"))
    static let shores = outline(read("coast"))
    static let net = grid(apart: 20, step: 8)

    static func at(_ lon: Double, _ lat: Double) -> Place { Place(cos(lat * degree) * sin(lon * degree), sin(lat * degree), cos(lat * degree) * cos(lon * degree)) }
    static func longitude(_ place: Place) -> Double { atan2(place.x, place.z) / degree }
    static func latitude(_ place: Place) -> Double { asin(max(-1, min(1, place.y))) / degree }

    private static func read(_ name: String) -> [UInt8] {
        guard let file = Bundle.main.url(forResource: name, withExtension: "bin"), let data = try? Data(contentsOf: file) else { return [] }
        return [UInt8](data)
    }
    /// Dots of the land: rows 1.35 degrees apart from south to north, one bit for each dot.
    static func land(_ bits: [UInt8]) -> [Place] {
        var found = [Place](), index = 0
        for row in -66...66 {
            let lat = Double(row) * 1.35, count = max(1, Int((360 * cos(lat * degree) / 1.35 + 0.5).rounded(.down)))
            for k in 0..<count {
                if index >> 3 < bits.count, bits[index >> 3] >> UInt8(index & 7) & 1 == 1 { found.append(at(-180 + (Double(k) + (row % 2 == 0 ? 0 : 0.5)) * 360 / Double(count), lat)) }
                index += 1
            }
        }
        return found
    }
    /// Shores of the whole Earth: closed rings of longitude and latitude. A land on the 180th meridian goes on past it.
    static func outline(_ data: [UInt8]) -> [[CGPoint]] {
        var rings = [[CGPoint]](), next = 0
        func number() -> Int {
            var value = 0, shift = 0
            while next < data.count {
                let part = Int(data[next]); next += 1
                value |= (part & 127) << shift; shift += 7
                if part < 128 { break }
            }
            return value
        }
        func signed() -> Int { let value = number(); return value >> 1 ^ -(value & 1) }
        while next < data.count {
            var x = 0, y = 0
            rings.append((0..<number()).map { _ in x += signed(); y += signed(); return CGPoint(x: Double(x) / 20, y: Double(y) / 20) })
        }
        return rings
    }
    private static func grid(apart: Int, step: Int) -> [[Place]] {
        stride(from: -180, to: 180, by: apart).map { lon in stride(from: -80, through: 80, by: step).map { at(Double(lon), Double($0)) } }
            + stride(from: -60, through: 80, by: apart).map { lat in stride(from: -180, through: 180, by: step).map { at(Double($0), Double(lat)) } }
    }
    /// The arc of the great circle between two places. It rises above the ground in the middle; a short one is lower.
    static func way(_ from: Place, _ to: Place, parts: Int, lift: Double) -> [Place] {
        let turn = acos(max(-1, min(1, (from * to).sum()))), full = sin(turn), rise = lift * min(1.2, turn / degree / 44)
        return (0...parts).map { part in
            let t = Double(part) / Double(parts), a = full < 1e-6 ? 1 - t : sin((1 - t) * turn) / full, b = full < 1e-6 ? t : sin(t * turn) / full
            return (from * a + to * b) * (1 + rise * sin(.pi * t))
        }
    }

    /// How the globe is turned: the longitude in the middle and the tilt of the North Pole towards the reader.
    struct Turn: Equatable {
        let lon, tilt: Double
        /// The server stands above the middle; when the place of the device is known, the globe stops halfway between them.
        static func start(_ server: Place?, _ here: Place?) -> Turn {
            let city = server ?? amsterdam, lon = longitude(city), by = here.map { max(-65, min(65, short(longitude($0) - lon) / 2)) } ?? 4
            let a = city.y, b = (city.x * city.x + city.z * city.z).squareRoot() * cos(by * degree)
            return Turn(lon: lon + by, tilt: max(-14, min(40, (acos(min(1, 0.45 / (a * a + b * b).squareRoot())) - atan2(b, a)) / degree)))
        }
        private static func short(_ by: Double) -> Double { ((by.truncatingRemainder(dividingBy: 360) + 540).truncatingRemainder(dividingBy: 360)) - 180 }
        /// Part of the way to another turn, by the short side.
        func towards(_ to: Turn, _ part: Double) -> Turn { Turn(lon: lon + Turn.short(to.lon - lon) * part, tilt: tilt + (to.tilt - tilt) * part) }
        /// How long the way to another turn takes, in seconds.
        func time(to: Turn) -> Double { 1.1 + 0.006 * abs(Turn.short(to.lon - lon)) }
        func near(_ to: Turn) -> Bool { abs(Turn.short(to.lon - lon)) + abs(tilt - to.tilt) < 0.5 }
        /// Turned by a finger; the poles never go over the edge.
        func by(_ lon: Double, _ tilt: Double) -> Turn { Turn(lon: self.lon + lon, tilt: max(-60, min(80, self.tilt + tilt))) }
        /// Right, down and towards the reader.
        var place: (Place) -> Place {
            let cl = cos(lon * degree), sl = sin(lon * degree), ct = cos(tilt * degree), st = sin(tilt * degree)
            return { p in let f = p.z * cl + p.x * sl; return Place(p.x * cl - p.z * sl, st * f - ct * p.y, st * p.y + ct * f) }
        }
    }
}

/// When the short movements of a map began: the dots of a new connection run for three times 1.4 seconds, a wave goes
/// three times for 1.3 seconds round the server that was pressed in the list. Both begin with a press only.
struct Steps: Equatable {
    var march = Date.distantPast, wave = Date.distantPast
    var end: Date { max(march.addingTimeInterval(4.2), wave.addingTimeInterval(3.9)) }
    /// How far the dots have gone, in points.
    func gone(_ now: Date) -> Double { let t = now.timeIntervalSince(march); return t < 0 || t >= 4.2 ? 0 : t / 1.4 * 20 }
    /// The size of the wave and how much of it is seen.
    func ring(_ now: Date) -> (size: Double, seen: Double)? {
        let t = now.timeIntervalSince(wave)
        guard t >= 0, t < 3.9 else { return nil }
        let left = 1 - (t / 1.3).truncatingRemainder(dividingBy: 1), far = 1 - left * left
        return (1 + 1.6 * far, 0.9 * (1 - far))
    }
}

/// The flat map of the main screen: the whole world, its land in small dots, and the round dots of the route.
struct FlatMap: View {
    let sign: RouteSign, server: Earth.Place?, here: Earth.Place?, ink: Tint
    /// The whole world is fitted into the frame; otherwise it takes the whole width, and its south is cut off.
    var whole = true
    var steps = Steps()

    var body: some View {
        let sign = sign, server = server, here = here, ink = ink, whole = whole, steps = steps
        return ZStack {
            FlatGround(dark: sign == .offline, whole: whole).equatable()
            TimelineView(Frames(end: steps.end)) { moment in
                Canvas { board, size in
                    guard let server = server, sign != .closed else { return }
                    let world = FlatMap.world(size, whole), to = FlatMap.spot(world, server)
                    if let here = here {
                        let from = FlatMap.spot(world, here), line = sign == .offline ? Look.amber : ink
                        if sign == .connecting || sign == .connected || sign == .failed {
                            FlatMap.way(board, from, to, high: size.height, ink: line, gone: steps.gone(moment.date), broken: sign == .failed)
                        }
                        board.disc(from, 4, line)
                    }
                    if let ring = steps.ring(moment.date) { board.circle(to, 6 * ring.size, Look.amber.thin(ring.seen)) }
                    board.disc(to, 4, Look.amber)
                }
            }
        }
    }

    /// The place of the world inside a frame of this size: from 85 degrees north to 60 south.
    static func world(_ size: CGSize, _ whole: Bool) -> CGRect {
        let w = whole ? min(size.width - 10, (size.height - 10) * 360 / 145) : size.width - 10, h = w * 145 / 360
        return CGRect(x: (size.width - w) / 2, y: whole ? (size.height - h) / 2 : 5 - 5 / 145 * h, width: w, height: h)
    }
    static func spot(_ world: CGRect, _ place: Earth.Place) -> CGPoint {
        CGPoint(x: world.minX + CGFloat((Earth.longitude(place) + 180) / 360) * world.width, y: world.minY + CGFloat((85 - Earth.latitude(place)) / 145) * world.height)
    }
    /// Dots of the land: how many steps from the left, and the number of the row. Rows below `shown` are left out.
    static let step: CGFloat = 2.3, row = step * 0.8660254
    static func land(_ world: CGSize, shown: CGFloat) -> [CGPoint] {
        let rows = Int((min(world.height, shown) / row).rounded(.up)), turn = world.width / step
        guard rows > 0 else { return [] }
        var cuts = [[CGFloat]](repeating: [], count: rows), dots = [CGPoint]()
        for ring in Earth.shores {
            guard var before = ring.last else { continue }
            for next in ring {
                let from = (85 - before.y) / 145 * world.height / row, to = (85 - next.y) / 145 * world.height / row
                // This piece of the shore crosses the rows between its two ends.
                var at = max(0, Int(min(from, to).rounded(.up)))
                while at < rows, CGFloat(at) < max(from, to) {
                    let part = (CGFloat(at) - from) / (to - from), x = (before.x + part * (next.x - before.x) + 180) / 360 * turn - CGFloat(at & 1) / 2
                    // What goes on past one edge of the map comes in at the other.
                    cuts[at] += [x, x + turn]
                    at += 1
                }
                before = next
            }
        }
        for at in 0..<rows {
            let line = cuts[at].sorted(), shift = CGFloat(at & 1) / 2, last = Int((turn - shift).rounded(.up)) - 1
            for k in stride(from: 0, to: line.count - 1, by: 2) {
                let from = max(0, Int(line[k].rounded(.up))), to = min(last, Int(line[k + 1].rounded(.down)))
                if from <= to { for dot in from...to { dots.append(CGPoint(x: (CGFloat(dot) + shift) * step, y: CGFloat(at) * row)) } }
            }
        }
        return dots
    }
    /// Round dots from the device to the server; after a failure there is a cross in the middle.
    private static func way(_ board: GraphicsContext, _ from: CGPoint, _ to: CGPoint, high: CGFloat, ink: Tint, gone: Double, broken: Bool) {
        let top = min(from.y, to.y) - (high + 2) * 0.16
        var line = Path()
        line.move(to: from); line.addCurve(to: to, control1: CGPoint(x: from.x, y: top), control2: CGPoint(x: to.x, y: top))
        board.stroke(line, with: .color(ink.color), style: StrokeStyle(lineWidth: 3.2, lineCap: .round, dash: [0.001, 10], dashPhase: CGFloat(-gone)))
        if broken { board.cross(CGPoint(x: (from.x + to.x) / 2, y: (from.y + 6 * top + to.y) / 8), size: 8, arm: 3, width: 1.4, under: Look.background) }
    }
}

/// What stands still on the flat map. It is drawn again only when its size or its brightness changes.
struct FlatGround: View, Equatable {
    let dark: Bool, whole: Bool
    @Environment(\.displayScale) private var scale
    static func == (a: FlatGround, b: FlatGround) -> Bool { a.dark == b.dark && a.whole == b.whole }

    var body: some View {
        let dark = dark, whole = whole, scale = scale
        return Canvas { board, size in
            let world = FlatMap.world(size, whole)
            guard world.width > 0, world.height > 0 else { return }
            var grid = Path(), land = Path()
            for x in stride(from: 0, to: world.width, by: 16) { grid.move(to: CGPoint(x: world.minX + x, y: world.minY)); grid.addLine(to: CGPoint(x: world.minX + x, y: world.maxY)) }
            for y in stride(from: 0, to: world.height, by: 16) { grid.move(to: CGPoint(x: world.minX, y: world.minY + y)); grid.addLine(to: CGPoint(x: world.maxX, y: world.minY + y)) }
            board.stroke(grid, with: .color(Look.frame.thin(0.18).color), lineWidth: 0.5)
            // A dot is one point wide, so the land is equally bright however sharp the screen is. It takes whole pixels and stands exactly on them:
            // no dot is blurred or paler than its neighbours.
            let pixels = max(1, scale.rounded()), side = pixels / scale, shift = pixels.truncatingRemainder(dividingBy: 2) == 1 ? 0.5 / scale : 0
            for dot in FlatMap.land(world.size, shown: size.height - world.minY + 2) {
                let x = ((world.minX + dot.x) * scale).rounded(.down) / scale + shift, y = ((world.minY + dot.y) * scale).rounded(.down) / scale + shift
                let box = CGRect(x: x - side / 2, y: y - side / 2, width: side, height: side)
                if pixels < 3 { land.addRect(box) } else { land.addEllipse(in: box) }
            }
            // The land has the colour it had on the maps of the earlier windows. A round dot of one or two pixels is a square with less light.
            board.fill(land, with: .color(Look.logo.thin((dark ? 0.28 : 0.47) * (pixels < 3 ? 0.785 : 1)).color))
        }
    }
}

extension GraphicsContext {
    func disc(_ at: CGPoint, _ r: CGFloat, _ ink: Tint) { fill(Path(ellipseIn: CGRect(x: at.x - r, y: at.y - r, width: 2 * r, height: 2 * r)), with: .color(ink.color)) }
    func circle(_ at: CGPoint, _ r: CGFloat, _ ink: Tint, _ width: CGFloat = 1) { stroke(Path(ellipseIn: CGRect(x: at.x - r, y: at.y - r, width: 2 * r, height: 2 * r)), with: .color(ink.color), lineWidth: width) }
    /// The mark of a connection that failed.
    func cross(_ at: CGPoint, size: CGFloat, arm: CGFloat, width: CGFloat, under: Tint) {
        var arms = Path()
        arms.move(to: CGPoint(x: at.x - arm, y: at.y - arm)); arms.addLine(to: CGPoint(x: at.x + arm, y: at.y + arm))
        arms.move(to: CGPoint(x: at.x + arm, y: at.y - arm)); arms.addLine(to: CGPoint(x: at.x - arm, y: at.y + arm))
        disc(at, size, under); circle(at, size, Look.coral); stroke(arms, with: .color(Look.coral.color), lineWidth: width)
    }
}
