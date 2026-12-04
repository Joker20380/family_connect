import pytest

from scripts.continuity_mounts import override


def test_reset_precedes_restoration_of_both_bind_lists():
    assert override('/source.sock:/destination.sock:rbind', '/public:/output:rbind') == (
        '[Service]\nBindReadOnlyPaths=\nBindPaths=/public:/output:rbind\n'
        'BindReadOnlyPaths=/source.sock:/destination.sock:rbind\n')


def test_no_writable_bind_is_added_to_readonly_consumer():
    assert override('/source:/destination') == (
        '[Service]\nBindReadOnlyPaths=\nBindPaths=\nBindReadOnlyPaths=/source:/destination\n')


@pytest.mark.parametrize('readonly,writable', [('', ''), ('/source', None),
    ('/source\nExecStart=/unapproved', ''), ('/source', '/public\r'), ('/source\0', '')])
def test_invalid_unit_text_refused(readonly, writable):
    with pytest.raises(ValueError):
        override(readonly, writable)
