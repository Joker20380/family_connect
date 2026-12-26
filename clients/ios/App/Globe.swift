import SwiftUI

/// The whole globe of the «Маршрут» page, the same as in the Android application (RouteMapView.java). The line joins two
/// places; it is not the real way of the traffic. The place of the device is only drawn: it is never saved, sent or logged.
struct Globe: View {
    let sign: RouteSign, server: Earth.Place?, here: Earth.Place?
    /// The name beside the server and the word beside the device.
    let name, word: String
    let ink: Tint
    /// With a table and its beam where there is room for them.
    var table = true
    let motion: Bool
    var steps = Steps()

    @Environment(\.textScale) private var scale
    /// How a finger has turned the globe; nil while it stands at the server.
    @State private var hand: Earth.Turn?
    @State private var grabbed: Earth.Turn?
    @State private var flight = Flight()
    @State private var memory = Memory()

    /// The way back to the server.
    struct Flight { var from: Earth.Turn?, began = Date.distantPast }
    /// Where the words stood last: while the globe is being turned they stay there until another place is really better.
    final class Memory { var corner = -1, beside = -1 }

    private var home: Earth.Turn { .start(server, sign == .closed ? nil : here) }
    private var landing: Date { flight.from.map { flight.began.addingTimeInterval($0.time(to: home)) } ?? .distantPast }
    private func turn(_ now: Date) -> Earth.Turn {
        if let hand = hand { return hand }
        guard let from = flight.from, now < landing else { return home }
        let t = max(0, now.timeIntervalSince(flight.began)) / from.time(to: home)
        return from.towards(home, t < 0.5 ? 4 * t * t * t : 1 - pow(2 - 2 * t, 3) / 2)
    }
    private func back(from: Earth.Turn) {
        hand = nil
        flight = motion && !from.near(home) ? Flight(from: from, began: Date()) : Flight()
    }

    var body: some View {
        GeometryReader { box in
            let ball = Ball(box.size, table: table)
            ZStack {
                GlobeGround(table: table).equatable()
                TimelineView(Frames(end: max(steps.end, landing))) { moment in
                    let picture = GlobePicture(sign: sign, server: server, here: here, name: name, word: word, ink: ink, turn: turn(moment.date), scale: scale,
                                               gone: steps.gone(moment.date), wave: steps.ring(moment.date), moving: hand != nil || moment.date < landing, memory: memory)
                    Canvas { board, size in picture.paint(board, size, Ball(size, table: table)) }
                }
            }
            .contentShape(Path(ellipseIn: CGRect(x: ball.middle.x - ball.k * 314, y: ball.middle.y - ball.k * 314, width: ball.k * 628, height: ball.k * 628)))
            .gesture(DragGesture(minimumDistance: 3).onChanged { move in
                let start = grabbed ?? turn(Date()), step = Double(56 / ball.r)
                grabbed = start; flight = Flight()
                hand = start.by(-Double(move.translation.width) * step, Double(move.translation.height) * step)
            }.onEnded { _ in grabbed = nil })
            .onTapGesture(count: 2) { back(from: turn(Date())) }
        }
        .onChange(of: home) { [home] _ in back(from: hand ?? home) }
    }

    /// The ball inside a frame: the drawing is made for a ball of radius 265, and every line in it stays one point thin.
    struct Ball {
        static let drawn: CGFloat = 265
        let r, k: CGFloat, middle: CGPoint
        init(_ size: CGSize, table: Bool) {
            // The table goes on past the edge of the frame; a globe without it stands in the middle.
            k = table ? min(size.width * 0.37 / Ball.drawn, (size.height - 14) / 712) : min(size.width * 0.32 / Ball.drawn, (size.height - 18) / 640)
            r = k * Ball.drawn
            middle = CGPoint(x: size.width / 2, y: 14 + (table ? 0 : max(0, size.height - 18 - 640 * k) / 2) + 326 * k)
        }
        /// From the units of the drawing to points of the screen.
        var fit: CGAffineTransform { CGAffineTransform(a: k, b: 0, c: 0, d: k, tx: middle.x, ty: middle.y) }
    }
    static let lines = Tint(0x6b9489), edge = Tint(0x142c28)
    /// Half of an ellipse round the ball: its front or its back.
    static func half(_ a: CGFloat, _ b: CGFloat, y: CGFloat, front: Bool) -> Path {
        var path = Path()
        path.addRelativeArc(center: .zero, radius: 1, startAngle: .degrees(front ? 0 : 180), delta: .degrees(180))
        return path.applying(CGAffineTransform(a: a, b: 0, c: 0, d: b, tx: 0, ty: y))
    }
}

