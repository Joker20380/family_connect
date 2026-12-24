package telemost

import (
	"context"
	"errors"
	"sync"
)

// Lanes is one link over several sessions in ModePackets, each in a room of its
// own: the service limits every video by itself, so more of them carry more. A
// session that ends takes only its lane with it.
type Lanes struct {
	lanes   []*Packets
	arrived chan []byte
	ended   chan struct{} // when the last session has
}

// JoinLanes takes the sessions over.
func JoinLanes(lanes ...*Packets) *Lanes {
	link := &Lanes{lanes: lanes, arrived: make(chan []byte, packetQueue), ended: make(chan struct{})}
	var readers sync.WaitGroup
	for _, lane := range lanes {
		readers.Add(1)
		go func() {
			defer readers.Done()
			link.read(lane.session)
		}()
	}
	go func() {
		readers.Wait()
		close(link.ended)
	}()
	return link
}

func (link *Lanes) read(session *Session) {
	for {
		select {
		case <-session.closeCh:
			return
		case packet := <-session.arrived:
			select {
			case link.arrived <- packet:
			default:
				session.overrun.Add(1)
			}
		}
	}
}

func (link *Lanes) Lanes() int { return len(link.lanes) }

// Send publishes a packet at once. On a lane that has ended it is lost.
func (link *Lanes) Send(lane int, packet []byte, more bool) error {
	err := link.lanes[lane].Send(0, packet, more)
	if err == nil || errors.Is(err, ErrMessageTooLarge) {
		return err
	}
	select {
	case <-link.ended:
		return err
	default:
		return nil
	}
}

// Recv returns the next packet of any lane. It belongs to the caller.
func (link *Lanes) Recv(ctx context.Context) ([]byte, error) {
	select {
	case packet := <-link.arrived:
		return packet, nil
	case <-ctx.Done():
		return nil, ctx.Err()
	case <-link.ended:
		return nil, link.lanes[0].session.failure()
	}
}

func (link *Lanes) Close() error {
	var closing sync.WaitGroup
	for _, lane := range link.lanes {
		closing.Add(1)
		go func() {
			defer closing.Done()
			lane.Close()
		}()
	}
	closing.Wait()
	return nil
}
