import Foundation
import SwiftUI
import UIKit

@main
@MainActor
struct FamilyConnectApp: App {
    @StateObject private var tact = Tact()
    @Environment(\.scenePhase) private var phase

    var body: some Scene {
        WindowGroup {
            if ProcessInfo.processInfo.arguments.contains("--self-test") {
                SelfTestView()
            } else if let names = GalleryView.names {
                GalleryView(names: names)
            } else {
                Living(tact, seen: phase == .active)
            }
        }
    }
}

/// The isolated checks CI runs in the simulator. They never touch a VPN configuration,
/// the Keychain or the network.
@MainActor
struct SelfTestView: View {
    @State private var report = "Идут изолированные проверки…"
    @State private var running = false

    var body: some View {
        ScrollView { Text(report).font(.footnote).padding().accessibilityIdentifier("mesh-report") }
            .onAppear { runChecks() }
    }

    private func runChecks() {
        guard !running else { return }
        running = true
        DispatchQueue.global().async {
            let result = SelfTests.run()
            do { try Receipt.write(result, "self-test.json") } catch { print("FC_IOS_RECEIPT_WRITE_FAILED") }
            print("FC_IOS_ISOLATED_RESULT \(result["passed"] ?? false)")
            DispatchQueue.main.async {
                report = String(describing: result)
                running = false
            }
        }
    }
}

/// What a run in the simulator leaves for the script that has started it.
enum Receipt {
    static var folder: URL { FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0] }
    static func write(_ result: [String: Any], _ name: String) throws {
        try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys]).write(to: folder.appendingPathComponent(name), options: .atomic)
    }
}

/// Draws the real pages over fixtures, so that a build shows what the owner will see: `--preview all`, or the names of some
/// pictures with commas between them. Every page stands in the window of the device itself and becomes a PNG file.
@MainActor
struct GalleryView: View {
    let names: String
    @State private var shot: Shot?
    @State private var tact: Tact?

    static var names: String? {
        let words = ProcessInfo.processInfo.arguments
        guard let at = words.firstIndex(of: "--preview"), at + 1 < words.count else { return nil }
        return words[at + 1]
    }

    var body: some View {
        ZStack {
            Look.background.color.ignoresSafeArea()
            if let shot = shot, let tact = tact {
                TactView().tact(tact).environment(\.dynamicTypeSize, shot.large ? .accessibility3 : .large).id(shot.name)
            }
        }
        .task {
            var result: [String: Any]
            do { result = ["passed": true, "pictures": try await draw()] } catch { result = ["passed": false, "error": String(describing: error)] }
            do { try Receipt.write(result, "preview.json") } catch { print("FC_IOS_RECEIPT_WRITE_FAILED") }
            print("FC_IOS_PREVIEW_RESULT \(result["passed"] ?? false)")
        }
    }

    private func draw() async throws -> [String: [Int]] {
        let wanted = names.split(separator: ",").map(String.init)
        var drawn: [String: [Int]] = [:]
        for next in Shot.all where names == "all" || wanted.contains(next.name) {
            let window = try await turned(next.lying), stage = try await next.tact()
            shot = next; tact = stage
            // The page is laid out twice when a sheet finds its height; then it stands still.
            try await Task.sleep(nanoseconds: 450_000_000)
            let format = UIGraphicsImageRendererFormat()
            format.scale = 2; format.opaque = true
            let picture = UIGraphicsImageRenderer(bounds: window.bounds, format: format).pngData { _ in window.drawHierarchy(in: window.bounds, afterScreenUpdates: true) }
            try picture.write(to: Receipt.folder.appendingPathComponent(next.name + ".png"), options: .atomic)
            drawn[next.name] = [Int(window.bounds.width), Int(window.bounds.height), picture.count]
        }
        return drawn
    }

    /// The window of the device, standing or lying as the picture needs it.
    private func turned(_ lying: Bool) async throws -> UIWindow {
        for step in 0..<100 {
            if let scene = UIApplication.shared.connectedScenes.compactMap({ $0 as? UIWindowScene }).first, let window = scene.windows.first {
                if (window.bounds.width > window.bounds.height) == lying { return window }
                if step % 20 == 0 { scene.requestGeometryUpdate(.iOS(interfaceOrientations: lying ? .landscapeRight : .portrait)) { print("FC_IOS_TURN \($0.localizedDescription)") } }
            }
            try await Task.sleep(nanoseconds: 100_000_000)
        }
        throw SafeFailure(message: lying ? "the window did not lie down" : "the window did not stand up")
    }
}