/// What does not turn: the light behind the globe, the table with its beam, and the sea.
struct GlobeGround: View, Equatable {
    let table: Bool
    var body: some View {
        let table = table
        return Canvas { board, size in
            let ball = Globe.Ball(size, table: table), fit = ball.fit, lines = Globe.lines
            func draw(_ path: Path, _ ink: Tint) { board.stroke(path.applying(fit), with: .color(ink.color), lineWidth: 1) }
            func at(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: x, y: y).applying(fit) }
            var light = board
            let high = size.height * 0.66 / (size.width * 0.72)
            light.translateBy(x: size.width / 2, y: size.height * 0.45); light.scaleBy(x: 1, y: high)
            light.fill(Path(CGRect(x: -size.width, y: -size.height / high, width: 2 * size.width, height: 2 * size.height / high)), with: .radialGradient(
                Gradient(stops: [.init(color: Globe.edge.color, location: 0), .init(color: Look.surface.color, location: 0.46), .init(color: Look.background.color, location: 1)]),
                center: .zero, startRadius: 0, endRadius: size.width * 0.72))
            if table {
                let top = Sign.path("M-440 358L-240 278H240L440 358L262 438H-262Z"), inner = Sign.path("M-392 358L-214 290H214L392 358L234 424H-234Z")
                board.fill(top.applying(fit), with: .color(Tint(0x0d1c1a).color)); draw(top, Look.frame)
                draw(Sign.path("M-440 358V382L-262 462H262L440 382V358M-262 438V462M262 438V462"), Look.frame)
                board.fill(inner.applying(fit), with: .color(Look.mint.thin(0.05).color)); draw(inner, lines.thin(0.7))
                for (a, b, alpha) in [(250, 42, 0.5), (196, 32, 0.7), (96, 15, 0.5)] as [(CGFloat, CGFloat, Double)] {
                    draw(Path(ellipseIn: CGRect(x: -a, y: 356 - b, width: 2 * a, height: 2 * b)), lines.thin(alpha))
                }
                draw(Sign.path("M-392 358H392M0 290V424"), lines.thin(0.25))
                var beam = Globe.half(196, 32, y: 356, front: true)
                beam.addLine(to: CGPoint(x: -150, y: 204)); beam.addLine(to: CGPoint(x: 150, y: 204)); beam.closeSubpath()
                board.fill(beam.applying(fit), with: .linearGradient(Gradient(colors: [Look.mint.thin(0.13).color, Look.mint.thin(0).color]), startPoint: at(0, 388), endPoint: at(0, 204)))
            }
            for (a, b) in [(228, 20), (244, 23)] as [(CGFloat, CGFloat)] { draw(Globe.half(a, b, y: 160, front: false), lines.thin(0.35)) }
            // The sea is a little lighter where the light falls on it.
            let sea = Path(ellipseIn: CGRect(x: -265, y: -265, width: 530, height: 530)).applying(fit)
            board.fill(sea, with: .radialGradient(
                Gradient(stops: [.init(color: Look.chosen.color, location: 0), .init(color: Look.surface.color, location: 0.7), .init(color: Globe.edge.color, location: 1)]),
                center: at(-42.4, -84.8), startRadius: 0, endRadius: 413.4 * ball.k))
            board.stroke(sea, with: .color(lines.color), lineWidth: 1)
        }
    }
}

