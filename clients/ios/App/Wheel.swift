import SwiftUI

/// The clock of the round button. It starts from a press only and stops by itself: three rounds after a press that
/// connects, the end of the round that goes on after a press that disconnects. Then the wheel stands until the next press.
struct Winding: Equatable {
    static let round = 9.0, rounds = 3
    /// How far the marks had gone when the present movement began, and when that was.
    private var base = 0.0, since = Date.distantPast
    /// The round after which everything stands.
    private var stop = 0

    var end: Date { since.addingTimeInterval(max(0, Double(stop) * Winding.round - base)) }
    func time(_ now: Date) -> Double { min(Double(stop) * Winding.round, base + max(0, now.timeIntervalSince(since))) }
    func moving(_ now: Date) -> Bool { time(now) < Double(stop) * Winding.round }
    /// Three rounds. When the wheel is already moving, the one that goes on is the first of them, so presses do not add up.
    mutating func start(_ now: Date) { go(now) { Int(($0 / Winding.round + 1e-4).rounded(.down)) + Winding.rounds } }
    /// The marks go on to their places and stay there. At rest nothing begins.
    mutating func finish(_ now: Date) { if moving(now) { go(now) { Int(($0 / Winding.round - 1e-4).rounded(.up)) } } }
    /// Everything stands at once: the owner has switched the movement off.
    mutating func end(_ now: Date) { base = Double(stop) * Winding.round; since = now }
    private mutating func go(_ now: Date, _ until: (Double) -> Int) { let at = time(now); base = at; since = now; stop = until(at) }

    /// Degrees of the three marks, of the runner and of the thin arc. The runner goes from section to section and never
    /// stands between two of them; the arc turns the other way, three times slower.
    static func marks(_ time: Double) -> Double { time.truncatingRemainder(dividingBy: round) / round * 360 }
    static func runner(_ time: Double) -> Double { (marks(time) / Wheel.step + 1e-3).rounded(.down) * Wheel.step }
    static func arc(_ time: Double) -> Double { -time.truncatingRemainder(dividingBy: Double(rounds) * round) / (Double(rounds) * round) * 360 }
}

/// The moments at which a moving picture is drawn again. After the last of them nothing is drawn any more.
struct Frames: TimelineSchedule {
    let end: Date
    func entries(from start: Date, mode: TimelineScheduleMode) -> AnyIterator<Date> {
        var next: Date? = start
        return AnyIterator {
            guard let at = next else { return nil }
            next = at < end ? min(end, at.addingTimeInterval(1.0 / 60)) : nil
            return at
        }
    }
}

/// What the round button shows.
struct WheelFace: Equatable {
    enum Mark { case open, closed, cross, noNetwork }
    var mark = Mark.open
    /// The word at the top and the one below it; the simple mode has one word.
    var first = "", second = ""
    /// Both words together are one action, so they are equally large.
    var phrase = false
    var simple = false, large = false
    var on = false, busy = false
    /// Sections taken by the load of the server; from 85 % they are orange.
    var lit = 0, hot = false
}

/// The round button of the approved look, the same as in the Android application (Wheel.java, WheelArt.java): thin rings,
/// ticks and 64 sections that show the load of the server. Every size follows from the radius of the ring of sections;
/// the lines stay thin.
enum Wheel {
    static let sections = 64, runner = 19
    static let step = 5.625, wide = 4.3, rest = 202.5
    /// Presses count up to here, in radii.
    static let reach: CGFloat = 1.25

    /// The radius of the ring of sections in a square of this side.
    static func fitting(_ side: CGFloat) -> CGFloat { min(side * 0.3348, (side - 10) / 2 / reach) }
    /// How many sections a load takes; the whole circle is 100 %.
    static func lit(_ percent: Double?) -> Int { percent.map { min(sections, Int((max(0, $0) / 100 * Double(sections) - 1e-6).rounded(.up))) } ?? 0 }

