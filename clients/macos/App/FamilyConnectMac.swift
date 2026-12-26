import AppKit
import Combine
import Foundation
import SwiftUI

/// The application for Mac: its entry point, its only window and its menu. The pages are those of the iPhone, in `clients/ios/App`.
///
/// A build starts the binary three more ways, all without a VPN configuration, the Keychain or the network: `--self-test <file>`
/// runs the isolated checks without a window, `--window-test <file>` presses the real window over fixtures (and with `--pointer`
/// carries it with the real pointer), and `--preview <folder>` draws its pages. Each of them writes what came out.
@main
@MainActor
enum FamilyConnectMain {
    private static let program = Program()

    static func main() {
        let words = ProcessInfo.processInfo.arguments
        func after(_ name: String) -> String? { words.firstIndex(of: name).flatMap { $0 + 1 < words.count ? words[$0 + 1] : nil } }
        if words.contains("--self-test") {
            SelfTestRun.start(receipt: after("--self-test") ?? "")
            dispatchMain()
        }
        let application = NSApplication.shared
        application.setActivationPolicy(.regular)
        if let folder = after("--preview") { Stage.pictures(URL(fileURLWithPath: folder, isDirectory: true)) }
        else if let receipt = after("--window-test") { Stage.window(URL(fileURLWithPath: receipt)) }
        else { application.delegate = program }
        application.run()
    }
}

/// The real application. There is one window: a second one would be a second owner of the same connection. The VPN belongs to
/// the system and goes on without the window, so the application ends when the window is closed.
@MainActor final class Program: NSObject, NSApplicationDelegate {
    private let tact = Tact()
    private var window: TactWindow?
    private var language: AnyCancellable?

    func applicationDidFinishLaunching(_ notice: Notification) {
        language = tact.shell.$tongue.sink { _ in NSApp.mainMenu = Menus.bar() }
        let window = TactWindow(tact, high: TactWindow.high(NSScreen.main), living: true)
        self.window = window
        window.settle()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }
    func applicationDidBecomeActive(_ notice: Notification) { Task { await tact.model.refreshTunnel() } }
    func applicationShouldTerminateAfterLastWindowClosed(_ application: NSApplication) -> Bool { true }
    func applicationSupportsSecureRestorableState(_ application: NSApplication) -> Bool { true }
    @objc func about(_ sender: Any?) { tact.shell.go(.about) }
}

