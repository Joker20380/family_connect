// Package disposable makes the Family profiles that tests need and nobody keeps.
package disposable

import (
	"crypto/ed25519"
	"crypto/rand"
	"crypto/sha256"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/hex"
	"encoding/json"
	"encoding/pem"
	"math/big"
	"net/url"
	"strings"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
)

// Profiles issues a device and the gateway it belongs to. They know each other
// for an hour and nobody else ever trusts them.
func Profiles(test testing.TB) (device, gateway []byte) {
	test.Helper()
	devices, gateway := Family(test, 1)
	return devices[0], gateway
}

// Family issues several devices of one gateway.
func Family(test testing.TB, count int) (devices [][]byte, gateway []byte) {
	test.Helper()
	now := time.Now()
	check := func(err error) {
		if err != nil {
			test.Fatal(err)
		}
	}
	_, authority, err := ed25519.GenerateKey(rand.Reader)
	check(err)
	root := &x509.Certificate{SerialNumber: big.NewInt(1), Subject: pkix.Name{CommonName: "disposable authority"}, NotBefore: now.Add(-time.Minute), NotAfter: now.Add(time.Hour), IsCA: true, BasicConstraintsValid: true, KeyUsage: x509.KeyUsageCertSign | x509.KeyUsageCRLSign}
	rootDER, err := x509.CreateCertificate(rand.Reader, root, root, authority.Public(), authority)
	check(err)
	root, err = x509.ParseCertificate(rootDER)
	check(err)
	crl, err := x509.CreateRevocationList(rand.Reader, &x509.RevocationList{Number: big.NewInt(1), ThisUpdate: now.Add(-time.Minute), NextUpdate: now.Add(time.Hour)}, root, authority)
	check(err)
	encode := func(kind string, der []byte) string {
		return string(pem.EncodeToMemory(&pem.Block{Type: kind, Bytes: der}))
	}
	create := func(role string, serial int64, usage x509.ExtKeyUsage) familysession.Credentials {
		public, private, err := ed25519.GenerateKey(rand.Reader)
		check(err)
		identity := make([]byte, 64)
		rand.Read(identity[:32])
		copy(identity[32:], public)
		reference := sha256.Sum256(identity)
		uri, err := url.Parse("urn:family-connect:identity:" + hex.EncodeToString(identity))
		check(err)
		certificate := &x509.Certificate{SerialNumber: big.NewInt(serial), Subject: pkix.Name{SerialNumber: hex.EncodeToString(reference[:16]), OrganizationalUnit: []string{"protocol=" + familysession.Protocol, "family=" + strings.Repeat("a", 32), "role=" + role, "revision=1"}}, NotBefore: now.Add(-time.Minute), NotAfter: now.Add(time.Hour), ExtKeyUsage: []x509.ExtKeyUsage{usage}, DNSNames: []string{"gateway.family-connect.test"}, URIs: []*url.URL{uri}}
		der, err := x509.CreateCertificate(rand.Reader, certificate, root, public, authority)
		check(err)
		key, err := x509.MarshalPKCS8PrivateKey(private)
		check(err)
		return familysession.Credentials{Certificate: encode("CERTIFICATE", der), PrivateKey: encode("PRIVATE KEY", key), Authority: encode("CERTIFICATE", rootDER), Revocations: encode("X509 CRL", crl), Family: strings.Repeat("a", 32), Gateway: hex.EncodeToString(reference[:16]), MinimumRevision: 1, MinimumCRL: 1}
	}
	encoded := func(profile familysession.Credentials) []byte {
		raw, err := json.Marshal(profile)
		check(err)
		return raw
	}
	server := create("gateway", 2, x509.ExtKeyUsageServerAuth)
	for index := range count {
		client := create("device", int64(3+index), x509.ExtKeyUsageClientAuth)
		client.Gateway = server.Gateway
		devices = append(devices, encoded(client))
	}
	return devices, encoded(server)
}
