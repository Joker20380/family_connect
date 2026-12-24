import Foundation
import NetworkExtension

/// Every sentence the owner reads. Codes come from the shared Go code and from the
/// system; the wording lives here.
enum Texts {
    static func modeName(_ mode: String) -> String {
        switch mode {
        case "mesh": return "MESH"
        case "http2": return "HTTP/2"
        case "http3": return "HTTP/3"
        default: return mode
        }
    }

    static func headline(_ status: NEVPNStatus) -> String {
        switch status {
        case .connecting: return "Подключаемся…"
        case .connected: return "Подключено"
        case .reasserting: return "Восстанавливаем подключение…"
        case .disconnecting: return "Отключаемся…"
        default: return "Отключено"
        }
    }

    static func stage(_ info: SessionInfo, mode: String) -> String {
        let name = modeName(info.transport.isEmpty ? mode : info.transport)
        switch info.stage {
        case "access": return "Получаем доступ к \(name)…"
        case "gateway": return "Соединяемся со шлюзом \(name)…"
        case "check": return "Проверяем соединение…"
        case "routes": return "Настраиваем маршруты и DNS…"
        case "on":
            return info.fallback ? "HTTP/3 не подключился в этой сети. Работаем через HTTP/2." : "Работаем через \(name)."
        default: return ""
        }
    }

    static func failure(code: Int, mode: String) -> String {
        let name = modeName(mode)
        switch code {
        case -5: return "Подключение \(name) заняло слишком много времени."
        case -6: return "Не удалось включить \(name)."
        case -7: return "\(name) прервался. Подключитесь снова."
        case -8: return "Сеть изменилась или пропала, подключение завершено. Подключитесь снова."
        case -10:
            return mode == "mesh" ? "Этому устройству не выдан доступ к MESH. Обратитесь к тому, кто вас пригласил."
                : "Шлюз \(name) не принял это устройство. Нужен новый файл активации."
        case -11: return "Не удалось получить данные доступа к MESH: сервис Family Connect не ответил из этой сети. Попробуйте позже или из другой сети."
        case -12:
            return mode == "mesh" ? "Устройство не активировано. Введите код приглашения заново."
                : "Для режима \(name) нужен файл активации."
        case -13: return "Шлюз \(name) не ответил вовремя. Попробуйте ещё раз."
        case -14: return "Сеть прервала подключение \(name). Попробуйте ещё раз."
        case -15: return "Соединение \(name) установлено, но данные не проходят. Попробуйте ещё раз или выберите другой режим."
        case -16: return "Данные доступа не подходят по времени. Проверьте дату и время на устройстве."
        case -17: return "Не удалось проверить защищённое соединение. Возможно, эта сеть его подменяет."
        default: return "Не удалось включить \(name) (код \(code))."
        }
    }

    /// The reason the system kept for the last disconnect.
    static func failure(_ error: Error, mode: String) -> String {
        if let error = error as? SafeFailure { return error.message }
        let system = error as NSError
        if system.domain == SafeFailure.errorDomain { return system.localizedDescription }
        if system.domain == BridgeFailure.errorDomain {
            return system.code == -2 ? "" : failure(code: system.code, mode: mode)
        }
        return "Система завершила подключение (код \(system.code)). Если это повторяется, сообщите код тому, кто вас пригласил."
    }

    static func friends(_ code: String) -> String {
        switch code {
        case "access_rejected": return "Приглашение не подошло: код неверный, уже использован или отозван."
        case "invalid_invitation": return "Это не похоже на код или ссылку приглашения. Код выглядит так: FC-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX."
        case "rate_limited": return "Слишком много попыток. Подождите пару минут и повторите."
        case "service_unavailable": return "Сервис Family Connect сейчас недоступен. Повторите позже."
        case "invalid_response": return "Сервис ответил непонятно. Обновите приложение или повторите позже."
        case "clock_mismatch": return "Проверьте дату и время на устройстве и повторите."
        case "request_timeout": return "Сервис не ответил вовремя. Проверьте интернет и повторите."
        case "tls_failed": return "Не удалось проверить защищённое соединение с сервисом. Попробуйте другую сеть."
        case "network_unavailable": return "Нет связи с сервисом Family Connect. Проверьте интернет."
        case "cancelled": return "Операция отменена."
        case "identity_rejected", "identity_unavailable": return "Ключ устройства повреждён или не создан."
        case "activation_rejected": return "Файл активации не подошёл: он повреждён, выдан другому устройству или устарел."
        case "activation_expired": return "Срок действия файла активации истёк. Попросите новый."
        case "activation_rollback": return "Этот файл активации старее уже загруженного."
        case "activation_unsupported": return "Этот файл активации выдан для режима, которого нет в приложении для \(product)."
        default: return "Не удалось выполнить запрос (\(code))."
        }
    }

    static func modeNotReady(_ mode: String) -> String {
        "Для режима \(modeName(mode)) нужен файл активации. Передайте код устройства тому, кто вас пригласил, и загрузите полученный файл."
    }

    static func httpState(_ ready: Set<String>) -> String {
        let second = ready.contains("http2") ? "загружен" : "не загружен"
        let third = ready.contains("http3") ? "загружен" : "не загружен"
        return "Файл активации HTTP/2: \(second). HTTP/3: \(third)."
    }

    static func permission(_ error: Error) -> String {
        let system = error as NSError
        if system.domain == NEVPNErrorDomain && system.code == NEVPNError.configurationReadWriteFailed.rawValue {
            return "Без разрешения на добавление конфигурации VPN подключение невозможно. Нажмите «Подключить» ещё раз и выберите «Разрешить»."
        }
        return "Система не сохранила конфигурацию VPN (код \(system.code))."
    }

    static let accessActive = "Доступ устройства действует."
    static let accessRevoked = "Доступ этого устройства отозван. Нужно новое приглашение."
    static let accessUnknown = "Сервис не знает это устройство. Введите код приглашения."
    static let alreadyActive = "Подключение уже выполняется."
    static let startRefused = "Система не запустила подключение. Попробуйте ещё раз."
    static let configurationMismatch = "Система сохранила другую конфигурацию VPN. Попробуйте ещё раз."
    static let fileRejected = "Не удалось прочитать файл. Нужен файл активации размером до 8 КБ."
    #if os(macOS)
    static let product = "Mac"
    static let limits = "Через подключение идут TCP и DNS; остальной UDP и IPv6 не передаются. При смене сети, например с Wi-Fi на кабель, и когда Mac засыпает, подключение завершается: подключитесь снова. Блокировки трафика на время без подключения нет. Подключение продолжает работать, когда это окно закрыто; отключить его можно здесь или в системных настройках, в разделе VPN."
    #else
    static let product = "iPhone"
    static let limits = "Через подключение идут TCP и DNS; остальной UDP и IPv6 не передаются. При смене сети, например с Wi-Fi на мобильную, подключение завершается: подключитесь снова. Блокировки трафика на время без подключения нет."
    #endif
}
