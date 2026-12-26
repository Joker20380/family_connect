package desktopmesh

import (
	"encoding/base64"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"testing"
)

type serverVectors struct {
	Anchor         string
	Device         string
	Configurations []struct {
		Name         string
		Target       string
		Valid        bool
		Floor        uint64
		PreviousHash string `json:"previous_hash"`
		Reply        json.RawMessage
	}
}

func serverFixture(test *testing.T) (serverVectors, []byte) {
	test.Helper()
	raw, err := os.ReadFile(filepath.Join("..", "..", "tests", "vectors", "server-list-v1.json"))
	if err != nil {
		test.Fatal(err)
	}
	var fixture serverVectors
	if json.Unmarshal(raw, &fixture) != nil {
		test.Fatal("fixture decode")
	}
	anchor, err := base64.StdEncoding.DecodeString(fixture.Anchor)
	if err != nil {
		test.Fatal(err)
	}
	return fixture, anchor
}

func TestServerConfigurationJudgesEveryVectorAsPythonDoes(test *testing.T) {
	fixture, anchor := serverFixture(test)
	accepted, refused := 0, 0
	for _, sample := range fixture.Configurations {
		made, err := verifyServerResponse(sample.Reply, anchor, fixture.Device, sample.Target, sample.Floor, sample.PreviousHash)
		if (err == nil) != sample.Valid {
			test.Fatalf("%s: valid %v, error %v", sample.Name, sample.Valid, err)
		}
		if err != nil {
			refused++
			continue
		}
		accepted++
		var reply struct {
			Catalog json.RawMessage
			Address string
		}
		json.Unmarshal(sample.Reply, &reply)
		sequence, digest, floorErr := ServerCatalogFloor(reply.Catalog, anchor)
		if floorErr != nil || made.Sequence != 7 || sequence != made.Sequence || digest != made.Digest || len(digest) != 64 {
			test.Fatalf("%s: floor %d %s %v", sample.Name, sequence, digest, floorErr)
		}
		if string(made.Catalog) != string(reply.Catalog) || len(made.Response) != len(sample.Reply) {
			test.Fatalf("%s: the configuration keeps the catalogue and the reply as they came", sample.Name)
		}
		if fmt.Sprint(made) != "[normal configuration redacted]" {
			test.Fatalf("%s: the configuration prints as %q", sample.Name, fmt.Sprint(made))
		}
		// The engine's check of the two built-in servers knows nothing of schema 4.
		if _, _, err := NormalCatalogFloor(reply.Catalog, anchor); err == nil {
			test.Fatalf("%s: schema 4 taken for schema 2", sample.Name)
		}
		// With the catalogue as a floor the same reply is accepted once more, and a higher floor refuses it.
		if _, err := VerifyServerResponse(sample.Reply, anchor, fixture.Device, sample.Target, []json.RawMessage{reply.Catalog}); err != nil {
			test.Fatalf("%s: the same catalogue as a floor: %v", sample.Name, err)
		}
		if _, err := verifyServerResponse(sample.Reply, anchor, fixture.Device, sample.Target, 8, ""); err == nil {
			test.Fatalf("%s: an older catalogue accepted", sample.Name)
		}
		if _, err := verifyServerResponse(sample.Reply, anchor, fixture.Device, sample.Target, 7, "0000000000000000000000000000000000000000000000000000000000000000"); err == nil {
			test.Fatalf("%s: another catalogue with the same sequence accepted", sample.Name)
		}
	}
	if accepted < 2 || refused < 15 {
		test.Fatalf("too few vectors: %d accepted, %d refused", accepted, refused)
	}
}

func TestServerConfigurationRefusesTheCatalogueOfTheBuiltInServersAndAnotherKey(test *testing.T) {
	fixture, anchor := serverFixture(test)
	var reply struct{ Catalog json.RawMessage }
	json.Unmarshal(fixture.Configurations[0].Reply, &reply)
	if _, _, err := ServerCatalogFloor(reply.Catalog, make([]byte, 32)); err == nil {
		test.Fatal("another key signed the catalogue")
	}
	if _, _, err := VerifyServerFloors([]json.RawMessage{reply.Catalog, []byte(`{}`)}, anchor); err == nil {
		test.Fatal("a damaged floor accepted")
	}
	earlier, normalAnchor := normalFixture(test, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", 3)
	var normal struct{ Catalog json.RawMessage }
	json.Unmarshal(earlier, &normal)
	if _, _, err := NormalCatalogFloor(normal.Catalog, normalAnchor); err != nil {
		test.Fatal(err)
	}
	if _, _, err := ServerCatalogFloor(normal.Catalog, normalAnchor); err == nil {
		test.Fatal("schema 2 taken for schema 4")
	}
	if _, err := VerifyServerResponse(earlier, normalAnchor, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "nl-amsterdam-1", nil); err == nil {
		test.Fatal("a reply of the two built-in servers taken for one of the list")
	}
	if _, err := VerifyServerResponse(fixture.Configurations[0].Reply, anchor, fixture.Device, "nl", nil); err == nil {
		test.Fatal("a country taken for a server")
	}
}
