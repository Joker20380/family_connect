import SwiftUI

/// One point of a line between two rows of a frame.
struct Rule: View {
    var ink = Look.line
    var body: some View { Rectangle().fill(ink.color).frame(height: 1).accessibilityHidden(true) }
}

/// A frame with everything inside of it: one line round the edge, square corners.
struct Panel<Content: View>: View {
    var edge = Look.frame
    @ViewBuilder let content: Content
    var body: some View { VStack(alignment: .leading, spacing: 0) { content }.frame(maxWidth: .infinity, alignment: .leading).framed(edge) }
}

/// What a list inside a frame is called.
struct Heading: View {
    let text: String
    init(_ text: String) { self.text = text }
    var body: some View {
        Text(text).letters(12, row: 1.45).ink(Look.amber).padding(EdgeInsets(top: 12, leading: 14, bottom: 6, trailing: 14)).accessibilityAddTraits(.isHeader)
    }
}

/// A few sentences inside a frame.
struct Prose: View {
    let text: String
    var size: CGFloat = 13, ink = Look.text, place = EdgeInsets(top: 0, leading: 14, bottom: 12, trailing: 14)
    var body: some View {
        Text(text).letters(size, row: 1.45).ink(ink).fixedSize(horizontal: false, vertical: true).frame(maxWidth: .infinity, alignment: .leading).padding(place)
    }
}

/// A row of a list: a title, what is known about it, and something before and after them.
struct Row<Head: View, Tail: View>: View {
    let title: String
    var note = "", tone = Look.muted
    var chosen = false, line = true, high: CGFloat = 54
    @ViewBuilder var head: Head
    @ViewBuilder var tail: Tail

    var body: some View {
        VStack(spacing: 0) {
            if line { Rule() }
            HStack(spacing: 13) {
                head
                VStack(alignment: .leading, spacing: 0) {
                    Text(title).letters(14.5).ink(Look.text)
                    if !note.isEmpty { Text(note).letters(12, row: 1.4).ink(tone) }
                }
                .multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true).frame(maxWidth: .infinity, alignment: .leading)
                tail
            }
            .padding(.horizontal, 14).padding(.vertical, 8).frame(minHeight: high - (line ? 1 : 0))
        }
        .background(chosen ? Look.chosen.color : Color.clear).contentShape(Rectangle())
    }
}
extension Row where Head == EmptyView {
    init(title: String, note: String = "", tone: Tint = Look.muted, chosen: Bool = false, line: Bool = true, high: CGFloat = 54, @ViewBuilder tail: () -> Tail) {
        self.init(title: title, note: note, tone: tone, chosen: chosen, line: line, high: high, head: { EmptyView() }, tail: tail)
    }
}

/// A press is answered at once: the place under the finger gets lighter.
struct Press: ButtonStyle {
    var under = Look.surface
    func makeBody(configuration: Configuration) -> some View { Shown(configuration: configuration, under: under) }
    private struct Shown: View {
        let configuration: Configuration, under: Tint
        @Environment(\.isEnabled) private var enabled
        @State private var over = false
        var body: some View {
            configuration.label
                .background((configuration.isPressed ? Look.chosen.over(under, 0.8) : over && enabled ? Look.chosen.over(under, 0.55) : under).color)
                .opacity(enabled ? 1 : 0.45).onHover { over = $0 }
        }
    }
}