/// One picture of what turns and of the route.
struct GlobePicture {
    let sign: RouteSign, server: Earth.Place?, here: Earth.Place?, name, word: String, ink: Tint, turn: Earth.Turn, scale: CGFloat
    let gone: Double, wave: (size: Double, seen: Double)?, moving: Bool, memory: Globe.Memory

    private var big: CGFloat { min(max(scale, 1), 2) - 1 }
    /// Points of the line from the device to the server; a point behind the ball is nil.
    private func way(_ ball: Globe.Ball, _ place: (Earth.Place) -> Earth.Place) -> [CGPoint?] {
        guard let here = here, let server = server, sign != .closed else { return [] }
        return Earth.way(here, server, parts: 48, lift: 0.13).map { point in
            let p = place(point)
            return p.z > 0 || p.x * p.x + p.y * p.y > 1 ? CGPoint(x: ball.middle.x + CGFloat(p.x) * ball.r, y: ball.middle.y + CGFloat(p.y) * ball.r) : nil
        }
    }

    func paint(_ board: GraphicsContext, _ size: CGSize, _ ball: Globe.Ball) {
        let fit = ball.fit, place = turn.place, lines = Globe.lines, units = Double(Globe.Ball.drawn)
        func draw(_ path: Path, _ ink: Tint, _ width: CGFloat = 1) { board.stroke(path.applying(fit), with: .color(ink.color), lineWidth: width) }
        var net = Path(), land = Path()
        for row in Earth.net {
            var pen = false
            for point in row {
                let p = place(point)
                guard p.z >= 0 else { pen = false; continue }
                let at = CGPoint(x: p.x * units, y: p.y * units)
                if pen { net.addLine(to: at) } else { net.move(to: at) }
                pen = true
            }
        }
        draw(net, lines.thin(0.16))
        let dot = 1.35 * ball.k
        for point in Earth.dots {
            let p = place(point)
            if p.z > 0.09 { land.addEllipse(in: CGRect(x: ball.middle.x + CGFloat(p.x) * ball.r - dot, y: ball.middle.y + CGFloat(p.y) * ball.r - dot, width: 2 * dot, height: 2 * dot)) }
        }
        board.fill(land, with: .color(Look.mint.thin(sign == .offline ? 0.34 : 0.58).color))

        let known = sign == .closed ? nil : server.map(place), pin = known.map { CGPoint(x: $0.x * units, y: $0.y * units) } ?? .zero, shown = known.map { max(0, min(1, $0.z * 6)) } ?? 0
        if shown > 0 {
            var sight = Path()
            func line(_ x: CGFloat, _ y: CGFloat, _ x2: CGFloat, _ y2: CGFloat) { if x2 > x || y2 > y { sight.move(to: CGPoint(x: x, y: y)); sight.addLine(to: CGPoint(x: x2, y: y2)) } }
            let across = max(0, 265 * 265 - pin.y * pin.y).squareRoot(), along = max(0, 265 * 265 - pin.x * pin.x).squareRoot()
            line(-across, pin.y, pin.x - 26, pin.y); line(pin.x + 26, pin.y, across, pin.y); line(pin.x, -along, pin.x, pin.y - 30); line(pin.x, pin.y + 30, pin.x, along)
            draw(sight, ink.thin(0.45 * shown))
        }
        ring(board, ball)

        let way = way(ball, place)
        route(board, size, way)
        let to = pin.applying(fit)
        var phone = CGRect.null
        if let here = here, sign != .closed {
            let p = place(here), seen = max(0, min(1, p.z * 6)), at = CGPoint(x: ball.middle.x + CGFloat(p.x) * ball.r, y: ball.middle.y + CGFloat(p.y) * ball.r)
            if seen > 0 { phone = device(board, size, ball, at, seen, way, to) }
        }
        if shown > 0 { pinned(board, size, to, shown, way, phone) }
    }

