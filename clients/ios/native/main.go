package main

/*
#include <stdint.h>
#include <string.h>
#ifdef __APPLE__
#include <arpa/inet.h>
#include <resolv.h>
#include <stdlib.h>

// Writes the IPv4 resolvers the system uses right now, comma-separated. The packet
// tunnel calls it before its own DNS settings exist, so these belong to the physical
// network. Returns the number of addresses written.
static int fc_resolvers(char *output, int capacity) {
	int found = 0;
	size_t used = 0;
	res_state state = calloc(1, sizeof(struct __res_state));
	if (state == NULL || capacity < 1) {
		free(state);
		return 0;
	}
	output[0] = 0;
	if (res_ninit(state) == 0) {
		union res_sockaddr_union servers[8];
		int count = res_getservers(state, servers, 8);
		for (int index = 0; index < count; index++) {
			char text[INET_ADDRSTRLEN];
			if (servers[index].sin.sin_family != AF_INET ||
			    inet_ntop(AF_INET, &servers[index].sin.sin_addr, text, sizeof text) == NULL) {
				continue;
			}
			size_t size = strlen(text);
			if (used + size + 2 > (size_t)capacity) {
				break;
			}
			if (found > 0) {
				output[used++] = ',';
			}
			memcpy(output + used, text, size + 1);
			used += size;
			found++;
		}
		res_ndestroy(state);
	}
	free(state);
	return found;
}
#else
static int fc_resolvers(char *output, int capacity) {
	if (capacity > 0) {
		output[0] = 0;
	}
	return 0;
}
#endif
*/
import "C"

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"runtime/debug"
	"sync"
	"time"
	"unsafe"

	"github.com/Joker20380/family_connect/carrier/wholedevice"
	"github.com/Joker20380/family_connect/iosbridge/bridge"
)

// A packet tunnel extension is ended by the system when it uses too much memory. The
// soft limit makes the collector work harder before that happens; it is set by the
// first product session, so the application process keeps the default. A session on
// a computer (mode 6) sets none: macOS has no such limit.
const sessionMemoryLimit = 36 << 20

var tune sync.Once

// How long the slow fixtures of the isolated checks (modes 4 and 5) take to answer.
const fixtureDelay = time.Second

var controls = struct {
	sync.Mutex
	ctx    context.Context
	cancel context.CancelFunc
}{}

func controlContext() context.Context {
	controls.Lock()
	defer controls.Unlock()
	if controls.ctx == nil || controls.ctx.Err() != nil {
		controls.ctx, controls.cancel = context.WithCancel(context.Background())
	}
	return controls.ctx
}

func systemResolvers() string {
	var text [256]C.char
	if C.fc_resolvers(&text[0], C.int(len(text))) <= 0 {
		return ""
	}
	return C.GoString(&text[0])
}

// productStart reads the start request of a product session. On a computer the HTTP
// modes get more streams and no guard of the memory, and the MESH access service is
// told that the application runs on macOS.
func productStart(raw []byte, desktop bool) (bridge.Opener, *bridge.Report) {
	var start bridge.Start
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.DisallowUnknownFields()
	if decoder.Decode(&start) != nil || decoder.Decode(new(any)) != io.EOF {
		start.Erase()
		return nil, nil
	}
	start.Resolver = bridge.Resolver(systemResolvers())
	start.Desktop = desktop
	report := bridge.NewReport(start.Transport)
	switch start.Transport {
	case "mesh":
		return bridge.Mesh(start, report), report
	case "http2", "http3":
		return bridge.HTTP(start, report), report
	}
	start.Erase()
	return nil, nil
}

var registry = struct {
	sync.Mutex
	next  uint64
	items map[uint64]*bridge.Bridge
}{items: make(map[uint64]*bridge.Bridge)}

func lookup(handle C.uint64_t) *bridge.Bridge {
	registry.Lock()
	defer registry.Unlock()
	return registry.items[uint64(handle)]
}

//export fc_ios_start
func fc_ios_start(config unsafe.Pointer, size C.int32_t, mode C.int32_t) C.uint64_t {
	if size < 0 || size > 1<<20 || (size != 0 && config == nil) {
		return 0
	}
	registry.Lock()
	defer registry.Unlock()
	if len(registry.items) >= 4 {
		return 0
	}
	var open bridge.Opener
	report := bridge.NewReport("")
	switch mode {
	case 1:
		open = bridge.NewFixture().Attach
		report.Keep(nil, func() []byte { return []byte(`{"fixture":true}`) })
	case 2:
		open = func(ctx context.Context) (*wholedevice.Session, error) { <-ctx.Done(); return nil, ctx.Err() }
	case 4:
		open = bridge.Delayed(fixtureDelay, bridge.NewFixture().Attach)
	case 5:
		open = bridge.Delayed(fixtureDelay, bridge.Refusal)
	case 3, 6:
		raw := C.GoBytes(config, C.int(size))
		open, report = productStart(raw, mode == 6)
		clear(raw)
		if open == nil {
			return 0
		}
		if mode == 3 {
			tune.Do(func() { debug.SetMemoryLimit(sessionMemoryLimit) })
		}
	default:
		return 0
	}
	registry.next++
	registry.items[registry.next] = bridge.NewReported(open, report)
	return C.uint64_t(registry.next)
}