/// A button with a thin outline. Its colour says what it is for.
struct Key: ButtonStyle {
    enum Kind { case go, plain, amber, mint }
    var kind = Kind.plain
    var narrow = false
    func makeBody(configuration: Configuration) -> some View { Shown(configuration: configuration, kind: kind, narrow: narrow) }
    private struct Shown: View {
        let configuration: Configuration, kind: Kind, narrow: Bool
        @Environment(\.isEnabled) private var enabled
        @State private var over = false
        private var ink: Tint { kind == .plain ? Look.text : kind == .amber ? Look.amber : Look.mint }
        private var under: Tint {
            let rest = kind == .go ? Look.fill : Look.surface
            return configuration.isPressed ? Look.chosen.over(rest, 0.8) : over && enabled ? (kind == .go ? Tint(0x17402f) : Look.chosen) : rest
        }
        var body: some View {
            configuration.label.letters(14, row: 1.3).tracking(0.28).ink(ink).multilineTextAlignment(.center)
                .padding(.horizontal, 16).padding(.vertical, 8).frame(maxWidth: narrow ? nil : .infinity, minHeight: 48)
                .background(under.color).overlay(Rectangle().strokeBorder((!enabled ? Look.line : kind == .plain ? Look.frame : ink).color, lineWidth: 1))
                .opacity(enabled ? 1 : 0.45).contentShape(Rectangle()).onHover { over = $0 }
        }
    }
}

/// A word that can be pressed: it is underlined, not only coloured.
struct Underlined: View {
    let text: String
    var size: CGFloat = 13
    var body: some View {
        Text(text).letters(size, row: 1.3).ink(Look.mint).padding(.bottom, 1).overlay(alignment: .bottom) { Rule(ink: Look.mint) }.fixedSize()
    }
}

/// The hexagon of a choice: full when it is chosen.
struct Lamp: View {
    let on: Bool
    var size: CGFloat = 20
    var body: some View {
        ZStack {
            if on { Sign(code: "M15 9L21 12.5V19.5L15 23L9 19.5V12.5Z", view: 30).fill(Look.mint.color) }
            Sign(code: "M15 1L28 8.5V23.5L15 31L2 23.5V8.5Z", view: 30).stroke((on ? Look.mint : Look.frame).color, lineWidth: 1)
        }
        .frame(width: size, height: size * 1.1).accessibilityHidden(true)
    }
}

/// The outline of a switch, one line wide. It is a path of its own: a round frame made by the system has steps at its ends in the picture of a window.
private struct Pill: Shape {
    func path(in box: CGRect) -> Path {
        let r = box.height / 2 - 0.5, middle = box.midY
        var path = Path()
        path.addArc(center: CGPoint(x: box.minX + 0.5 + r, y: middle), radius: r, startAngle: .degrees(90), endAngle: .degrees(270), clockwise: false)
        path.addArc(center: CGPoint(x: box.maxX - 0.5 - r, y: middle), radius: r, startAngle: .degrees(270), endAngle: .degrees(90), clockwise: false)
        path.closeSubpath()
        return path
    }
}

/// The switch of the look: O and I say the same as the colour.
struct Flip: View {
    let on: Bool
    var width: CGFloat = 46
    var motion = true
    var body: some View {
        let k = width / 46, knob = 15 * k
        return ZStack(alignment: .leading) {
            Pill().stroke((on ? Look.mint : Look.frame).color, lineWidth: 1)
            ZStack {
                Circle().fill((on ? Look.mint : Look.faint).color)
                if on { Rectangle().fill(Look.background.color).frame(width: 1, height: 6 * k) } else { Circle().stroke(Look.background.color, lineWidth: 1).frame(width: 5 * k, height: 5 * k) }
            }
            .frame(width: knob, height: knob).offset(x: (on ? 26.5 : 4.5) * k)
        }
        .frame(width: width, height: 24 * k).animation(motion ? .easeInOut(duration: 0.22) : nil, value: on).accessibilityHidden(true)
    }
}