    /// The rings with their degrees; the outer one turns with the globe.
    private func ring(_ board: GraphicsContext, _ ball: Globe.Ball) {
        let lines = Globe.lines, k = ball.k
        func circle(_ r: CGFloat, _ alpha: Double) { board.circle(ball.middle, r * k, lines.thin(alpha)) }
        circle(273, 0.45); circle(302, 0.5)
        var low = Path(), high = Path()
        for angle in stride(from: 0, to: 360, by: 5) {
            let a = (Double(angle) - turn.lon) * Earth.degree, x = CGFloat(cos(a)), y = CGFloat(sin(a)), end: CGFloat = angle % 10 == 0 ? 314 : 308
            let from = CGPoint(x: x * 302, y: y * 302), to = CGPoint(x: x * end, y: y * end)
            if angle % 10 == 0 { high.move(to: from); high.addLine(to: to) } else { low.move(to: from); low.addLine(to: to) }
        }
        board.stroke(low.applying(ball.fit), with: .color(lines.thin(0.5).color), lineWidth: 1)
        board.stroke(high.applying(ball.fit), with: .color(lines.color), lineWidth: 1)
        for angle in stride(from: 0, to: 360, by: 30) {
            var part = board
            part.translateBy(x: ball.middle.x, y: ball.middle.y); part.rotate(by: .degrees(Double(angle) - turn.lon))
            part.word("\(angle)°", .regular, 9.5, Look.muted, CGPoint(x: 0, y: -326 * k))
        }
        board.fill(Sign.path("M0 -296L-9 -278H9Z").applying(ball.fit), with: .color(Look.amber.color))
        for (a, b) in [(228, 20), (244, 23)] as [(CGFloat, CGFloat)] { board.stroke(Globe.half(a, b, y: 160, front: true).applying(ball.fit), with: .color(lines.thin(0.7).color), lineWidth: 1) }
        var rim = Path()
        for angle in stride(from: 2, to: 180, by: 4) {
            let x = CGFloat(cos(Double(angle) * Earth.degree)), y = CGFloat(sin(Double(angle) * Earth.degree))
            rim.move(to: CGPoint(x: 228 * x, y: 160 + 20 * y)); rim.addLine(to: CGPoint(x: 244 * x, y: 160 + 23 * y))
        }
        board.stroke(rim.applying(ball.fit), with: .color(lines.thin(0.45).color), lineWidth: 1)
    }

    private func route(_ board: GraphicsContext, _ size: CGSize, _ way: [CGPoint?]) {
        guard sign == .connecting || sign == .connected || sign == .failed else { return }
        var line = Path(), pen = false
        for point in way {
            if let point = point { if pen { line.addLine(to: point) } else { line.move(to: point) } }
            pen = point != nil
        }
        let dash: [CGFloat] = sign == .connected ? [] : sign == .connecting ? [6, 4] : [2, 4]
        board.stroke(line, with: .color(ink.color), style: StrokeStyle(lineWidth: 1.7, dash: dash, dashPhase: CGFloat(-gone)))
        guard sign == .failed else { return }
        // The cross stands on the part of the line that is seen, when the line is long enough for it.
        let seen = Array(way.compactMap { $0 }.drop { !CGRect(origin: .zero, size: size).contains($0) })
        if let first = seen.first, let last = seen.last, hypot(last.x - first.x, last.y - first.y) >= 56 {
            board.cross(seen[Int((Double(seen.count - 1) * 0.38).rounded())], size: 9, arm: 3.5, width: 1.5, under: Look.background)
        }
    }

    /// How many points of the line a box would hide; a box outside of the frame is the worst.
    private func points(_ box: CGRect, _ way: [CGPoint?]) -> Double { Double(way.reduce(0) { $0 + ($1.map(box.insetBy(dx: -1.5, dy: -1.5).contains) == true ? 1 : 0) }) }
    private func hides(_ box: CGRect, _ way: [CGPoint?], _ size: CGSize) -> Double {
        points(box, way) + (box.minX < 4 || box.maxX > size.width - 4 || box.minY < 1 || box.maxY > size.height - 1 ? 100 : 0)
    }

