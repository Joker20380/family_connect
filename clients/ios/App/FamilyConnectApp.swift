import Foundation
import SwiftUI
import UIKit
import UniformTypeIdentifiers

@main
@MainActor
struct FamilyConnectApp: App {
    @StateObject private var model = AppModel()

    var body: some Scene {
        WindowGroup {
            if ProcessInfo.processInfo.arguments.contains("--self-test") {
                SelfTestView()
            } else {
                RootView(model: model)
            }
        }
    }
}

@MainActor
struct RootView: View {
    @ObservedObject var model: AppModel
    @Environment(\.scenePhase) private var scenePhase

    var body: some View {
        Group {
            switch model.screen {
            case .loading: ProgressView()
            case .activation: ActivationView(model: model)
            case .main: MainView(model: model)
            }
        }
        .task { await model.launch() }
        .onChange(of: scenePhase) { phase in
            if phase == .active { Task { await model.refreshTunnel() } }
        }
    }
}

@MainActor
struct ActivationView: View {
    @ObservedObject var model: AppModel
    @State private var invitation = ""

    private var empty: Bool { invitation.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text("Family Connect").font(.largeTitle).bold()
                Text("Введите код приглашения или вставьте ссылку из приглашения.")
                TextField("FC-XXXX-XXXX-… или ссылка", text: $invitation)
                    .textFieldStyle(.roundedBorder)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled(true)
                    .accessibilityIdentifier("invitation")
                Button("Вставить из буфера обмена") { invitation = UIPasteboard.general.string ?? invitation }
                    .disabled(model.busy)
                Button("Активировать") { Task { await model.activate(invitation) } }
                    .buttonStyle(.borderedProminent)
                    .disabled(model.busy || empty)
                if model.busy { ProgressView() }
                if !model.message.isEmpty {
                    Text(model.message).foregroundColor(.red).accessibilityIdentifier("activation-message")
                }
                Text("Приглашение выдаёт участник Family Connect. Один код активирует одно устройство.")
                    .font(.footnote).foregroundColor(.secondary)
            }
            .padding()
        }
    }
}

@MainActor
struct MainView: View {
    @ObservedObject var model: AppModel
    @State private var importing = false

    var body: some View {
        NavigationStack {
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
                    }
                    Button(model.actionTitle) {
                        if model.idle { Task { await model.connect() } } else { model.disconnect() }
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(model.busy || (model.idle && !model.ready.contains(model.mode)))
                    .accessibilityIdentifier("vpn-action")
                    if !model.message.isEmpty {
                        Text(model.message).foregroundColor(.red).accessibilityIdentifier("vpn-message")
                    }
                }
                if model.offersHTTP {
                    Section("HTTP/2 и HTTP/3") {
                        Text(Texts.httpState(model.ready)).font(.footnote)
                        Text("Код устройства для файла активации:").font(.footnote).foregroundColor(.secondary)
                        Text(model.deviceCode).font(.system(.footnote, design: .monospaced)).textSelection(.enabled)
                        Button("Скопировать код устройства") { UIPasteboard.general.string = model.deviceCode }
                        Button("Загрузить файл активации…") { importing = true }.disabled(model.busy)
                        Button("Вставить активацию из буфера обмена") {
                            let text = UIPasteboard.general.string ?? ""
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
                    }
                    Button("Проверить доступ устройства") { Task { await model.checkAccess() } }.disabled(model.busy)
                }
                Section {
                    Text(Texts.limits).font(.footnote).foregroundColor(.secondary)
                }
            }
            .navigationTitle("Family Connect")
        }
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
            let url = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("self-test.json")
            do {
                try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys]).write(to: url, options: .atomic)
            } catch { print("FC_IOS_RECEIPT_WRITE_FAILED") }
            print("FC_IOS_ISOLATED_RESULT \(result["passed"] ?? false)")
            DispatchQueue.main.async {
                report = String(describing: result)
                running = false
            }
        }
    }
}
