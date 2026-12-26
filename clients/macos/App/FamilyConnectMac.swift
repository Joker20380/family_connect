import AppKit
import Foundation
import NetworkExtension
import SwiftUI
import UniformTypeIdentifiers

/// The entry point of the application for Mac. Everything but the screens in this file
/// is the code of the iPhone application, in `clients/ios`.
///
/// CI starts the binary two more ways, both without a VPN configuration, the Keychain
/// or the network: `--self-test <file>` runs the isolated checks without a window and
/// writes their result, `--preview <folder>` draws the screens over fixtures and
/// writes them as pictures.
@main
@MainActor
enum FamilyConnectMain {
    static func main() {
        let arguments = ProcessInfo.processInfo.arguments
        if let index = arguments.firstIndex(of: "--self-test") {
            SelfTestRun.start(receipt: arguments.count > index + 1 ? arguments[index + 1] : "")
            dispatchMain()
        }
        if let index = arguments.firstIndex(of: "--preview"), arguments.count > index + 1 {
            let application = NSApplication.shared
            application.setActivationPolicy(.accessory)
            Preview.start(folder: URL(fileURLWithPath: arguments[index + 1], isDirectory: true))
            application.run()
            return
        }
        FamilyConnectMac.main()
    }
}

@MainActor
struct FamilyConnectMac: App {
    @StateObject private var model = AppModel()

    var body: some Scene {
        // One window: a second one would be a second owner of the same connection.
        Window("Tact VPN", id: "main") {
            RootView(model: model)
                .frame(minWidth: 460, idealWidth: 480, maxWidth: 720, minHeight: 560, idealHeight: 700)
        }
        .windowResizability(.contentMinSize)
    }
}

enum Clipboard {
    static var text: String? { NSPasteboard.general.string(forType: .string) }
    static func copy(_ text: String) {
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(text, forType: .string)
    }
}

@MainActor
struct RootView: View {
    @ObservedObject var model: AppModel

    var body: some View {
        Group {
            switch model.screen {
            case .loading: ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
            case .activation: ActivationView(model: model)
            case .main: MainView(model: model)
            }
        }
        .task { await model.launch() }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            Task { await model.refreshTunnel() }
        }
    }
}

@MainActor
struct ActivationView: View {
    @ObservedObject var model: AppModel
    @State private var invitation = ""

    private var empty: Bool { invitation.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("Tact VPN").font(.largeTitle).bold()
            Text("Введите код приглашения или вставьте ссылку из приглашения.")
                .fixedSize(horizontal: false, vertical: true)
            TextField("FC-XXXX-XXXX-… или ссылка", text: $invitation)
                .textFieldStyle(.roundedBorder)
                .autocorrectionDisabled(true)
                .accessibilityIdentifier("invitation")
                .onSubmit { activate() }
            HStack {
                Button("Вставить из буфера обмена") { invitation = Clipboard.text ?? invitation }
                    .disabled(model.busy)
                Spacer()
                if model.busy { ProgressView().controlSize(.small) }
                Button("Активировать") { activate() }
                    .buttonStyle(.borderedProminent)
                    .disabled(model.busy || empty)
            }
            if !model.message.isEmpty {
                Text(model.message).foregroundColor(.red).fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("activation-message")
            }
            Text("Приглашение выдаёт участник Tact VPN. Один код активирует одно устройство.")
                .font(.footnote).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
            Spacer()
        }
        .padding(24)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
    }

    private func activate() {
        guard !model.busy, !empty else { return }
        Task { await model.activate(invitation) }
    }
}

@MainActor
struct MainView: View {
    @ObservedObject var model: AppModel
    @State private var importing = false

