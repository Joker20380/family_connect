package familysession

const MuxCredit128Protocol = "family-connect-mux-credit128-v1"

// MuxWideProtocol lets the window of a stream grow up to MuxWideWindow.
const MuxWideProtocol = "family-connect-mux-wide-v1"
const MuxWideWindow = 1 << 20

// MuxWindow is how much of one stream may be on its way at most.
func (session *Session) MuxWindow() (int, error) {
	if session.connection == nil || !session.connection.ConnectionState().HandshakeComplete {
		return 0, ErrRejected
	}
	switch session.connection.ConnectionState().NegotiatedProtocol {
	case Protocol:
		return 65536, nil
	case MuxCredit128Protocol:
		return 131072, nil
	case MuxWideProtocol:
		return MuxWideWindow, nil
	default:
		return 0, ErrRejected
	}
}