/// The menu of the system: what every application for Mac has, in the language of the window.
@MainActor enum Menus {
    static func bar() -> NSMenu {
        let bar = NSMenu()
        func item(_ title: String, _ act: Selector, _ key: String = "", _ keys: NSEvent.ModifierFlags = .command) -> NSMenuItem {
            let item = NSMenuItem(title: title, action: act, keyEquivalent: key)
            item.keyEquivalentModifierMask = keys
            return item
        }
        func menu(_ title: String, _ items: [NSMenuItem]) -> NSMenu {
            let holder = NSMenuItem(), menu = NSMenu(title: title)
            menu.items = items; holder.submenu = menu; bar.addItem(holder)
            return menu
        }
        _ = menu("Tact VPN", [
            item(T("О приложении Tact VPN", "About Tact VPN"), #selector(Program.about(_:))), .separator(),
            item(T("Скрыть Tact VPN", "Hide Tact VPN"), #selector(NSApplication.hide(_:)), "h"),
            item(T("Скрыть остальные", "Hide Others"), #selector(NSApplication.hideOtherApplications(_:)), "h", [.command, .option]),
            item(T("Показать все", "Show All"), #selector(NSApplication.unhideAllApplications(_:))), .separator(),
            item(T("Завершить Tact VPN", "Quit Tact VPN"), #selector(NSApplication.terminate(_:)), "q"),
        ])
        _ = menu(T("Правка", "Edit"), [
            item(T("Отменить", "Undo"), Selector(("undo:")), "z"), item(T("Повторить", "Redo"), Selector(("redo:")), "z", [.command, .shift]), .separator(),
            item(T("Вырезать", "Cut"), #selector(NSText.cut(_:)), "x"), item(T("Скопировать", "Copy"), #selector(NSText.copy(_:)), "c"),
            item(T("Вставить", "Paste"), #selector(NSText.paste(_:)), "v"), item(T("Выбрать все", "Select All"), #selector(NSText.selectAll(_:)), "a"),
        ])
        NSApp.windowsMenu = menu(T("Окно", "Window"), [
            item(T("Свернуть", "Minimize"), #selector(NSWindow.performMiniaturize(_:)), "m"), item(T("Закрыть", "Close"), #selector(NSWindow.performClose(_:)), "w"),
        ])
        return bar
    }
}

/// Whether any part of the window can be seen. While it cannot, nothing is asked and nothing is drawn.
@MainActor final class Sight: ObservableObject { @Published var seen = true }

/// The window: one small size and no title bar of its own. The header of a page carries it, and the round buttons of the system
/// stand in that header, where the pages leave room for them (`Room.ahead`).
@MainActor class TactWindow: NSWindow, NSWindowDelegate {
    static let wide: CGFloat = 380, tall: CGFloat = 725, low: CGFloat = 660
    /// The tall window shows the whole world on its main page. A screen without room for that gets the low one, and one that is lower still
    /// makes the pages scroll.
    static func high(_ screen: NSScreen?) -> CGFloat {
        guard let room = screen?.visibleFrame.height else { return tall }
        return room >= tall ? tall : min(low, room)
    }

    private let tact: Tact, sight = Sight()
    private var following: AnyCancellable?
    private var held: NSEvent?
    private var shell: Shell { tact.shell }
    private var easy: Bool { shell.simple && shell.page == .home }

    private struct Root: View {
        let tact: Tact, living: Bool
        @ObservedObject var sight: Sight
        var body: some View {
            Group { if living { Living(tact, seen: sight.seen) } else { TactView().tact(tact) } }.ignoresSafeArea()
        }
    }

    init(_ tact: Tact, high: CGFloat, living: Bool) {
        self.tact = tact
        super.init(contentRect: NSRect(x: 0, y: 0, width: Self.wide, height: high), styleMask: [.titled, .closable, .miniaturizable, .fullSizeContentView], backing: .buffered, defer: false)
        title = "Tact VPN"; titleVisibility = .hidden; titlebarAppearsTransparent = true
        isReleasedWhenClosed = false; collectionBehavior = .fullScreenNone; tabbingMode = .disallowed
        appearance = NSAppearance(named: .darkAqua)
        backgroundColor = NSColor(srgbRed: Look.background.red, green: Look.background.green, blue: Look.background.blue, alpha: 1)
        let view = NSHostingView(rootView: Root(tact: tact, living: living, sight: sight))
        view.sizingOptions = []
        if #available(macOS 13.3, *) { view.safeAreaRegions = [] }
        contentView = view
        delegate = self
        shell.leave = { [weak self] in self?.close() }
        // The header of the simple mode is higher, and a sheet covers the header.
        following = shell.objectWillChange.receive(on: DispatchQueue.main).sink { [weak self] in self?.place() }
        place()
    }

    /// The place where the owner has left the window; the first time it is the middle of the screen.
    func settle() {
        let known = setFrameUsingName("main"), high = Self.high(screen ?? NSScreen.main)
        setFrame(NSRect(x: frame.minX, y: frame.maxY - high, width: Self.wide, height: high), display: false)
        if !known { center() }
        setFrameAutosaveName("main")
        place()
    }

    // MARK: The round buttons of the system

    var buttons: [NSButton] { [NSWindow.ButtonType.closeButton, .miniaturizeButton, .zoomButton].compactMap { standardWindowButton($0) } }
    /// Where the middle of the first one stands, from the left and from the top; the next ones follow every 20 points.
    var first: CGPoint { easy ? CGPoint(x: 33, y: 46) : CGPoint(x: 29, y: 36) }

    /// Moves them into the header. The system puts them back now and then, so this is done again after everything that may do it.
    private func place() {
        let buttons = buttons, first = first
        guard buttons.count == 3, let bar = buttons[0].superview, let holder = bar.superview, let whole = holder.superview else { return }
        let box = NSRect(x: 0, y: whole.bounds.height - 2 * first.y, width: whole.bounds.width, height: 2 * first.y)
        if holder.frame != box { holder.frame = box }
        if bar.frame != holder.bounds { bar.frame = holder.bounds }
        for (index, button) in buttons.enumerated() {
            let size = button.frame.size, spot = NSPoint(x: first.x + 20 * CGFloat(index) - size.width / 2, y: first.y - size.height / 2)
            if button.frame.origin != spot { button.setFrameOrigin(spot) }
            button.alphaValue = shell.sheet == nil && shell.list == nil ? 1 : 0.3
        }
    }
    func windowDidResize(_ notice: Notification) { place() }
    func windowDidBecomeKey(_ notice: Notification) { place() }
    func windowDidResignKey(_ notice: Notification) { place() }
    func windowDidDeminiaturize(_ notice: Notification) { place() }
    func windowDidChangeBackingProperties(_ notice: Notification) { place() }
    func windowDidChangeScreen(_ notice: Notification) {
        let high = Self.high(screen)
        if screen != nil, frame.height != high { setFrame(NSRect(x: frame.minX, y: frame.maxY - high, width: Self.wide, height: high), display: true) }
        place()
    }
    func windowDidChangeOcclusionState(_ notice: Notification) { sight.seen = occlusionState.contains(.visible) }

    // MARK: Moving and closing

    /// The header is the handle of the window, except for the way back in it, which is a button.
    private func handle(_ at: NSPoint) -> Bool {
        let from = frame.height - at.y
        return from >= 0 && from < 2 * first.y - 10 && !(!Shell.Page.tabs.contains(shell.page) && (73...121).contains(at.x))
    }
    override func sendEvent(_ event: NSEvent) {
        switch event.type {
        case .leftMouseDown: held = handle(event.locationInWindow) ? event : nil
        case .leftMouseUp: held = nil
        case .leftMouseDragged:
            if let down = held, hypot(event.locationInWindow.x - down.locationInWindow.x, event.locationInWindow.y - down.locationInWindow.y) > 2 { held = nil; performDrag(with: down); return }
        default: break
        }
        super.sendEvent(event)
    }
    /// The VPN goes on without the window; the owner should know that before it closes.
    func windowShouldClose(_ window: NSWindow) -> Bool {
        let stand = tact.model.stand(offline: tact.signals.offline)
        guard stand == .connected || stand == .connecting || stand == .restoring else { return true }
        if isMiniaturized { deminiaturize(nil) }
        shell.open(.quit)
        return false
    }

    // MARK: The keyboard

    override func cancelOperation(_ sender: Any?) { if shell.list != nil { shell.list = nil } else { shell.open(nil) } }
    override func keyDown(with event: NSEvent) {
        func column(_ view: NSView?) -> NSScrollView? { view.flatMap { one in one as? NSScrollView ?? one.subviews.lazy.reversed().compactMap(column).first } }
        guard let column = column(contentView) else { return super.keyDown(with: event) }
        switch event.specialKey {
        case .some(.pageDown): column.pageDown(nil)
        case .some(.pageUp): column.pageUp(nil)
        case .some(.home): column.documentView?.scroll(NSPoint(x: 0, y: column.documentView?.isFlipped == true ? 0 : 1e6))
        case .some(.end): column.documentView?.scroll(NSPoint(x: 0, y: column.documentView?.isFlipped == true ? 1e6 : 0))
        default: super.keyDown(with: event)
        }
    }
}

/// The isolated checks, the same groups the iPhone application runs in the simulator.
/// A Mac runs them in the built binary itself, without a window.
enum SelfTestRun {
    static func start(receipt: String) {
        DispatchQueue.global().async {
            var result = SelfTests.run()
            result["platform"] = "macOS"
            #if arch(arm64)
            result["architecture"] = "arm64"
            #else
            result["architecture"] = "x86_64"
            #endif
            var code: Int32 = result["passed"] as? Bool == true ? 0 : 1
            if !receipt.isEmpty {
                do {
                    try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys])
                        .write(to: URL(fileURLWithPath: receipt), options: .atomic)
                } catch {
                    print("FC_MACOS_RECEIPT_WRITE_FAILED")
                    code = 2
                }
            }
            print("FC_MACOS_ISOLATED_RESULT \(result["passed"] ?? false)")
            exit(code)
        }
    }
}

/// The real window over the fixtures of the checks, for a build: what the owner will see, and whether it answers. Nothing here is a
/// connection: the device key is made for the run and thrown away.
@MainActor enum Stage {
    /// Looks as it does while it is the window in use on a sharp screen, whatever runs on the machine of the build and whatever screen it has.
    private final class Posing: TactWindow {
        override var isKeyWindow: Bool { true }
        override var isMainWindow: Bool { true }
        override var backingScaleFactor: CGFloat { 2 }
    }

    private static func run(_ name: String, _ work: @escaping @MainActor () async throws -> Void) {
        Task { @MainActor in
            do { try await work(); print("\(name) true"); exit(0) } catch { print("\(name) false \(error)"); exit(1) }
        }
    }
    private static func pause(_ seconds: Double = 0.35) async throws { try await Task.sleep(nanoseconds: UInt64(seconds * 1e9)) }
    private static func write(_ result: [String: Any], _ url: URL) throws { try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys]).write(to: url, options: .atomic) }

    /// Every page of the gallery that a window has, in the size of the window; the main pages in the low window as well.
    static func pictures(_ folder: URL) {
        run("FC_MACOS_PREVIEW_RESULT") {
            try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
            NSApp.activate(ignoringOtherApps: true)
            var drawn: [String: [Int]] = [:]
            let all = Shot.all.filter { !$0.lying && !$0.large }.map { ($0, "", TactWindow.tall) } + Shot.all.filter { ["home", "home-new", "easy", "route"].contains($0.name) }.map { ($0, "low-", TactWindow.low) }
                + [(Shot(name: "sheet-save", page: .help, sheet: .save), "", TactWindow.tall), (Shot(name: "sheet-quit", sheet: .quit), "", TactWindow.tall)]
            for (shot, mark, high) in all {
                let window = Posing(try await shot.tact(), high: high, living: false)
                window.center(); window.makeKeyAndOrderFront(nil); window.orderFrontRegardless()
                try await pause()
                drawn[mark + shot.name] = try picture(window, folder.appendingPathComponent(mark + shot.name + ".png"))
                window.orderOut(nil)
            }
            try write(["passed": true, "pictures": drawn], folder.appendingPathComponent("preview.json"))
        }
    }
    /// The whole window with its buttons, with twice as many points as the window has.
    private static func picture(_ window: NSWindow, _ url: URL) throws -> [Int] {
        guard let whole = window.contentView?.superview else { throw SafeFailure(message: "the window has no frame") }
        whole.layoutSubtreeIfNeeded()
        let size = whole.bounds.size
        guard let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(size.width) * 2, pixelsHigh: Int(size.height) * 2, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
                                            colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0) else { throw SafeFailure(message: "no bitmap") }
        bitmap.size = size
        whole.cacheDisplay(in: whole.bounds, to: bitmap)
        guard let data = bitmap.representation(using: .png, properties: [:]) else { throw SafeFailure(message: "no picture") }
        try data.write(to: url, options: .atomic)
        return [Int(size.width), Int(size.height), data.count]
    }

    /// Presses the real window with events of a mouse and a keyboard, and looks at what it does.
    static func window(_ receipt: URL) {
        run("FC_MACOS_WINDOW_RESULT") {
            var done: [String] = []
            @MainActor func check(_ name: String, _ fine: Bool) throws {
                print("window", name, fine ? "ok" : "FAILED")
                guard fine else { try write(["passed": false, "failed": name, "checks": done], receipt); throw SafeFailure(message: name) }
                done.append(name)
            }
            // The screen of the machine decides how high the window is, as it does for the owner.
            let tall = TactWindow.high(NSScreen.main), tact = try await Shot(name: "window").tact(), shell = tact.shell, window = TactWindow(tact, high: tall, living: false)
            window.center(); window.makeKeyAndOrderFront(nil); NSApp.activate(ignoringOtherApps: true)
            try await pause(1)
            @MainActor func press(_ x: CGFloat, _ y: CGFloat) async throws {
                for type in [NSEvent.EventType.leftMouseDown, .leftMouseUp] {
                    guard let event = NSEvent.mouseEvent(with: type, location: NSPoint(x: x, y: window.frame.height - y), modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime,
                                                         windowNumber: window.windowNumber, context: nil, eventNumber: 0, clickCount: 1, pressure: 1) else { throw SafeFailure(message: "no event") }
                    NSApp.postEvent(event, atStart: false)
                    try await pause(0.05)
                }
                try await pause()
            }
            @MainActor func strike(_ text: String, _ code: UInt16) async throws {
                for type in [NSEvent.EventType.keyDown, .keyUp] {
                    guard let event = NSEvent.keyEvent(with: type, location: .zero, modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: window.windowNumber, context: nil,
                                                       characters: text, charactersIgnoringModifiers: text, isARepeat: false, keyCode: code) else { throw SafeFailure(message: "no event") }
                    NSApp.postEvent(event, atStart: false)
                }
                try await pause()
            }
            /// The three buttons of the system, seen from the upper left corner of the window.
            @MainActor func standing() -> Bool {
                let first = window.first
                return window.buttons.count == 3 && window.buttons.enumerated().allSatisfy { index, button in
                    let at = button.convert(NSPoint(x: button.bounds.midX, y: button.bounds.midY), to: nil)
                    return abs(at.x - first.x - 20 * CGFloat(index)) < 0.6 && abs(window.frame.height - at.y - first.y) < 0.6
                }
            }
            print("window", "frame", window.frame, "content", window.contentView?.frame ?? .zero, "key", window.isKeyWindow, "scale", window.backingScaleFactor)
            print("window", "buttons", window.buttons.map { $0.convert($0.bounds, to: nil) }, window.buttons.map(\.isEnabled))
            print("window", "screen", NSScreen.main?.visibleFrame ?? .zero)
            try check("size", window.frame.size == NSSize(width: 380, height: tall) && !window.styleMask.contains(.resizable))
            try check("buttons", standing() && window.buttons.map(\.isEnabled) == [true, true, false])
            let menu = tall - 38
            try await press(325, menu)
            try check("menu", shell.page == .settings && standing())
            try await press(190, 232)
            try check("row", shell.page == .connection || shell.page == .access)
            try await press(97, 36)
            try check("back", shell.page == .settings)
            try await press(190, 232)
            try await strike("\u{1b}", 53)
            try check("escape", shell.page == .settings)
            // The page of the invitation asks for its link by itself when it appears.
            try await press(190, 110)
            for _ in 0..<20 where tact.model.invitation == nil { try await pause(0.1) }
            try check("link", shell.page == .invite && tact.model.invitation != nil)
            try await press(97, 36)
            try await press(55, menu)
            try check("home", shell.page == .home)
            try await press(338, 80)
            try check("simple", shell.simple && standing())
            try await press(100, tall - 46)
            try check("list", shell.list == .server)
            try await strike("\u{1b}", 53)
            try check("list closed", shell.list == nil)
            try await press(330, 100)
            try check("full", !shell.simple && standing())
            // While a window is carried the system follows the pointer itself, so only the real one can show it. That is
            // left to a build machine: on the Mac of a person it would take the mouse out of the hand.
            if CommandLine.arguments.contains("--pointer") {
                let before = window.frame.origin, top = NSScreen.screens.first?.frame.maxY ?? 0, grip = CGPoint(x: window.frame.minX + 300, y: top - window.frame.maxY + 36)
                let way: [(CGEventType, CGFloat)] = [(.mouseMoved, 0), (.leftMouseDown, 0)] + (1...10).map { (CGEventType.leftMouseDragged, CGFloat($0) / 10) } + [(.leftMouseUp, 1)]
                for (type, part) in way {
                    CGEvent(mouseEventSource: nil, mouseType: type, mouseCursorPosition: CGPoint(x: grip.x + 40 * part, y: grip.y + 10 * part), mouseButton: .left)?.post(tap: .cghidEventTap)
                    try await pause(0.06)
                }
                try await pause()
                print("window", "from", before, "to", window.frame.origin)
                try check("carried", abs(window.frame.origin.x - before.x - 40) < 3 && abs(window.frame.origin.y - before.y + 10) < 3 && shell.page == .home)
            }
            window.performClose(nil)
            try await pause()
            try check("question", window.isVisible && shell.sheet == .quit)
            try await press(190, 200)
            try check("stay", window.isVisible && shell.sheet == nil)
            window.performClose(nil)
            try await pause()
            shell.leave?()
            try await pause()
            try check("closed", !window.isVisible)
            try write(["passed": true, "checks": done], receipt)
        }
    }
}
