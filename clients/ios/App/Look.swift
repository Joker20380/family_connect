import SwiftUI

/// A colour by its parts, so that one can flow into another.
struct Tint: VectorArithmetic {
    var red = 0.0, green = 0.0, blue = 0.0, alpha = 0.0

    init(_ code: UInt32, _ alpha: Double = 1) {
        red = Double(code >> 16 & 255) / 255; green = Double(code >> 8 & 255) / 255; blue = Double(code & 255) / 255
        self.alpha = alpha
    }
    private init(_ red: Double, _ green: Double, _ blue: Double, _ alpha: Double) {
        self.red = red; self.green = green; self.blue = blue; self.alpha = alpha
    }
    static let zero = Tint(0, 0, 0, 0)
    static func + (a: Tint, b: Tint) -> Tint { Tint(a.red + b.red, a.green + b.green, a.blue + b.blue, a.alpha + b.alpha) }
    static func - (a: Tint, b: Tint) -> Tint { Tint(a.red - b.red, a.green - b.green, a.blue - b.blue, a.alpha - b.alpha) }
    mutating func scale(by part: Double) { red *= part; green *= part; blue *= part; alpha *= part }
    var magnitudeSquared: Double { red * red + green * green + blue * blue + alpha * alpha }

    /// The same colour, partly transparent.
    func thin(_ part: Double) -> Tint { Tint(red, green, blue, alpha * part) }
    /// What is seen when this colour lies over another one and covers a part of it.
    func over(_ under: Tint, _ part: Double) -> Tint {
        Tint(red * part + under.red * (1 - part), green * part + under.green * (1 - part), blue * part + under.blue * (1 - part), under.alpha)
    }
    var color: Color { Color(.sRGB, red: red, green: green, blue: blue, opacity: alpha) }
}

/// Letters of the look: Roboto for the text, the dotted face for titles and states, the solid one for small dotted words.
enum Face: String, CaseIterable {
    case regular = "Roboto-Regular", medium = "Roboto-Medium", light = "Roboto-Light", dots = "FCMatrix-Regular", solid = "FCMatrixSolid-Regular"
    /// The height of one row of letters, in parts of their size.
    var row: CGFloat { self == .dots || self == .solid ? 1.2 : 1.171875 }
    /// The size given is the size drawn: how text follows the setting of the system is decided in `Look.size`.
    func font(_ size: CGFloat) -> Font { .custom(rawValue, fixedSize: size) }
    /// Words of this face. The space between two dotted words is narrower than a letter.
    func text(_ words: String, _ size: CGFloat) -> Text {
        guard self == .dots || self == .solid else { return Text(words).font(font(size)) }
        let parts = words.split(separator: " ")
        return parts.dropFirst().reduce(Text(parts.first ?? "")) { $0 + Text(" ").kerning(-0.2 * size) + Text($1) }.font(font(size))
    }
}

/// The approved look, the same as in the Android, Windows and Linux applications.
enum Look {
    static let background = Tint(0x071211), surface = Tint(0x102321), frame = Tint(0x416861), line = Tint(0x2b4944), text = Tint(0xe2eee8),
        muted = Tint(0xa4bab2), mint = Tint(0xa8dfce), amber = Tint(0xdbb674), coral = Tint(0xe78c80), load = Tint(0x59d69d), hot = Tint(0xffa34d),
        chosen = Tint(0x183b33), fill = Tint(0x102e24), faint = Tint(0x66867a), logo = Tint(0x98f5d9)

    /// How much larger than usual the owner has asked for text, from 1 to 2.
    static func scale(_ size: DynamicTypeSize) -> CGFloat {
        switch size {
        case .xLarge: return 1.12
        case .xxLarge: return 1.24
        case .xxxLarge: return 1.35
        case .accessibility1: return 1.65
        case .accessibility2, .accessibility3, .accessibility4, .accessibility5: return 2
        default: return 1
        }
    }
    /// From here on text needs a layout of its own: what stands side by side goes one under another.
    static func roomy(_ scale: CGFloat) -> Bool { scale > 1.3 }
    /// Small text doubles; titles, which are large already, grow less. `large` is the size at 200 % when the design names it.
    static func size(_ base: CGFloat, _ scale: CGFloat, large: CGFloat? = nil) -> CGFloat {
        base + ((large ?? (base <= 14.5 ? base * 2 : 29 + (base - 14.5) * 0.86)) - base) * (min(max(scale, 1), 2) - 1)
    }