    var body: some View {
        Form {
            Section {
                VStack(alignment: .leading, spacing: 6) {
                    Text(model.headline).font(.title2).bold().accessibilityIdentifier("vpn-status")
                    if !model.stageLine.isEmpty {
                        Text(model.stageLine).font(.subheadline).foregroundColor(.secondary)
                    }
                }
                if model.offered.count > 1 {
                    Picker("Режим", selection: $model.mode) {
                        ForEach(model.offered, id: \.self) { Text(Texts.modeName($0)).tag($0) }
                    }
                    .pickerStyle(.segmented)
                    .disabled(!model.idle)
                }
                if !model.ready.contains(model.mode) {
                    Text(Texts.modeNotReady(model.mode)).font(.footnote).foregroundColor(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                Button(model.actionTitle) {
                    if model.idle { Task { await model.connect() } } else { model.disconnect() }
                }
                .buttonStyle(.borderedProminent)
                .controlSize(.large)
                .disabled(model.busy || (model.idle && !model.ready.contains(model.mode)))
                .accessibilityIdentifier("vpn-action")
                if !model.message.isEmpty {
                    Text(model.message).foregroundColor(.red).fixedSize(horizontal: false, vertical: true)
                        .accessibilityIdentifier("vpn-message")
                }
            }
            if model.offersHTTP {
                Section("HTTP/2 и HTTP/3") {
                    Text(Texts.httpState(model.ready)).font(.footnote)
                    Text("Код устройства для файла активации:").font(.footnote).foregroundColor(.secondary)
                    Text(model.deviceCode).font(.system(.footnote, design: .monospaced)).textSelection(.enabled)
                        .fixedSize(horizontal: false, vertical: true)
                    Button("Скопировать код устройства") { Clipboard.copy(model.deviceCode) }
                    Button("Загрузить файл активации…") { importing = true }.disabled(model.busy)
                    Button("Вставить активацию из буфера обмена") {
                        let text = Clipboard.text ?? ""
                        Task { await model.importActivation(text) }
                    }
                    .disabled(model.busy)
                }
            }
            Section("Устройство") {
                Text("Номер устройства: \(model.device)").font(.footnote).textSelection(.enabled)
                Text("Версия \(model.version)").font(.footnote)
                if !model.diagnostics.isEmpty {
                    Text(model.diagnostics).font(.footnote).foregroundColor(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                Button("Проверить доступ устройства") { Task { await model.checkAccess() } }.disabled(model.busy)
            }
            Section {
                Text(Texts.limits.joined(separator: "\n")).font(.footnote).foregroundColor(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .formStyle(.grouped)
        .fileImporter(isPresented: $importing, allowedContentTypes: [.json, .plainText, .data]) { result in
            if case .success(let url) = result { Task { await model.importFile(url) } }
        }
        .task {
            while !Task.isCancelled {
                await model.poll()
                try? await Task.sleep(nanoseconds: 1_000_000_000)
            }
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

/// Draws the real screens over fixtures, so that a build shows what the owner will
/// see. Nothing here is a connection: the device key is made for the picture and
/// thrown away, the VPN configuration and the Keychain are the fixtures of the checks.
@MainActor
enum Preview {
    static func start(folder: URL) {
        Task { @MainActor in
            do {
                try await draw(folder)
                print("FC_MACOS_PREVIEW_RESULT true")
                exit(0)
            } catch {
                print("FC_MACOS_PREVIEW_RESULT false \(error)")
                exit(1)
            }
        }
    }

    private static func draw(_ folder: URL) async throws {
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let driver = FixtureKeychain(), settings = FixtureSettings(), control = FixtureControl(), preferences = FixturePreferences()
        func app() -> AppModel {
            AppModel(control: control, preferences: preferences, provider: ProductTests.tunnel, settings: settings,
                     store: { try ProductTests.vault(driver) })
        }
        try await picture(app(), folder.appendingPathComponent("1-invitation.png")) { $0.screen == .activation }

        try ProductTests.vault(driver).create(.identity, try ProductTests.identity())
        let described = control.call(ControlQuestion(action: "describe", identity: driver.entries[StoredItem.identity.rawValue]))
        settings.values["activated"] = described.device
        try await picture(app(), folder.appendingPathComponent("2-disconnected.png")) { $0.screen == .main && $0.idle }

        let connected = app()
        await connected.launch()
        await connected.connect()
        guard let entry = preferences.entries.first else { throw SafeFailure(message: "no fixture configuration") }
        entry.information = Data(#"{"transport":"mesh","stage":"on","reason":0,"source":"FRESH","fallback":false,"received":5242880,"sent":1048576}"#.utf8)
        entry.report(.connected)
        await connected.poll()
        try await picture(connected, folder.appendingPathComponent("3-connected.png")) { $0.headline == Texts.headline(.connected) }
    }

    /// Shows the screen of a model in a window of its own and writes what was drawn.
    private static func picture(_ model: AppModel, _ url: URL, ready: (AppModel) -> Bool) async throws {
        let size = NSSize(width: 480, height: 760)
        let view = NSHostingView(rootView: RootView(model: model).frame(width: size.width, height: size.height))
        let window = NSWindow(contentRect: NSRect(origin: .zero, size: size), styleMask: [.titled], backing: .buffered, defer: false)
        window.title = "Tact VPN"
        window.isReleasedWhenClosed = false
        window.contentView = view
        window.center()
        window.orderFrontRegardless()
        defer { window.orderOut(nil) }
        let deadline = Date().addingTimeInterval(10)
        while !ready(model) {
            guard Date() < deadline else { throw SafeFailure(message: "the screen for \(url.lastPathComponent) did not appear") }
            try? await Task.sleep(nanoseconds: 50_000_000)
        }
        // The screen polls its model once a second; let it draw what it read.
        try? await Task.sleep(nanoseconds: 1_500_000_000)
        guard ready(model) else { throw SafeFailure(message: "the screen for \(url.lastPathComponent) did not stay") }
        view.layoutSubtreeIfNeeded()
        guard let bitmap = view.bitmapImageRepForCachingDisplay(in: view.bounds) else {
            throw SafeFailure(message: "no bitmap for \(url.lastPathComponent)")
        }
        view.cacheDisplay(in: view.bounds, to: bitmap)
        guard let data = bitmap.representation(using: .png, properties: [:]) else {
            throw SafeFailure(message: "no picture for \(url.lastPathComponent)")
        }
        try data.write(to: url, options: .atomic)
    }
}