    /// Places of the sign and of the words, in radii: half the width and the top of the sign, then the size and the line of each word.
    struct Places: Equatable { let half, top, first, firstLine, second, secondLine: CGFloat }
    static func places(_ r: CGFloat, simple: Bool, phrase: Bool, large: Bool = false) -> Places {
        if phrase {
            return simple || large ? Places(half: 0.19, top: -0.36, first: 0.2, firstLine: 0.1, second: 0.2, secondLine: 0.34)
                : Places(half: 0.19, top: -0.3, first: 0.15, firstLine: 0.15, second: 0.15, secondLine: 0.34)
        }
        if simple { return Places(half: 0.23, top: -0.3, first: 1.18 / 6, firstLine: 0.245, second: 0, secondLine: 0) }
        if large { return Places(half: 0.19, top: -0.35, first: 0.27, firstLine: 0.13, second: 1.1 / 6, secondLine: 0.37) }
        return Places(half: 0.19, top: -0.3, first: 0.29, firstLine: 0.2, second: max(0.13, min(14 / r, 1.06 / 6)), secondLine: 0.405)
    }
    /// A long word gets smaller instead of leaving the innermost ring. All dotted letters are equally wide.
    static func fit(_ word: String, _ size: CGFloat, line: CGFloat, r: CGFloat) -> CGFloat {
        let edge = 0.67 * r, high = max(abs(line), abs(line - size * 0.7)), room = (edge <= high ? 0 : 2 * (edge * edge - high * high).squareRoot()) - 0.05 * r
        let width = (CGFloat(word.count) * 0.6 - CGFloat(word.filter { $0 == " " }.count) * 0.2) * size
        return width > room && room > 0 ? size * room / width : size
    }

    private static func ring(_ board: GraphicsContext, _ r: CGFloat, _ ink: Tint, _ width: CGFloat) {
        board.stroke(Path(ellipseIn: CGRect(x: -r, y: -r, width: 2 * r, height: 2 * r)), with: .color(ink.color), lineWidth: width)
    }
    /// A piece of a ring as a closed shape of straight sides. A wide line along a short arc will not do: on a phone the
    /// system joined such lines with each other, and sharp corners stood out of the ring.
    private static func piece(_ path: inout Path, _ r: CGFloat, from: Double, by: Double, width: CGFloat) {
        let ways = (0...3).map { (from + by * Double($0) / 3) * .pi / 180 }
        func points(_ r: CGFloat) -> [CGPoint] { ways.map { CGPoint(x: r * CGFloat(cos($0)), y: r * CGFloat(sin($0))) } }
        path.addLines(points(r + width / 2) + points(r - width / 2).reversed())
        path.closeSubpath()
    }
    /// The first sections of the ring, this wide.
    static func pieces(_ r: CGFloat, _ count: Int, turned: Double = 0, width: CGFloat) -> Path {
        var path = Path()
        for index in 0..<count { piece(&path, r, from: -90 + turned + Double(index) * step, by: wide, width: width) }
        return path
    }
    /// `skip`: every tick of this number is left out, because a longer one stands in its place.
    private static func rays(_ r: CGFloat, _ count: Int, skip: Int = 0, _ from: CGFloat, _ to: CGFloat) -> Path {
        var path = Path()
        for index in 0..<count where skip == 0 || index % skip != 0 {
            let a = Double(index) * 2 * .pi / Double(count), x = r * CGFloat(cos(a)), y = r * CGFloat(sin(a))
            path.move(to: CGPoint(x: x * from, y: y * from)); path.addLine(to: CGPoint(x: x * to, y: y * to))
        }
        return path
    }

