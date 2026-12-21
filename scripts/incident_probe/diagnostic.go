package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"time"

	"github.com/Joker20380/family_connect/carrier/sessiontrace"
	"github.com/Joker20380/family_connect/carrier/tcpforward"
)

var diagnosticStarted = time.Now()

type diagnosticMuxStream struct {
	*tcpforward.MuxStream
	mux *tcpforward.Mux
}

func (stream diagnosticMuxStream) diagnosticSnapshot() map[string]any {
	cause, at := stream.mux.Terminal()
	return map[string]any{"stream": stream.Stats(), "mux_terminal_cause": diagnosticErrors(cause), "mux_terminal_at": at}
}

func diagnosticErrors(err error) []map[string]string {
	var chain []map[string]string
	for depth := 0; err != nil && depth < 8; depth++ {
		message := err.Error()
		if len(message) > 256 {
			message = message[:256]
		}
		chain = append(chain, map[string]string{"type": fmt.Sprintf("%T", err), "message": message})
		err = errors.Unwrap(err)
	}
	return chain
}

func diagnosticPoint(ctx context.Context, stage string, err error) map[string]any {
	point := map[string]any{"stage": stage, "utc": time.Now().UTC().Format(time.RFC3339Nano), "elapsed_s": time.Since(diagnosticStarted).Seconds(), "error_chain": diagnosticErrors(err), "context_error": diagnosticErrors(ctx.Err())}
	if deadline, exists := ctx.Deadline(); exists {
		point["deadline_utc"] = deadline.UTC().Format(time.RFC3339Nano)
		point["remaining_s"] = time.Until(deadline).Seconds()
	}
	return point
}

func diagnosticStage(ctx context.Context, result map[string]any, stream tcpByteStream, stage string, err error) {
	point := diagnosticPoint(ctx, stage, err)
	if typed, ok := stream.(*tcpforward.MuxStream); ok {
		point["stream"] = typed.Stats()
	}
	if observed, ok := stream.(interface{ diagnosticSnapshot() map[string]any }); ok {
		for key, value := range observed.diagnosticSnapshot() {
			point[key] = value
		}
	}
	points, _ := result["diagnostic"].([]map[string]any)
	result["diagnostic"] = append(points, point)
	if err != nil && result["first_failure"] == nil {
		result["first_failure"] = point
	}
}

func diagnosticSession(ctx context.Context, stage string) {
	point := diagnosticPoint(ctx, stage, nil)
	point["event"] = "diagnostic_session_clock"
	_ = json.NewEncoder(os.Stdout).Encode(point)
}

func diagnosticDescriptor(ctx context.Context, setupID string) {
	point := diagnosticPoint(ctx, "descriptor_binding", nil)
	point["event"] = "diagnostic_session_binding"
	point["session_tag"], point["correlation_status"] = sessiontrace.Tag(setupID)
	_ = json.NewEncoder(os.Stdout).Encode(point)
}

func diagnosticTerminal(ctx context.Context, mux *tcpforward.Mux, err error) map[string]any {
	point := diagnosticPoint(ctx, "before_stream_close", err)
	cause, at := mux.Terminal()
	point["mux_terminal_cause"] = diagnosticErrors(cause)
	point["mux_terminal_at"] = at
	return point
}
