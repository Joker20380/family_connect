package desktopmesh

// The catalogue of the servers of the signed list (schema 4): the TCP and AWG templates and the network of addresses
// of every server, signed with the key of the earlier templates. It comes only in the authenticated reply to
// /friends/server-configuration/<id>. The two built-in servers keep schema 2 for the engine (normal_configuration.go);
// this check is for the servers that a program learned from the list. Nothing here authorizes a device or applies a VPN.

import (
	"bytes"
	"crypto/ed25519"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"net/netip"
	"regexp"
	"strconv"
	"strings"
)

const MaxServers = 16

// ServerIdent is two letters of the country, a place and a number: nl-amsterdam-1, de-frankfurt-12.
var ServerIdent = regexp.MustCompile(`^[a-z]{2}-[a-z]{2,20}-[1-9][0-9]?$`)

var (
	serverNetwork    = regexp.MustCompile(`^10\.([1-9][0-9]{0,2})\.0\.0/16$`)
	serverEndpoint   = regexp.MustCompile(`(?m)^Endpoint = ([0-9.]+):[0-9]+$`)
	serverLine       = regexp.MustCompile(`(?m)^(Jc|Jmin|Jmax) = ([0-9]{1,5})$`)
	serverCredential = regexp.MustCompile(`^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$`)
	serverName       = regexp.MustCompile(`^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$`)
	serverPublicKey  = regexp.MustCompile(`^[A-Za-z0-9_-]{43}$`)
	serverShortID    = regexp.MustCompile(`^(?:[0-9a-f]{2}){1,8}$`)
)

type serverTemplate struct {
	host    string
	network int
}

// serverTCP judges a TCP template of the catalogue and gives the address of its server.
func serverTCP(raw json.RawMessage) (string, error) {
	tcp, err := normalObject(raw, 4096, "type server port id public_key server_name short_id")
	if err != nil {
		return "", err
	}
	text := map[string]string{}
	for _, name := range []string{"type", "server", "id", "public_key", "server_name", "short_id"} {
		if text[name], err = normalText(tcp[name]); err != nil {
			return "", err
		}
	}
	var port int64
	host, hostErr := netip.ParseAddr(text["server"])
	if text["type"] != "vless-reality-v1" || text["id"] != "DEVICE_CREDENTIAL" ||
		hostErr != nil || !host.Is4() || host.String() != text["server"] || host.IsLoopback() || host.As4()[0] == 0 || host.As4()[0] >= 224 ||
		json.Unmarshal(tcp["port"], &port) != nil || !regexp.MustCompile(`^[1-9][0-9]{0,4}$`).Match(bytes.TrimSpace(tcp["port"])) || port < 1 || port > 65535 ||
		len(text["server_name"]) > 253 || !serverName.MatchString(text["server_name"]) || !serverShortID.MatchString(text["short_id"]) ||
		!serverPublicKey.MatchString(text["public_key"]) {
		return "", ErrConfiguration
	}
	key, keyErr := base64.RawURLEncoding.DecodeString(text["public_key"])
	if keyErr != nil || len(key) != 32 || !bytes.ContainsFunc(key, func(b rune) bool { return b != 0 }) {
		return "", ErrConfiguration
	}
	return text["server"], nil
}

// serverCatalog judges a catalogue of schema 4 and gives its sequence, its digest and the servers it holds.
func serverCatalog(raw, anchor []byte) (uint64, string, map[string]serverTemplate, error) {
	if len(anchor) != ed25519.PublicKeySize {
		return 0, "", nil, ErrConfiguration
	}
	envelope, err := normalObject(raw, 16384, "payload signature")
	if err != nil {
		return 0, "", nil, err
	}
	text, err := normalText(envelope["payload"])
	if err != nil {
		return 0, "", nil, err
	}
	payload, err := base64.StdEncoding.DecodeString(text)
	if err != nil || len(payload) == 0 || len(payload) > 8192 || base64.StdEncoding.EncodeToString(payload) != text {
		return 0, "", nil, ErrConfiguration
	}
	signature, err := normalBase64(envelope["signature"], ed25519.SignatureSize)
	if err != nil || !ed25519.Verify(anchor, append([]byte("family-connect/invited-test/v1\x00"), payload...), signature) {
		return 0, "", nil, ErrConfiguration
	}
	value, err := normalObject(payload, 8192, "schema sequence access gateways")
	var schema int
	var sequence uint64
	var access string
	var gateways []json.RawMessage
	if err != nil || json.Unmarshal(value["schema"], &schema) != nil || schema != 4 ||
		json.Unmarshal(value["sequence"], &sequence) != nil || sequence == 0 || sequence > MaxNormalSequence ||
		json.Unmarshal(value["access"], &access) != nil || access != "invite-test" ||
		json.Unmarshal(value["gateways"], &gateways) != nil || len(gateways) == 0 || len(gateways) > MaxServers {
		return 0, "", nil, ErrConfiguration
	}
	servers := map[string]serverTemplate{}
	hosts := map[string]bool{}
	for _, rawGateway := range gateways {
		gateway, err := normalObject(rawGateway, 8192, "country tcp awg gateway_id network")
		if err != nil {
			return 0, "", nil, err
		}
		target, targetErr := normalText(gateway["gateway_id"])
		country, countryErr := normalText(gateway["country"])
		network, networkErr := normalText(gateway["network"])
		if targetErr != nil || countryErr != nil || networkErr != nil || !ServerIdent.MatchString(target) || country != target[:2] {
			return 0, "", nil, ErrConfiguration
		}
		if _, seen := servers[target]; seen {
			return 0, "", nil, ErrConfiguration
		}
		octets := serverNetwork.FindStringSubmatch(network)
		if octets == nil {
			return 0, "", nil, ErrConfiguration
		}
		second, _ := strconv.Atoi(octets[1])
		if second >= 255 {
			return 0, "", nil, ErrConfiguration
		}
		host, err := serverTCP(gateway["tcp"])
		if err != nil {
			return 0, "", nil, err
		}
		awg, err := normalText(gateway["awg"])
		if err != nil || len(awg) > 8192 || strings.Count(awg, "LOCAL_DEVICE_KEY") != 1 || strings.Count(awg, "ASSIGNED_ADDRESS") != 1 ||
			!regexp.MustCompile(`(?m)^PrivateKey = LOCAL_DEVICE_KEY$`).MatchString(awg) ||
			!regexp.MustCompile(`(?m)^Address = ASSIGNED_ADDRESS$`).MatchString(awg) ||
			!regexp.MustCompile(`(?m)^HeaderProtectionKey = .+$`).MatchString(awg) ||
			!regexp.MustCompile(`(?m)^ContentPaddingAddition = .+$`).MatchString(awg) {
			return 0, "", nil, ErrConfiguration
		}
		counts := map[string]bool{}
		for _, line := range serverLine.FindAllStringSubmatch(awg, -1) {
			if number, err := strconv.Atoi(line[2]); err == nil && number >= 1 {
				counts[line[1]] = true
			}
		}
		// One server, one address: both ways of a server lead to it, and no two servers share one.
		endpoints := serverEndpoint.FindAllStringSubmatch(awg, -1)
		if len(counts) != 3 || len(endpoints) != 1 || endpoints[0][1] != host || hosts[host] {
			return 0, "", nil, ErrConfiguration
		}
		hosts[host] = true
		servers[target] = serverTemplate{host: host, network: second}
	}
	digest := sha256.Sum256(payload)
	return sequence, hex.EncodeToString(digest[:]), servers, nil
}