    /// The middles of the numbers on the ring.
    private func degrees(_ ball: Globe.Ball) -> [CGPoint] {
        stride(from: 0, to: 360, by: 30).map { angle in
            let a = (Double(angle) - turn.lon) * Earth.degree, r = Double(326 * ball.k) + 3.4
            return CGPoint(x: ball.middle.x + CGFloat(sin(a) * r), y: ball.middle.y - CGFloat(cos(a) * r))
        }
    }

    /// The device and its word: to the right of the mark, to the left, below or above it. Returns the place both take.
    private func device(_ board: GraphicsContext, _ size: CGSize, _ ball: Globe.Ball, _ at: CGPoint, _ seen: Double, _ way: [CGPoint?], _ server: CGPoint) -> CGRect {
        let px = 12 + 10 * big, wide = board.wide(word, .regular, px), outer = at.x < server.x ? 1 : 0, now = moving ? memory.beside : -1
        var least = Double.infinity, turn = 0, best = 0, taken = CGRect.null
        func spot(_ side: Int) -> CGPoint { CGPoint(x: at.x + (side == 0 ? 17 + wide / 2 : side == 1 ? -17 - wide / 2 : 0), y: at.y + (side < 2 ? px / 3 : side == 2 ? 13 + px : -16)) }
        // Large words stand below the mark, where there is room for them.
        for side in scale > 1.3 ? [2, outer, 1 - outer, 3] : [outer, 1 - outer, 2, 3] {
            let word = spot(side), box = CGRect(x: word.x - wide / 2, y: word.y - 0.75 * px, width: wide, height: 1.08 * px)
            var cost = hides(box, way, size)
            if side != now { cost += 0.1 + 0.1 * Double(turn); turn += 1 }
            if box.intersects(CGRect(x: server.x - 9, y: server.y - 11, width: 18, height: 22)) { cost += 50 }
            // The degrees of the ring stay readable when another side is free.
            if degrees(ball).contains(where: box.insetBy(dx: -10, dy: -6).contains) { cost += 0.5 }
            if cost < least { least = cost; best = side; taken = box.union(CGRect(x: at.x - 12, y: at.y - 12, width: 24, height: 24)) }
        }
        memory.beside = best
        #if os(macOS)
        let sign = "M-6.5 -5.5H6.5V3H-6.5ZM-3.5 5.5H3.5M0 3V5.5", body = CGRect(x: -6.5, y: -5.5, width: 13, height: 8.5)
        #else
        let sign = "M-3.5 -6H3.5V6H-3.5ZM-1 4H1", body = CGRect(x: -3.5, y: -6, width: 7, height: 12)
        #endif
        var part = board
        part.opacity = seen; part.translateBy(x: at.x, y: at.y)
        part.stroke(Path(ellipseIn: CGRect(x: -12, y: -12, width: 24, height: 24)), with: .color(Look.text.thin(0.7).color), style: StrokeStyle(lineWidth: 1, dash: [2, 3]))
        part.fill(Path(body), with: .color(Look.background.color)); part.stroke(Sign.path(sign), with: .color(Look.text.color), lineWidth: 1)
        // A dark edge round the letters keeps the word apart from the lines of the globe.
        let line = CGPoint(x: spot(best).x - at.x, y: spot(best).y - at.y)
        for angle in stride(from: 0.0, to: 360, by: 45) { part.word(word, .regular, px, Look.surface, CGPoint(x: line.x + CGFloat(cos(angle * Earth.degree)) * 2, y: line.y + CGFloat(sin(angle * Earth.degree)) * 2)) }
        part.word(word, .regular, px, Look.text, line)
        return taken
    }