    /// Everything that stands still. `glow`: the light inside, 0 to 1; `held`: the ring of a press.
    static func still(_ board: GraphicsContext, _ r: CGFloat, _ face: WheelFace, ink: Tint, glow: Double, held: Bool) {
        if glow > 0 {
            let light = Gradient(colors: [ink.thin(0.188 * glow).color, ink.thin(0).color]), reach = 1.23 * r
            board.fill(Path(ellipseIn: CGRect(x: -reach, y: -reach, width: 2 * reach, height: 2 * reach)),
                       with: .radialGradient(light, center: .zero, startRadius: 0, endRadius: reach))
        }
        for (part, alpha, width) in [(1.18, 0.333, 0.6), (1.08, 0.431, 0.5), (0.72, 0.667, 0.65), (0.67, 0.216, 0.4)] as [(CGFloat, Double, CGFloat)] {
            ring(board, part * r, ink.thin(alpha), width)
        }
        board.stroke(rays(r, 120, skip: 5, 0.78, 0.825), with: .color(ink.thin(0.333).color), lineWidth: 0.6)
        board.stroke(rays(r, 24, 0.78, 0.86), with: .color(ink.thin(0.686).color), lineWidth: 0.6)
        board.stroke(rays(r, 4, 1.02, reach), with: .color(ink.thin(0.627).color), lineWidth: 0.6)
        board.stroke(rays(r, 4, 0.64, 0.76), with: .color(ink.thin(0.627).color), lineWidth: 0.6)
        board.fill(pieces(r, sections, width: 0.105 * r), with: .color(ink.thin(face.on ? 0.275 : face.busy ? 0.157 : 0.235).color))
        if face.lit > 0 {
            let tone = face.hot ? Look.hot : Look.load
            if face.on { board.fill(pieces(r, face.lit, width: 0.15 * r), with: .color(tone.thin(0.09).color)) }
            board.fill(pieces(r, face.lit, width: 0.105 * r), with: .color(tone.thin(face.busy ? 0.5 : 0.85).color))
        }
        if held { ring(board, 1.11 * r, ink.thin(0.941), 1.4) }
        let place = places(r, simple: face.simple, phrase: face.phrase, large: face.large)
        mark(board, face.mark, ink: ink, w: place.half * r, y: place.top * r, r: r)
        for (word, size, line) in [(face.first, place.first, place.firstLine), (face.second, place.second, place.secondLine)] where !word.isEmpty && size > 0 {
            board.word(word, .solid, fit(word, size * r, line: line * r, r: r), ink, CGPoint(x: 0, y: line * r))
        }
    }

    /// The three marks, the thin arc and, while connecting, the runner.
    static func moving(_ board: GraphicsContext, _ r: CGFloat, _ face: WheelFace, ink: Tint, time: Double) {
        if face.busy {
            let turned = rest + Winding.runner(time)
            board.fill(pieces(r, runner, turned: turned, width: 0.15 * r), with: .color(ink.thin(0.078).color))
            board.fill(pieces(r, runner, turned: turned, width: 0.105 * r), with: .color(ink.thin(0.902).color))
        }
        var marks = Path(), long = Path()
        for angle in [14.0, 133, 252] { piece(&marks, 1.18 * r, from: angle + Winding.marks(time), by: 1.8, width: 2) }
        long.addArc(center: .zero, radius: 0.72 * r, startAngle: .degrees(-90 + Winding.arc(time)), endAngle: .degrees(4 + Winding.arc(time)), clockwise: false)
        board.fill(marks, with: .color(ink.thin(face.on || face.busy ? 0.941 : 0.392).color))
        board.stroke(long, with: .color(ink.thin(0.627).color), lineWidth: 0.85)
    }

