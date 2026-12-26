import Foundation
import NetworkExtension

/// The language of the application. What is chosen by the owner wins over the language of the system.
enum Tongue: String, CaseIterable {
    case system, ru, en
    /// Russian where the system is Russian, English everywhere else.
    var russian: Bool { self == .ru || self == .system && Tongue.first(Locale.preferredLanguages) }
    static func first(_ languages: [String]) -> Bool { languages.first?.lowercased().hasPrefix("ru") == true }
}
enum Words { static var russian = true }
/// The same words in both languages, side by side.
func T(_ russian: String, _ english: String) -> String { Words.russian ? russian : english }

/// Every sentence that explains a code. Codes come from the shared Go code and from the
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
        case .connecting: return T("Подключаемся…", "Connecting…")
        case .connected: return T("Подключено", "Connected")
        case .reasserting: return T("Восстанавливаем подключение…", "Reconnecting…")
        case .disconnecting: return T("Отключаемся…", "Disconnecting…")
        default: return T("Отключено", "Disconnected")
        }
    }

    static func action(_ status: NEVPNStatus) -> String {
        switch status {
        case .connected, .reasserting: return T("Отключить", "Disconnect")
        case .connecting: return T("Отменить подключение", "Cancel connection")
        case .disconnecting: return T("Отключаемся…", "Disconnecting…")
        default: return T("Подключить", "Connect")
        }
    }

    /// The steps of a connection in their order. Only MESH has to ask for access first.
    static let stages = ["access", "gateway", "check", "routes", "on"]
    static func steps(_ mode: String) -> [String] { mode == "mesh" ? stages : Array(stages.dropFirst()) }
    static func step(_ stage: String) -> String {
        switch stage {
        case "access": return T("Получение доступа", "Getting access")
        case "gateway": return T("Соединение со шлюзом", "Connecting to the gateway")
        case "check": return T("Проверка соединения", "Checking the connection")
        case "routes": return T("Маршруты и DNS", "Routes and DNS")
        default: return T("Завершение", "Finishing")
        }
    }

    static func stage(_ info: SessionInfo, mode: String) -> String {
        let name = modeName(info.transport.isEmpty ? mode : info.transport)
        switch info.stage {
        case "access": return T("Получаем доступ к \(name)…", "Getting access to \(name)…")
        case "gateway": return T("Соединяемся со шлюзом \(name)…", "Connecting to the \(name) gateway…")
        case "check": return T("Проверяем соединение…", "Checking the connection…")
        case "routes": return T("Настраиваем маршруты и DNS…", "Setting up routes and DNS…")
        case "on":
            return info.fallback ? T("HTTP/3 не подключился в этой сети. Работаем через HTTP/2.", "HTTP/3 did not connect on this network. Running over HTTP/2.")
                : T("Работаем через \(name).", "Running over \(name).")
        default: return ""
        }
    }

    static func failure(code: Int, mode: String) -> String {
        let name = modeName(mode), mesh = mode == "mesh"
        switch code {
        case -5: return T("Подключение \(name) заняло слишком много времени.", "The \(name) connection took too long.")
        case -6: return T("Не удалось включить \(name).", "Could not start \(name).")
        case -7: return T("\(name) прервался. Подключитесь снова.", "\(name) was interrupted. Connect again.")
        case -8: return T("Сеть изменилась или пропала, подключение завершено. Подключитесь снова.", "The network has changed or is gone, the connection has ended. Connect again.")
        case -10:
            return mesh ? T("Этому устройству не выдан доступ к MESH. Обратитесь к тому, кто вас пригласил.", "This device has not been given MESH access. Ask the person who invited you.")
                : T("Шлюз \(name) не принял это устройство. Нужен новый файл активации.", "The \(name) gateway did not accept this device. A new activation file is needed.")
        case -11: return T("Не удалось получить данные доступа к MESH: сервис Tact VPN не ответил из этой сети. Попробуйте позже или из другой сети.",
                           "Could not get the MESH access data: the Tact VPN service did not answer on this network. Try later or on another network.")
        case -12:
            return mesh ? T("Устройство не активировано. Введите код приглашения заново.", "The device is not activated. Enter the invitation code again.")
                : T("Для протокола \(name) нужен файл активации.", "The \(name) protocol needs an activation file.")
        case -13: return T("Шлюз \(name) не ответил вовремя. Попробуйте ещё раз.", "The \(name) gateway did not answer in time. Try again.")
        case -14: return T("Сеть прервала подключение \(name). Попробуйте ещё раз.", "The network cut off the \(name) connection. Try again.")
        case -15: return T("Соединение \(name) установлено, но данные не проходят. Попробуйте ещё раз или выберите другой протокол.",
                           "The \(name) connection is up, but no data comes through. Try again or choose another protocol.")
        case -16: return T("Данные доступа не подходят по времени. Проверьте дату и время на устройстве.", "The access data do not fit the time. Check the date and time on the device.")
        case -17: return T("Не удалось проверить защищённое соединение. Возможно, эта сеть его подменяет.", "Could not verify the secure connection. This network may be replacing it.")
        default: return T("Не удалось включить \(name) (код \(code)).", "Could not start \(name) (code \(code)).")
        }
    }

    /// Why it did not connect, in one short sentence. The whole text is one press away.
    static func brief(_ failure: Failure) -> String {
        guard case .session(let code) = failure.kind else {
            return failure.kind == .permission ? T("Нужно ваше разрешение.", "Your permission is needed.") : T("VPN не включился.", "The VPN did not start.")
        }
        switch code {
        case -5: return T("Ответ не пришёл вовремя.", "No answer in time.")
        case -7, -14: return T("Соединение прервано.", "The connection was interrupted.")
        case -8: return T("Сеть изменилась.", "The network has changed.")
        case -10: return T("Доступ закрыт.", "Access is closed.")
        case -11: return T("Сервис Tact VPN не ответил.", "The Tact VPN service did not answer.")
        case -12: return failure.mode == "mesh" ? T("Устройство не активировано.", "The device is not activated.") : T("Нужен файл активации.", "An activation file is needed.")
        case -13: return T("Сервер не отвечает.", "The server does not answer.")
        case -15: return T("Данные не идут.", "No data comes through.")
        case -16: return T("Проверьте дату и время.", "Check the date and time.")
        case -17: return T("Нет защищённого соединения.", "No secure connection.")
        default: return T("VPN не включился.", "The VPN did not start.")
        }
    }

    /// The reason the system kept for the last disconnect.
    static func failure(_ error: Error, mode: String) -> String {
        let system = error as NSError
        if error is SafeFailure || system.domain == SafeFailure.errorDomain { return plain(error) }
        if system.domain == BridgeFailure.errorDomain {
            return system.code == -2 ? "" : failure(code: system.code, mode: mode)
        }
        return T("Система завершила подключение (код \(system.code)). Если это повторяется, сообщите код тому, кто вас пригласил.",
                 "The system ended the connection (code \(system.code)). If it happens again, tell this code to the person who invited you.")
    }

    /// Sentences of the code that the tunnel uses too are written in Russian there.
    static func plain(_ error: Error) -> String {
        let text = safeMessage(error)
        if Words.russian { return text }
        for (russian, english) in shared where text.hasPrefix(russian) { return english + text.dropFirst(russian.count) }
        return text
    }
    private static let shared = [
        ("Системная ошибка (код ", "System error (code "), ("Ошибка хранилища ключей (код ", "Key store error (code "),
        ("Предыдущее подключение ещё завершается. Повторите через несколько секунд.", "The previous connection is still ending. Try again in a few seconds."),
        ("Общее хранилище ключей не настроено в этой сборке.", "The shared key store is not set up in this build."),
        ("В сборке нет настроек хранилища ключей.", "This build has no settings for the key store."),
        ("Хранилище ключей недоступно. Разблокируйте устройство после перезагрузки и повторите.", "The key store is not available. Unlock the device after a restart and try again."),
        ("Нет доступа к общему хранилищу ключей: проверьте подпись и профиль сборки.", "No access to the shared key store: check the signature and the profile of the build."),
        ("Запись в хранилище ключей повреждена.", "A record in the key store is damaged."),
        ("Данные не подходят для хранилища ключей.", "The data do not fit the key store."),
        ("В хранилище ключей уже есть такая запись.", "The key store already has such a record."),
        ("Неизвестный режим подключения.", "Unknown protocol."),
        ("Конфигурация VPN создана другой версией приложения. Откройте Tact VPN и подключитесь заново.", "Another version of the app made this VPN configuration. Open Tact VPN and connect again."),
    ]

    static func friends(_ code: String) -> String {
        switch code {
        case "access_rejected": return T("Приглашение не подошло: код неверный, уже использован или отозван.", "The invitation did not work: the code is wrong, already used or revoked.")
        case "invalid_invitation": return T("Это не похоже на код или ссылку приглашения. Код выглядит так: FC-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX.",
                                            "This does not look like an invitation code or link. A code looks like this: FC-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX.")
        case "rate_limited": return T("Слишком много попыток. Подождите пару минут и повторите.", "Too many attempts. Wait a couple of minutes and try again.")
        case "service_unavailable": return T("Сервис Tact VPN сейчас недоступен. Повторите позже.", "The Tact VPN service is unavailable now. Try again later.")
        case "invalid_response": return T("Сервис ответил непонятно. Обновите приложение или повторите позже.", "The service gave an unclear answer. Update the app or try again later.")
        case "clock_mismatch": return T("Проверьте дату и время на устройстве и повторите.", "Check the date and time on the device and try again.")
        case "request_timeout": return T("Сервис не ответил вовремя. Проверьте интернет и повторите.", "The service did not answer in time. Check the internet and try again.")
        case "tls_failed": return T("Не удалось проверить защищённое соединение с сервисом. Попробуйте другую сеть.", "Could not verify the secure connection to the service. Try another network.")
        case "network_unavailable": return T("Нет связи с сервисом Tact VPN. Проверьте интернет.", "No connection to the Tact VPN service. Check the internet.")
        case "cancelled": return T("Операция отменена.", "Cancelled.")
        case "identity_rejected", "identity_unavailable": return T("Ключ устройства повреждён или не создан.", "The device key is damaged or was not created.")
        case "activation_rejected": return T("Файл активации не подошёл: он повреждён, выдан другому устройству или устарел.", "The activation file did not work: it is damaged, issued for another device or out of date.")
        case "activation_expired": return T("Срок действия файла активации истёк. Попросите новый.", "The activation file has expired. Ask for a new one.")
        case "activation_rollback": return T("Этот файл активации старее уже загруженного.", "This activation file is older than the one already loaded.")
        case "activation_unsupported": return T("Этот файл активации выдан для протокола, которого нет в приложении для \(product).", "This activation file is for a protocol that the app for \(product) does not have.")
        default: return T("Не удалось выполнить запрос (\(code)).", "The request failed (\(code)).")
        }
    }

    static func modeNotReady(_ mode: String) -> String {
        T("Для протокола \(modeName(mode)) нужен файл активации. Передайте код устройства тому, кто вас пригласил, и загрузите полученный файл.",
          "The \(modeName(mode)) protocol needs an activation file. Give the device code to the person who invited you and load the file they send.")
    }
    static func fileStored(_ mode: String) -> String { T("Файл активации \(modeName(mode)) загружен.", "The \(modeName(mode)) activation file is loaded.") }

    static func httpState(_ ready: Set<String>) -> String {
        let second = ready.contains("http2") ? "загружен" : "не загружен"
        let third = ready.contains("http3") ? "загружен" : "не загружен"
        return "Файл активации HTTP/2: \(second). HTTP/3: \(third)."
    }

    /// The owner did not allow the VPN configuration.
    static func unpermitted(_ error: Error) -> Bool {
        let system = error as NSError
        return system.domain == NEVPNErrorDomain && system.code == NEVPNError.configurationReadWriteFailed.rawValue
    }
    static func permission(_ error: Error) -> String {
        if unpermitted(error) {
            return T("Без разрешения на добавление конфигурации VPN подключение невозможно. Нажмите «Подключить» ещё раз и выберите «Разрешить».",
                     "The VPN cannot connect without your permission to add a VPN configuration. Press “Connect” again and choose “Allow”.")
        }
        return T("Система не сохранила конфигурацию VPN (код \((error as NSError).code)).", "The system did not save the VPN configuration (code \((error as NSError).code)).")
    }

    static var accessActive: String { T("Доступ устройства действует.", "The access of this device is active.") }
    static var accessRevoked: String { T("Доступ этого устройства отозван. Нужно новое приглашение.", "The access of this device was revoked. A new invitation is needed.") }
    static var accessUnknown: String { T("Сервис не знает это устройство. Введите код приглашения.", "The service does not know this device. Enter the invitation code.") }
    static var alreadyActive: String { T("Подключение уже выполняется.", "The connection is already running.") }
    static var startRefused: String { T("Система не запустила подключение. Попробуйте ещё раз.", "The system did not start the connection. Try again.") }
    static var configurationMismatch: String { T("Система сохранила другую конфигурацию VPN. Попробуйте ещё раз.", "The system saved another VPN configuration. Try again.") }
    static var fileRejected: String { T("Не удалось прочитать файл. Нужен файл активации размером до 8 КБ.", "Could not read the file. An activation file of up to 8 KB is needed.") }
    #if os(macOS)
    static let product = "Mac"
    static var limits: [String] {
        [T("Через VPN идут обычные соединения (TCP) и DNS. Остальной UDP и IPv6 не передаются.", "Ordinary connections (TCP) and DNS go through the VPN. Other UDP and IPv6 are not carried."),
         T("Если сеть меняется или Mac засыпает, VPN отключается. Подключитесь снова.", "If the network changes or the Mac sleeps, the VPN turns off. Connect again."),
         T("Пока VPN выключен, приложения выходят в сеть напрямую, без блокировки.", "While the VPN is off, apps go online directly, nothing is blocked."),
         T("VPN работает и тогда, когда это окно закрыто. Отключить его можно и в системных настройках, в разделе VPN.", "The VPN keeps working when this window is closed. It can also be turned off in System Settings, VPN.")]
    }
    static var device: String { T("Компьютер", "Computer") }
    /// What to do without a network: under the state, in the simple mode, and on the button.
    static var offline: (note: String, hint: String, act: String) {
        (T("Проверьте Wi-Fi или кабель.", "Check Wi-Fi or the cable."), T("Включите Wi-Fi или проверьте кабель", "Turn on Wi-Fi or check the cable"), T("Настройки сети", "Network settings"))
    }
    static var diagnostics: (title: String, note: String) { (T("Сохранить диагностику", "Save diagnostics"), T("Файл останется у вас, отправите его сами", "The file stays with you, you send it yourself")) }
    static var saving: [String] {
        [T("В файл войдут состояние подключения, последняя неудача с её кодом, версии и номер устройства. История сайтов, сообщения, адреса, место и ключи не включаются.",
           "The file holds the state of the connection, the last failure with its code, versions and the device number. No browsing history, messages, addresses, place or keys are included."),
         T("Сам файл никуда не отправляется: сохраните его и передайте тому, кому решите.", "The file is not sent anywhere: save it and give it to the person you choose.")]
    }
    static var unsaved: String { T("Файл не сохранился. Выберите другую папку.", "The file was not saved. Choose another folder.") }
    static var closing: String { T("VPN продолжит работать. Чтобы отключить его, снова откройте Tact VPN.", "The VPN keeps working. To turn it off, open Tact VPN again.") }
    static var everything: (title: String, name: String, note: String, only: String, short: String) {
        (T("Что идёт через VPN", "What goes through the VPN"), T("Весь компьютер", "The whole computer"), T("Все приложения работают через VPN", "All apps work through the VPN"),
         T("Выбирать отдельные приложения macOS не разрешает.", "macOS does not let an app choose single apps."), T("весь компьютер", "the whole computer"))
    }
    static var limited: String { T("Ограничения на Mac", "Limitations on Mac") }
    static var files: String { T("Выбрать файл на этом Mac", "Choose a file on this Mac") }
    static var key: String { T("Личный ключ хранится на компьютере. При обычном обновлении доступ сохраняется.", "Your personal key stays on this computer. Updates preserve access.") }
    static var sameLanguage: String { T("Как в системе", "Same as the system") }
    static var globe: String {
        T("Глобус можно вращать мышью, двойной щелчок вернёт к серверу. Линия не показывает настоящий путь данных, точка сервера стоит в центре города.",
          "Turn the globe with the mouse, a double click returns to the server. The line does not show the real path of your data, the server mark stands in the city centre.")
    }
    #else
    static let product = "iPhone"
    static var limits: [String] {
        [T("Через VPN идут обычные соединения (TCP) и DNS. Остальной UDP и IPv6 не передаются.", "Ordinary connections (TCP) and DNS go through the VPN. Other UDP and IPv6 are not carried."),
         T("Если сеть меняется, например Wi-Fi на мобильную, VPN отключается. Подключитесь снова.", "If the network changes, for example from Wi-Fi to mobile data, the VPN turns off. Connect again."),
         T("Пока VPN выключен, приложения выходят в сеть напрямую, без блокировки.", "While the VPN is off, apps go online directly, nothing is blocked.")]
    }
    static var device: String { T("Телефон", "Phone") }
    /// What to do without a network: under the state, in the simple mode, and on the button.
    static var offline: (note: String, hint: String, act: String) {
        (T("Проверьте Wi-Fi или связь.", "Check your connection."), T("Включите Wi-Fi или мобильную связь", "Turn on Wi-Fi or mobile data"), T("Открыть настройки", "Open Settings"))
    }
    static var diagnostics: (title: String, note: String) { (T("Отправить диагностику", "Send diagnostics"), T("Текст получит тот, кого вы выберете", "The text goes to the person you choose")) }
    static var everything: (title: String, name: String, note: String, only: String, short: String) {
        (T("Какие приложения через VPN", "Which apps use the VPN"), T("Все приложения", "All apps"), T("Весь телефон работает через VPN", "The whole phone works through the VPN"),
         T("Выбирать отдельные приложения система iPhone не разрешает.", "iPhone does not let an app choose single apps."), T("все приложения", "all apps"))
    }
    static var limited: String { T("Ограничения iPhone", "iPhone limitations") }
    static var files: String { T("Из приложения «Файлы»", "From the Files app") }
    static var key: String { T("Личный ключ хранится на устройстве. При обычном обновлении доступ сохраняется.", "Your personal key stays on this device. Updates preserve access.") }
    static var sameLanguage: String { T("Как в телефоне", "Same as the phone") }
    static var globe: String {
        T("Глобус можно вращать, двойное касание вернёт к серверу. Линия не показывает настоящий путь данных, точка сервера стоит в центре города.",
          "Turn the globe with a finger, a double tap returns to the server. The line does not show the real path of your data, the server mark stands in the city centre.")
    }
    #endif

    static var telegram: String { T("Откроется Telegram, бот @connectfamily_bot", "Opens Telegram, @connectfamily_bot") }
    static var enter: String { T("Введите код приглашения или вставьте ссылку из приглашения.", "Enter the invitation code or paste the link from the invitation.") }
    static var chats: String { T("Переписка работает в приложениях для Android и Linux. В приложении для \(product) её пока нет.", "Messages work in the Android and Linux apps. The app for \(product) does not have them yet.") }
}
