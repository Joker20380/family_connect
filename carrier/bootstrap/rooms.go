package bootstrap

import (
	"encoding/json"
	"os"
	"slices"
	"time"

	"github.com/Joker20380/family_connect/carrier/roombroker"
)

// remembered is how many shared rooms a gateway goes back to after a restart.
// Some more than it opens in MaxAge, for a gateway that is restarted often.
const remembered = 8

// Rooms is the memory of a gateway for its shared rooms. A room leaves it when
// its time is over, or when it is the oldest of too many.
type Rooms struct{ Path, Family, Gateway string }

// Load returns the rooms whose time is not over, the latest one last.
func (rooms *Rooms) Load(now time.Time) []Directory {
	info, err := os.Lstat(rooms.Path)
	if err != nil || !info.Mode().IsRegular() || info.Mode().Perm() != 0600 || info.Size() > (remembered+1)*MaxDirectory {
		return nil
	}
	raw, err := os.ReadFile(rooms.Path)
	var stored []json.RawMessage
	if err != nil || json.Unmarshal(raw, &stored) != nil {
		return nil
	}
	var result []Directory
	for _, raw := range stored {
		if directory, err := ParseDirectory(raw, rooms.Family, rooms.Gateway, now); err == nil {
			result = append(result, directory)
		}
	}
	return result
}

// Add remembers the room of the directory as the latest one.
func (rooms *Rooms) Add(directory Directory, now time.Time) error {
	known := slices.DeleteFunc(rooms.Load(now), func(other Directory) bool { return other.Seeds[0].JoinURL == directory.Seeds[0].JoinURL })
	known = append(known, directory)
	raw, err := json.Marshal(known[max(0, len(known)-remembered):])
	if err != nil {
		return roombroker.Code("cache_write")
	}
	return replaceFile(rooms.Path, raw)
}
