import json

import pytest

from scripts import build_desktop_mesh as build


def test_current_candidate_has_exact_native_closure():
    manifest = build.verify_control_candidate()
    for path in ('carrier/desktopmesh/readiness_http.go', 'carrier/desktopmesh/normal_http.go',
                 'carrier/controlendpoint/origin.go', 'carrier/restrictedchat/client.go',
                 'clients/mesh/direct/direct.go',
                 'carrier/desktopmesh/control_origin_test.go', 'clients/mesh/materials/prepare.go',
                 'clients/mesh/normal/normal.go'):
        assert manifest['sources'][path]


@pytest.mark.parametrize('change', ['modified', 'extra', 'missing', 'origin'])
def test_candidate_rejects_source_or_origin_drift(tmp_path, monkeypatch, change):
    manifest = build.verify_control_candidate()
    original = manifest['sources'].copy()
    if change == 'modified':
        manifest['sources']['carrier/desktopmesh/readiness_http.go'] = '0' * 64
    elif change == 'extra':
        manifest['sources']['carrier/extra.go'] = '0' * 64
    elif change == 'missing':
        del manifest['sources']['carrier/desktopmesh/normal_http.go']
    else:
        manifest['origin'] = 'https://185.251.89.19:8443'
    destination = tmp_path / build.CANDIDATE_CLOSURE
    destination.parent.mkdir(parents=True)
    destination.write_text(json.dumps(manifest))
    monkeypatch.setattr(build, 'ROOT', tmp_path)
    monkeypatch.setattr(build, 'sources', lambda source: original)
    with pytest.raises(ValueError, match='closure mismatch'):
        build.verify_control_candidate()
