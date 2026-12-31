package roombroker

import "time"

// An operator can shut MESH without stopping the gateway: it stays in its
// seed room and goes on writing the directory that the renewal of its
// certificates needs, but no device is given a session and those that have
// one lose it. The file mesh-closed says ON for that; OFF, nothing or no file
// leave MESH open, and so does anything else, which is told as
// mesh_closed_rejected.

// shutEvery is how often the operator's file is read.
const shutEvery = 3 * time.Second

// shut reports whether the operator has shut MESH.
func (broker *Broker) shut() bool {
	if broker.shutOrder != nil {
		return broker.shutOrder()
	}
	broker.shutMu.Lock()
	if !broker.shutRead.IsZero() && time.Since(broker.shutRead) < shutEvery {
		defer broker.shutMu.Unlock()
		return broker.shutNow
	}
	value, err := muxOperatorValueLimit("mesh-closed", 16)
	rejected := err != nil || value != "" && value != "ON" && value != "OFF"
	changed := rejected != broker.shutBad
	broker.shutNow, broker.shutBad, broker.shutRead = err == nil && value == "ON", rejected, time.Now()
	now := broker.shutNow
	broker.shutMu.Unlock()
	if rejected && changed {
		broker.say("mesh_closed_rejected")
	}
	return now
}