    static let down = "M5 9L12 16L19 9", up = "M5 15L12 8L19 15", next = "M9 5L16 12L9 19", back = "M21 12H4M11 5L4 12L11 19", close = "M5 5L19 19M19 5L5 19",
        home = "M3 11.5L12 3.5L21 11.5M5.5 9.5V20.5H18.5V9.5M10 20.5V14H14V20.5", chats = "M3 4.5H21V17H11L6.5 21V17H3ZM7.5 9H16.5M7.5 12.5H13",
        route = "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18ZM3 12H21M12 3C7.5 7.5 7.5 16.5 12 21M12 3C16.5 7.5 16.5 16.5 12 21",
        settings = "M3 7H13M19 7H21M3 17H5M11 17H21M13 4H19V10H13ZM5 14H11V20H5Z",
        access = "M3 5H21V20H3ZM3 10H21M8 3V7M16 3V7M8.5 15L11 17.5L15.5 13", connection = "M4 4H10V10H4ZM14 4H20V10H14ZM4 14H10V20H4ZM14 17H20M17 14V20",
        view = "M2 12C6 5.5 18 5.5 22 12C18 18.5 6 18.5 2 12ZM12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6Z",
        help = "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18ZM9 9.8C9 6.3 15 6.3 15 9.8C15 12 12 11.8 12 14.3M12 16.8V17.8",
        about = "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18ZM12 10.5V17M12 7V8", place = "M12 5a7 7 0 1 0 0 14a7 7 0 1 0 0-14ZM12 1V6M12 18V23M1 12H6M18 12H23"
    /// The logo of Tact VPN, exactly as its drawing gives it.
    static let logoMint = "M91.569 28.133 91.569 71.867 82.331 66.533 82.332 33.467ZM89.722 75.067 51.847 96.933 51.847 86.267 80.484 69.733ZM48.152 96.933 10.278 75.066 "
        + "19.516 69.733 48.152 86.267ZM8.431 71.867 8.431 28.133 17.669 33.467 17.668 66.533ZM10.278 24.933 48.153 3.067 48.153 13.733 19.516 30.267Z"
        + "M31.525 31.525 68.475 31.525 68.475 40.762 54.619 40.762 54.619 68.475 45.381 68.475 45.381 40.762 31.525 40.762Z",
        logoAmber = "M51.848 3.067 89.722 24.934 80.484 30.267 51.848 13.733Z"
}

private struct TextScale: EnvironmentKey { static let defaultValue: CGFloat = 1 }
extension EnvironmentValues {
    /// How much larger than usual text is drawn, from 1 to 2.
    var textScale: CGFloat { get { self[TextScale.self] } set { self[TextScale.self] = newValue } }
}

private struct Letters: ViewModifier {
    @Environment(\.textScale) private var scale
    let size: CGFloat, face: Face, row: CGFloat, large: CGFloat?
    func body(content: Content) -> some View {
        let real = Look.size(size, scale, large: large), extra = max(0, real * (row - face.row))
        return content.font(face.font(real)).lineSpacing(extra).padding(.vertical, extra / 2)
    }
}

extension View {
    /// Letters of the look. `row`: the height of one row of text in parts of the size, the way the design gives it.
    func letters(_ size: CGFloat, _ face: Face = .regular, row: CGFloat = 1.35, large: CGFloat? = nil) -> some View {
        modifier(Letters(size: size, face: face, row: row, large: large))
    }
    func ink(_ tint: Tint) -> some View { foregroundColor(tint.color) }
    /// A frame of one line with square corners; everything lies inside of it.
    func framed(_ edge: Tint = Look.frame, fill: Tint = Look.surface) -> some View {
        padding(1).background(fill.color).overlay(Rectangle().strokeBorder(edge.color, lineWidth: 1).allowsHitTesting(false))
    }
}

