"""What the window says while MESH connects; read from the source, so that no display is needed."""
import ast
from pathlib import Path

tree = ast.parse((Path(__file__).resolve().parents[1] / 'app.py').read_text())
code = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'mesh_wait')
space = {}
exec(compile(ast.Module([code], []), 'app.py', 'exec'), space)
mesh_wait = space['mesh_wait']


def test_the_password_comes_first():
    assert 'паролем' in mesh_wait(None, 5)[0] and 'password' in mesh_wait(None, 5)[1]


def test_the_wait_is_named_and_counted_in_steps_of_five_seconds():
    assert mesh_wait(100, 103) == ('MESH подключается до минуты, не прерывайте', 'MESH takes up to a minute, let it finish')
    assert mesh_wait(100, 129)[0].endswith('Прошло 25 с') and mesh_wait(100, 129)[1].endswith('25 s so far')


def test_after_a_minute_the_promise_is_not_repeated():
    for text in mesh_wait(100, 163):
        assert '60' in text and 'до минуты' not in text and 'up to a minute' not in text
