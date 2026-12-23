package main

// #include <stdint.h>
// int fcProtect(uintptr_t owner, int fd);
// void fcRelease(uintptr_t owner);
import "C"

// vpnService is a global JNI reference to the VpnService that owns the tunnel; zero is no service.
type vpnService uintptr

func (service vpnService) protect(descriptor int) bool {
	return service != 0 && C.fcProtect(C.uintptr_t(service), C.int(descriptor)) != 0
}

func (service vpnService) release() {
	if service != 0 {
		C.fcRelease(C.uintptr_t(service))
	}
}