// fc_ios_info writes the status record of a session as JSON and returns its size.
//
//export fc_ios_info
func fc_ios_info(handle C.uint64_t, output unsafe.Pointer, capacity C.int32_t) C.int32_t {
	owned := lookup(handle)
	if owned == nil {
		return bridge.Closed
	}
	raw := owned.Report().JSON()
	if output == nil || capacity <= 0 || len(raw) > int(capacity) {
		return bridge.Invalid
	}
	copy(unsafe.Slice((*byte)(output), int(capacity)), raw)
	return C.int32_t(len(raw))
}

// handOver copies what the application must store into its buffer. Zero means there is
// nothing to store; a value above the capacity is the size needed and leaves it pending.
func handOver(handle C.uint64_t, output unsafe.Pointer, capacity C.int32_t, take func(*bridge.Report, int) ([]byte, int)) C.int32_t {
	owned := lookup(handle)
	if owned == nil {
		return bridge.Closed
	}
	if output == nil || capacity <= 0 {
		return bridge.Invalid
	}
	state, size := take(owned.Report(), int(capacity))
	if state != nil {
		copy(unsafe.Slice((*byte)(output), int(capacity)), state)
		clear(state)
	}
	return C.int32_t(size)
}

// fc_ios_take_cache hands over, once, the access state that replaces the saved one.
//
//export fc_ios_take_cache
func fc_ios_take_cache(handle C.uint64_t, output unsafe.Pointer, capacity C.int32_t) C.int32_t {
	return handOver(handle, output, capacity, (*bridge.Report).TakeCache)
}

// fc_ios_take_meetings hands over what the session knows of the meetings of its gateway,
// once after every change.
//
//export fc_ios_take_meetings
func fc_ios_take_meetings(handle C.uint64_t, output unsafe.Pointer, capacity C.int32_t) C.int32_t {
	return handOver(handle, output, capacity, (*bridge.Report).TakeMeetings)
}

// fc_ios_control answers one application request (JSON in, JSON out) and returns the
// size of the answer. It blocks while it talks to the Friends service; never call it
// on the main thread.
//
//export fc_ios_control
func fc_ios_control(request unsafe.Pointer, size C.int32_t, output unsafe.Pointer, capacity C.int32_t) C.int32_t {
	if request == nil || size <= 0 || size > bridge.MaxControl || output == nil || capacity <= 0 {
		return bridge.Invalid
	}
	raw := C.GoBytes(request, C.int(size))
	reply := bridge.Control(controlContext(), raw)
	clear(raw)
	defer clear(reply)
	if len(reply) > int(capacity) {
		return bridge.Full
	}
	copy(unsafe.Slice((*byte)(output), int(capacity)), reply)
	return C.int32_t(len(reply))
}

// fc_ios_control_cancel ends the control requests that are running now.
//
//export fc_ios_control_cancel
func fc_ios_control_cancel() {
	controls.Lock()
	defer controls.Unlock()
	if controls.cancel != nil {
		controls.cancel()
	}
}

//export fc_ios_state
func fc_ios_state(handle C.uint64_t) C.int32_t {
	owned := lookup(handle)
	if owned == nil {
		return bridge.Closed
	}
	state, failure := owned.Status()
	if failure != 0 {
		return C.int32_t(failure)
	}
	return C.int32_t(state)
}

//export fc_ios_write
func fc_ios_write(handle C.uint64_t, data unsafe.Pointer, size C.int32_t, family C.int32_t) C.int32_t {
	owned := lookup(handle)
	if owned == nil {
		return bridge.Closed
	}
	if data == nil || size <= 0 || size > bridge.MTU {
		return bridge.Invalid
	}
	return C.int32_t(owned.Write(unsafe.Slice((*byte)(data), int(size)), int(family)))
}

//export fc_ios_read
func fc_ios_read(handle C.uint64_t, output unsafe.Pointer, capacity C.int32_t, family *C.int32_t, wait C.int32_t) C.int32_t {
	owned := lookup(handle)
	if owned == nil {
		return bridge.Closed
	}
	if output == nil || family == nil || capacity < bridge.MTU {
		return bridge.Invalid
	}
	data, protocol, code := owned.Read(time.Duration(wait) * time.Millisecond)
	if code != 0 {
		return C.int32_t(code)
	}
	copy(unsafe.Slice((*byte)(output), int(capacity)), data)
	*family = C.int32_t(protocol)
	return C.int32_t(len(data))
}

//export fc_ios_cancel
func fc_ios_cancel(handle C.uint64_t) {
	if owned := lookup(handle); owned != nil {
		owned.Cancel()
	}
}

//export fc_ios_stop
func fc_ios_stop(handle C.uint64_t) C.int32_t {
	result := bridge.Closed
	if owned := lookup(handle); owned != nil {
		owned.Stop()
		_, failure := owned.Status()
		if failure != 0 {
			result = failure
		}
	}
	registry.Lock()
	delete(registry.items, uint64(handle))
	registry.Unlock()
	return C.int32_t(result)
}

//export fc_ios_commit_start
func fc_ios_commit_start(handle C.uint64_t) C.int32_t {
	if owned := lookup(handle); owned != nil {
		return C.int32_t(owned.CommitStart())
	}
	return bridge.Closed
}

//export fc_ios_handles
func fc_ios_handles() C.int32_t {
	registry.Lock()
	defer registry.Unlock()
	return C.int32_t(len(registry.items))
}

func main() {}