    private static func mark(_ board: GraphicsContext, _ mark: WheelFace.Mark, ink: Tint, w: CGFloat, y: CGFloat, r: CGFloat) {
        let pen = StrokeStyle(lineWidth: max(1.4, 0.03 * r), lineCap: .round, lineJoin: .round)
        switch mark {
        case .open, .closed:
            let leg = 0.63 * w, middle = y - 0.475 * w, high = 0.675 * w, foot = y + 0.08 * w
            var bow = Path()
            bow.move(to: CGPoint(x: -leg, y: mark == .open ? y - 0.25 * w : foot)); bow.addLine(to: CGPoint(x: -leg, y: middle))
            // Half of an ellipse, in two curves.
            let bend: CGFloat = 0.5523
            bow.addCurve(to: CGPoint(x: 0, y: middle - high), control1: CGPoint(x: -leg, y: middle - bend * high), control2: CGPoint(x: -bend * leg, y: middle - high))
            bow.addCurve(to: CGPoint(x: leg, y: middle), control1: CGPoint(x: bend * leg, y: middle - high), control2: CGPoint(x: leg, y: middle - bend * high))
            bow.addLine(to: CGPoint(x: leg, y: foot))
            board.stroke(bow, with: .color(ink.color), lineWidth: max(1, 0.026 * r))
            board.fill(Path(roundedRect: CGRect(x: -w, y: y, width: 2 * w, height: 1.15 * w), cornerRadius: 0.025 * r), with: .color(ink.color))
            let hole = 0.033 * r, at = y + 0.43 * w, dark = GraphicsContext.Shading.color(Look.background.color)
            board.fill(Path(ellipseIn: CGRect(x: -hole, y: at - hole, width: 2 * hole, height: 2 * hole)), with: dark)
            board.fill(Path(CGRect(x: -0.016 * r, y: at, width: 0.032 * r, height: 0.41 * w)), with: dark)
        case .cross:
            let arm = 7.5 * w / 8.4
            var cross = Path()
            cross.move(to: CGPoint(x: -arm, y: y - arm)); cross.addLine(to: CGPoint(x: arm, y: y + arm))
            cross.move(to: CGPoint(x: arm, y: y - arm)); cross.addLine(to: CGPoint(x: -arm, y: y + arm))
            board.stroke(cross, with: .color(ink.color), style: pen)
        case .noNetwork:
            // Two waves of Wi-Fi and its point, crossed out.
            let k = w / 11.5, waves = Sign.path("M-12.5 -2.5A18 18 0 0 1 12.5 -2.5M-7 3A10.5 10.5 0 0 1 7 3M-.5 8.5H.5M-12 -10.5L12 11")
            board.stroke(waves.applying(CGAffineTransform(a: k, b: 0, c: 0, d: k, tx: 0, ty: y - 0.02 * r)), with: .color(ink.color), style: pen)
        }
    }
}

/// The wheel on the screen. Its colour flows into another one when the state changes.
struct WheelView: View, Animatable {
    let face: WheelFace, radius: CGFloat
    var ink: Tint, glow: Double
    let held: Bool, winding: Winding

    var animatableData: AnimatablePair<Tint, Double> {
        get { AnimatablePair(ink, glow) }
        set { ink = newValue.first; glow = newValue.second }
    }
    var body: some View {
        let face = face, r = radius, ink = ink, glow = glow, held = held, winding = winding
        return ZStack {
            Canvas { board, size in
                board.translateBy(x: size.width / 2, y: size.height / 2)
                Wheel.still(board, r, face, ink: ink, glow: glow, held: held)
            }
            TimelineView(Frames(end: winding.end)) { moment in
                Canvas { board, size in
                    board.translateBy(x: size.width / 2, y: size.height / 2)
                    Wheel.moving(board, r, face, ink: ink, time: winding.time(moment.date))
                }
            }
        }
    }
}

/// The wheel is one button: the light inside grows under a finger, and a ring stands round it.
struct WheelStyle: ButtonStyle {
    let face: WheelFace, side: CGFloat, radius: CGFloat, ink: Tint, winding: Winding, motion: Bool
    var focused = false
    func makeBody(configuration: Configuration) -> some View {
        let pressed = configuration.isPressed
        return WheelView(face: face, radius: radius, ink: ink, glow: face.mark == .noNetwork ? 0 : pressed ? 1 : 0.383, held: pressed || focused, winding: winding)
            .frame(width: side, height: side)
            .contentShape(Circle().inset(by: max(0, side / 2 - Wheel.reach * radius)))
            .animation(motion ? .easeInOut(duration: 0.6) : nil, value: ink)
            .animation(motion ? .easeOut(duration: 0.2) : nil, value: pressed)
    }
}
