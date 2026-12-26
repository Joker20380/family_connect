import Foundation

/// One question to the shared Go code: about the device key, the Friends service or an
/// imported file. Data fields travel as base64, the way both JSON coders write them.
struct ControlQuestion: Encodable {
    let action: String
    var identity: Data?
    var invitation: String?
    var cached: Data?
    var activation: String?
    var http2: Data?
    var http3: Data?
}

struct ControlAnswer: Decodable {
    let ok: Bool
    var error: String?
    var identity: Data?
    var device: String?
    var code: String?
    var registered: Bool?
    var revoked: Bool?
    var active: Bool?
    var access: String?
    var kind: String?
    var record: Data?
    /// An invitation for a friend and how many of them are left in the common pool.
    var link: String?
    var left: Int?

    static func refused(_ code: String) -> ControlAnswer { ControlAnswer(ok: false, error: code) }
}

/// Blocking; the application calls it off the main thread, so a channel must be safe
/// to hand to another queue.
protocol ControlChannel: Sendable {
    func call(_ question: ControlQuestion) -> ControlAnswer
}

struct NativeControl: ControlChannel {
    func call(_ question: ControlQuestion) -> ControlAnswer {
        guard var body = try? JSONEncoder().encode(question) else { return .refused("invalid_request") }
        defer { body.resetBytes(in: 0..<body.count) }
        let capacity = 100 * 1024
        var output = [UInt8](repeating: 0, count: capacity)
        let count = body.withUnsafeBytes {
            fc_ios_control(UnsafeMutableRawPointer(mutating: $0.baseAddress), Int32($0.count), &output, Int32(capacity))
        }
        guard count > 0, Int(count) <= capacity,
              let answer = try? JSONDecoder().decode(ControlAnswer.self, from: Data(output.prefix(Int(count)))) else {
            return .refused("invalid_request")
        }
        return answer
    }
}

/// What the packet tunnel reports about its session while it runs.
struct SessionInfo: Decodable, Equatable {
    var transport = ""
    var stage = ""
    var reason = 0
    var detail: String?
    var source: String?
    var fallback = false
    var received: UInt64 = 0
    var sent: UInt64 = 0

    static let none = SessionInfo()
    /// The session is still coming up. The system may already call the tunnel connected:
    /// it allows a start one minute, less than a slow MESH start takes.
    var pending: Bool { ["starting", "access", "gateway", "check", "routes"].contains(stage) }
    init() {}
    init?(_ data: Data) {
        guard data.count <= 4096, let decoded = try? JSONDecoder().decode(SessionInfo.self, from: data) else { return nil }
        self = decoded
    }
}
