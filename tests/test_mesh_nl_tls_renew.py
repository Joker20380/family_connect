import pytest

from scripts import mesh_nl_tls_renew as tls


def rule(**overrides):
    return dict(family='inet', table='family_connect_ingress', chain='input', handle=37,
                comment=tls.TAG, expr=tls.MATCHES, **overrides)


def test_normal_renew_preserves_certbot_due_policy():
    command = tls.certbot_command(False)
    assert 'renew' in command and '--force-renewal' not in command and '--dry-run' not in command
    assert '--server' not in command and '--preferred-profile' not in command
    assert tls.certbot_command(True) == command + ['--dry-run']


@pytest.mark.parametrize('foreign', ['expr', 'comment', 'duplicate', 'family'])
def test_cleanup_never_deletes_foreign_or_ambiguous_rules(monkeypatch, foreign):
    actual = rule()
    entries = [actual]
    if foreign == 'duplicate':
        entries.append(rule())
    else:
        actual[foreign] = 'foreign'
    monkeypatch.setattr(tls, 'rules', lambda: entries)
    calls = []
    monkeypatch.setattr(tls, 'run', lambda *args: calls.append(args))
    if foreign == 'comment':
        tls.cleanup()
    else:
        with pytest.raises(ValueError):
            tls.cleanup()
    assert not calls


def test_lost_add_response_is_reconciled_by_exact_rule_not_replayed(monkeypatch):
    entries = [rule()]
    monkeypatch.setattr(tls, 'rules', lambda: entries.copy())
    calls = []

    def run(*args):
        calls.append(args)
        entries.clear()

    monkeypatch.setattr(tls, 'run', run)
    with pytest.raises(ValueError, match='UNRECONCILED_FIREWALL_RULE'):
        tls.open_challenge()
    assert not calls
    tls.cleanup()
    tls.cleanup()
    assert calls == [('/usr/sbin/nft', 'delete', 'rule', *tls.CHAIN, 'handle', '37')]
