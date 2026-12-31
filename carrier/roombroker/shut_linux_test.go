package roombroker

import (
	"os"
	"path/filepath"
	"testing"
	"time"
)

// The operator's files as the gateway reads them.
func TestOperatorFilesForShutAndReuse(t *testing.T) {
	directory := t.TempDir()
	os.Chmod(directory, 0700)
	t.Setenv("FC_DIAGNOSTIC_CONTROL_DIR", directory)
	for _, item := range []struct {
		file  string
		order string // nothing for no file
		shut  bool
		reuse bool
		note  string
	}{
		{},
		{file: "mesh-closed", order: "ON\n", shut: true},
		{file: "mesh-closed", order: "OFF"},
		{file: "mesh-closed", order: "yes", note: "mesh_closed_rejected"},
		{file: "mesh-room-reuse", order: "ON\n", reuse: true},
		{file: "mesh-room-reuse", order: `{"only":["` + deviceTag(testIdentity) + `"]}`, reuse: true},
		{file: "mesh-room-reuse", order: `{"only":["00000000000000000000000000000000"]}`},
		{file: "mesh-room-reuse", order: "sometimes", note: "room_reuse_rejected"},
	} {
		os.Remove(filepath.Join(directory, "mesh-closed"))
		os.Remove(filepath.Join(directory, "mesh-room-reuse"))
		if item.file != "" {
			if err := os.WriteFile(filepath.Join(directory, item.file), []byte(item.order), 0600); err != nil {
				t.Fatal(err)
			}
		}
		stand := newReuseStand(t, false)
		stand.broker.reuse = nil
		if shut, reuse := stand.broker.shut(), stand.broker.reuses(testIdentity); shut != item.shut || reuse != item.reuse {
			t.Errorf("%s %q: shut %v, reuse %v", item.file, item.order, shut, reuse)
		}
		if item.note != "" && stand.noted(item.note) != 1 || item.note == "" && len(stand.notes) != 0 {
			t.Errorf("%s %q: notes %v", item.file, item.order, stand.notes)
		}
	}
	// An order is followed within shutEvery.
	stand := newReuseStand(t, false)
	if stand.broker.shut() {
		t.Fatal("shut without an order")
	}
	if err := os.WriteFile(filepath.Join(directory, "mesh-closed"), []byte("ON"), 0600); err != nil {
		t.Fatal(err)
	}
	if stand.broker.shut() {
		t.Fatal("the file was read again at once")
	}
	stand.broker.shutMu.Lock()
	stand.broker.shutRead = time.Now().Add(-shutEvery)
	stand.broker.shutMu.Unlock()
	if !stand.broker.shut() {
		t.Fatal("the order was not followed")
	}
}