/// A small sign written like the `d` of an SVG path: M L H V C A Z and the same in small letters. Arcs are parts of a circle.
struct Sign: Shape {
    let code: String
    /// The side of the square the sign is drawn in.
    var view: CGFloat = 24

    func path(in box: CGRect) -> Path {
        let scale = box.width / view
        return Sign.path(code).applying(CGAffineTransform(a: scale, b: 0, c: 0, d: scale, tx: box.minX, ty: box.minY))
    }

    static func path(_ code: String) -> Path {
        var path = Path(), at = CGPoint.zero, start = CGPoint.zero, kind: UInt8 = 0, next = 0
        let text = Array(code.utf8)
        func skip() { while next < text.count, text[next] == 32 || text[next] == 44 { next += 1 } }
        func number() -> CGFloat {
            skip()
            let from = next
            if next < text.count, text[next] == 45 { next += 1 }
            var point = false
            while next < text.count, (48...57).contains(text[next]) || (text[next] == 46 && !point) { if text[next] == 46 { point = true }; next += 1 }
            return CGFloat(Double(String(decoding: text[from..<next], as: UTF8.self)) ?? 0)
        }
        while true {
            skip()
            guard next < text.count else { return path }
            if text[next] >= 65 { kind = text[next]; next += 1 }
            let small = kind >= 97, by = small ? at : .zero
            func point() -> CGPoint { let x = number(); return CGPoint(x: by.x + x, y: by.y + number()) }
            switch kind & 0xdf {
            case 77: at = point(); start = at; path.move(to: at); kind = small ? 108 : 76
            case 76: at = point(); path.addLine(to: at)
            case 72: at.x = by.x + number(); path.addLine(to: at)
            case 86: at.y = by.y + number(); path.addLine(to: at)
            case 67: let a = point(), b = point(); at = point(); path.addCurve(to: at, control1: a, control2: b)
            case 65:
                let r = number(); _ = number(); _ = number()
                let large = number() > 0, sweep = number() > 0, to = point()
                arc(&path, from: at, to: to, r: r, large: large, sweep: sweep); at = to
            case 90: path.closeSubpath(); at = start
            default: return path
            }
        }
    }

    private static func arc(_ path: inout Path, from: CGPoint, to: CGPoint, r: CGFloat, large: Bool, sweep: Bool) {
        let dx = Double(to.x - from.x) / 2, dy = Double(to.y - from.y) / 2, half = (dx * dx + dy * dy).squareRoot()
        guard half > 0 else { return }
        let reach = max(Double(r), half), rise = max(0, reach * reach - half * half).squareRoot(), side: Double = large == sweep ? -1 : 1
        let x = Double(from.x + to.x) / 2 - side * rise * dy / half, y = Double(from.y + to.y) / 2 + side * rise * dx / half
        let begin = atan2(Double(from.y) - y, Double(from.x) - x)
        var turn = atan2(Double(to.y) - y, Double(to.x) - x) - begin
        if sweep, turn <= 0 { turn += 2 * .pi }
        if !sweep, turn >= 0 { turn -= 2 * .pi }
        path.addRelativeArc(center: CGPoint(x: x, y: y), radius: CGFloat(reach), startAngle: .radians(begin), delta: .radians(turn))
    }
}

/// A sign of the menu or of a row: thin lines that do not grow with its size.
struct Icon: View {
    let code: String
    var ink = Look.mint, size: CGFloat = 16, width: CGFloat = 1, round = false
    var body: some View {
        Sign(code: code).stroke(ink.color, style: StrokeStyle(lineWidth: width, lineCap: round ? .round : .butt, lineJoin: round ? .round : .miter))
            .frame(width: size, height: size).accessibilityHidden(true)
    }
}

struct Logo: View {
    let size: CGFloat
    var body: some View {
        ZStack {
            Sign(code: Look.logoMint, view: 100).fill(Look.logo.color)
            Sign(code: Look.logoAmber, view: 100).fill(Look.amber.color)
        }
        .frame(width: size, height: size).accessibilityHidden(true)
    }
}