    /// The server: its sign, and its name in the corner where it hides neither the line nor the device.
    private func pinned(_ board: GraphicsContext, _ size: CGSize, _ at: CGPoint, _ shown: Double, _ way: [CGPoint?], _ phone: CGRect) {
        let px = 13 + 10 * big, high = 23 + 13 * big, rise = 30 + 12 * big, wide = board.wide(name, .regular, px) + 13, now = moving ? memory.corner : -1
        var least = Double.infinity, best = 0
        func plate(_ corner: Int) -> CGRect { CGRect(x: corner < 2 ? at.x + 27 : at.x - 27 - wide, y: at.y + (corner % 2 == 0 ? -rise : rise) - high / 2, width: wide, height: high) }
        for corner in 0..<4 {
            let box = plate(corner), lead = CGRect(x: corner < 2 ? at.x + 7 : at.x - 27, y: corner % 2 == 0 ? at.y - rise : at.y + 9, width: 20, height: rise - 9)
            var cost = (corner == now ? 0 : 0.1 + 0.1 * Double(corner)) + hides(box, way, size) + 0.4 * points(lead, way)
            if phone.intersects(box) { cost += 50 }
            if cost < least { least = cost; best = corner }
        }
        memory.corner = best
        var part = board
        part.opacity = shown; part.translateBy(x: at.x, y: at.y)
        if let wave = wave { part.circle(.zero, 12 * wave.size, ink.thin(wave.seen)) }
        let six = Sign.path("M0 -11.5L10 -5.75V5.75L0 11.5L-10 5.75V-5.75Z")
        part.fill(six, with: .color((sign == .connected ? Look.mint : Look.background).thin(0.92).color)); part.stroke(six, with: .color(ink.color), lineWidth: 1.2)
        let mark: String
        switch sign {
        case .connected: mark = "M-4.5 0L-1.5 3.5L5 -3.5"
        case .connecting: mark = "M-5.1 0H-3.9M-.6 0H.6M3.9 0H5.1"
        case .failed: mark = "M-3.5 -3.5L3.5 3.5M3.5 -3.5L-3.5 3.5"
        case .offline: mark = "M-4 0H4"
        default: mark = "M-2.5 0A2.5 2.5 0 1 1 2.5 0A2.5 2.5 0 1 1 -2.5 0"
        }
        part.stroke(Sign.path(mark), with: .color((sign == .connected ? Look.background : ink).color), lineWidth: 1.6)
        let side: CGFloat = best < 2 ? 1 : -1, up: CGFloat = best % 2 == 0 ? -1 : 1, box = plate(best).offsetBy(dx: -at.x, dy: -at.y)
        var lead = Path()
        lead.move(to: CGPoint(x: side * 7, y: up * 9)); lead.addLine(to: CGPoint(x: side * 18, y: up * rise)); lead.addLine(to: CGPoint(x: side * 27, y: up * rise))
        part.stroke(lead, with: .color(ink.color), lineWidth: 1)
        part.fill(Path(box), with: .color(Look.background.color)); part.stroke(Path(box), with: .color(ink.color), lineWidth: 1)
        part.word(name, .regular, px, sign == .offline ? Look.text : ink, CGPoint(x: box.midX, y: box.midY + 0.355 * px))
    }
}

extension GraphicsContext {
    private func letters(_ word: String, _ face: Face, _ size: CGFloat, _ ink: Tint) -> (text: ResolvedText, size: CGSize) {
        let text = resolve(face.text(word, size).foregroundColor(ink.color))
        return (text, text.measure(in: CGSize(width: 10_000, height: 10_000)))
    }
    /// A word whose middle stands at this place of its line.
    func word(_ word: String, _ face: Face, _ size: CGFloat, _ ink: Tint, _ at: CGPoint) {
        let (text, box) = letters(word, face, size, ink)
        draw(text, at: CGPoint(x: at.x, y: at.y - text.firstBaseline(in: box)), anchor: .top)
    }
    func wide(_ word: String, _ face: Face, _ size: CGFloat) -> CGFloat { letters(word, face, size, Look.text).size.width }
}