// ServerCatalogFloor gives the sequence and the digest of a catalogue of schema 4, to keep as a floor.
func ServerCatalogFloor(raw, anchor []byte) (uint64, string, error) {
	sequence, digest, _, err := serverCatalog(raw, anchor)
	return sequence, digest, err
}

// VerifyServerFloors is VerifyNormalFloors for catalogues of schema 4: the highest sequence seen and its digest.
func VerifyServerFloors(floors []json.RawMessage, anchor []byte) (uint64, string, error) {
	var floor uint64
	previous := ""
	for _, catalog := range floors {
		sequence, digest, err := ServerCatalogFloor(catalog, anchor)
		if err != nil || (sequence == floor && digest != previous) {
			return 0, "", ErrConfiguration
		}
		if sequence > floor {
			floor, previous = sequence, digest
		}
	}
	return floor, previous, nil
}

func verifyServerResponse(raw, anchor []byte, device, target string, floor uint64, previous string) (NormalConfiguration, error) {
	if !ServerIdent.MatchString(target) || !regexp.MustCompile(`^[0-9a-f]{32}$`).MatchString(device) {
		return NormalConfiguration{}, ErrConfiguration
	}
	value, err := normalObject(raw, MaxNormalResponse, "device country address tcp_id catalog gateway_id")
	if err != nil {
		return NormalConfiguration{}, err
	}
	actualDevice, deviceErr := normalText(value["device"])
	actualCountry, countryErr := normalText(value["country"])
	actualTarget, targetErr := normalText(value["gateway_id"])
	address, addressErr := normalText(value["address"])
	credential, credentialErr := normalText(value["tcp_id"])
	if deviceErr != nil || countryErr != nil || targetErr != nil || addressErr != nil || credentialErr != nil ||
		actualDevice != device || actualTarget != target || actualCountry != target[:2] ||
		!serverCredential.MatchString(credential) || strings.ReplaceAll(credential, "-", "") == strings.Repeat("0", 32) {
		return NormalConfiguration{}, ErrConfiguration
	}
	sequence, digest, servers, err := serverCatalog(value["catalog"], anchor)
	if err != nil || sequence < floor || (sequence == floor && previous != "" && previous != digest) {
		return NormalConfiguration{}, ErrConfiguration
	}
	server, listed := servers[target]
	prefix, err := netip.ParsePrefix(address)
	if !listed || err != nil || prefix.String() != address || prefix.Bits() != 32 {
		return NormalConfiguration{}, ErrConfiguration
	}
	octets := prefix.Addr().As4()
	if octets[0] != 10 || int(octets[1]) != server.network || (octets[2] == 0 && octets[3] <= 1) || (octets[2] == 255 && octets[3] == 255) {
		return NormalConfiguration{}, ErrConfiguration
	}
	return NormalConfiguration{Response: bytes.Clone(raw), Catalog: bytes.Clone(value["catalog"]), Sequence: sequence, Digest: digest}, nil
}

// VerifyServerResponse is VerifyNormalResponse for the reply to /friends/server-configuration/<target>: the catalogue
// of schema 4 and the address of this device in the network of that server.
func VerifyServerResponse(raw, anchor []byte, device, target string, floors []json.RawMessage) (NormalConfiguration, error) {
	if len(floors) > 3 {
		return NormalConfiguration{}, ErrConfiguration
	}
	floor, previous, err := VerifyServerFloors(floors, anchor)
	if err != nil {
		return NormalConfiguration{}, err
	}
	return verifyServerResponse(raw, anchor, device, target, floor, previous)
}