/// A state in one word with its sign: a round lamp, a diamond, a cross or an empty square.
struct Tag: View {
    enum Kind { case good, warm, bad, idle }
    let kind: Kind, text: String
    /// The ink of the word when it differs from the ink of the sign.
    var tone: Tint?
    var ink: Tint { kind == .good ? Look.mint : kind == .warm ? Look.amber : kind == .bad ? Look.coral : Look.muted }
    var body: some View {
        HStack(spacing: 7) {
            Group {
                switch kind {
                case .good: Circle().fill(ink.color).frame(width: 7, height: 7)
                case .warm: Rectangle().fill(ink.color).frame(width: 7, height: 7).rotationEffect(.degrees(45))
                case .bad: Sign(code: "M1 1L8 8M8 1L1 8", view: 9).stroke(ink.color, lineWidth: 1.8).frame(width: 9, height: 9)
                case .idle: Rectangle().strokeBorder(ink.color, lineWidth: 1).frame(width: 7, height: 7)
                }
            }
            .accessibilityHidden(true)
            Text(text).letters(13, row: 1.45).ink(tone ?? ink).lineLimit(1).minimumScaleFactor(0.7)
        }
    }
}

/// A scale of thin upright lines: the taken ones are lit.
struct Ticks: View {
    let share: Double, count: Int
    var ink = Look.mint, width: CGFloat = 1.5
    var body: some View {
        let share = share, count = count, ink = ink, width = width
        return Canvas { board, size in
            let taken = Int((max(0, min(1, share)) * Double(count) - 1e-6).rounded(.up)), step = size.width / CGFloat(count)
            var lit = Path(), rest = Path()
            for index in 0..<count {
                let x = CGFloat(index) * step + width / 2, from = CGPoint(x: x, y: 0), to = CGPoint(x: x, y: size.height)
                if index < taken { lit.move(to: from); lit.addLine(to: to) } else { rest.move(to: from); rest.addLine(to: to) }
            }
            board.stroke(rest, with: .color(Look.frame.thin(0.75).color), lineWidth: width)
            board.stroke(lit, with: .color(ink.color), lineWidth: width)
        }
        .accessibilityHidden(true)
    }
}

/// The traffic of the last minute.
struct Graph: View {
    let values: [Double]
    var width: CGFloat = 0.8
    var body: some View {
        let values = values, width = width
        return Canvas { board, size in
            var guides = Path(), line = Path()
            for y in [0.5, size.height / 2, size.height - 0.5] { guides.move(to: CGPoint(x: 0, y: y)); guides.addLine(to: CGPoint(x: size.width, y: y)) }
            board.stroke(guides, with: .color(Look.frame.color), lineWidth: 0.5)
            let most = max(values.max() ?? 0, 1e-9), step = size.width / CGFloat(max(1, Flow.past - 1)), first = Flow.past - values.count
            for (index, value) in values.enumerated() {
                let at = CGPoint(x: CGFloat(first + index) * step, y: size.height - 0.5 - (size.height - 2) * CGFloat(value / most))
                if index == 0 { line.move(to: at) } else { line.addLine(to: at) }
            }
            board.stroke(line, with: .color(Look.mint.color), style: StrokeStyle(lineWidth: width, lineJoin: .round))
        }
        .accessibilityHidden(true)
    }
}

/// Three lamps, one under another, at the beginning of a header.
struct Lights: View {
    var large = false
    var body: some View {
        VStack(spacing: large ? 4 : 3) { ForEach(0..<3, id: \.self) { _ in Rectangle().fill(Look.amber.color).frame(width: large ? 5 : 4, height: large ? 6 : 4) } }.accessibilityHidden(true)
    }
}

/// The field for an invitation, with the button that pastes one.
struct Field: View {
    let hint, name: String
    @Binding var text: String
    var focus: FocusState<Bool>.Binding
    var body: some View {
        TextField("", text: $text, prompt: Text(hint).foregroundColor(Look.muted.color))
            .textFieldStyle(.plain).letters(14, row: 1.3).ink(Look.text).tint(Look.mint.color).autocorrectionDisabled(true).focused(focus)
            .padding(.horizontal, 14).frame(minHeight: 48).background(Look.background.color)
            .overlay(Rectangle().strokeBorder((focus.wrappedValue ? Look.mint : Look.frame).color, lineWidth: 1).allowsHitTesting(false))
            .contentShape(Rectangle()).onTapGesture { focus.wrappedValue = true }
            .accessibilityLabel(name).accessibilityIdentifier("invitation")
    }
}
