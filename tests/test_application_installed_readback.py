import pytest

from control import application_installed_readback as reader
from scripts.control_ha_initial import save


@pytest.mark.parametrize('fault',['source','mapping','selected','binding'])
def test_independent_reader_refuses_stale_binding_before_runtime_observation(tmp_path,monkeypatch,fault):
    source = tmp_path/'source.py'
    source.write_text('pinned')
    mapping = tmp_path/'business'
    mapping.mkdir()
    info = mapping.stat()
    contract = tmp_path/'contract.json'
    contract.write_text('{}')
    operation = tmp_path/'operation'
    operation.mkdir(mode=0o700)
    manifest = tmp_path/'manifest.json'
    value = dict(sources={str(source):reader.digest(source)},persistent=[
        dict(source=str(mapping),identity=[info.st_dev,info.st_ino])],runtime=str(tmp_path))
    if fault == 'source':
        value['sources'][str(source)] = '0'*64
    elif fault == 'mapping':
        value['persistent'][0]['identity'][1] += 1
    save(manifest,value)
    save(operation/'application-binding.json',dict(schema=1,boot='wrong-boot' if fault == 'binding' else 'current',
        manifest_sha256=reader.digest(manifest),capture_lease=None))
    monkeypatch.setattr(reader,'boot',lambda:'current')
    monkeypatch.setattr(reader,'load',lambda _: {'runtime':str(tmp_path)})
    monkeypatch.setattr(reader,'selected',lambda _: tmp_path/'foreign' if fault == 'selected' else operation)
    def forbidden(*args,**kwargs):
        pytest.fail('runtime observation before source/target binding validation')
    monkeypatch.setattr(reader,'Driver',forbidden)
    with pytest.raises(ValueError,match='APPLICATION_READER_'):
        reader.observe(contract,manifest,operation)
