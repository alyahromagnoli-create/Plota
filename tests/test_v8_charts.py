"""Numerical and input checks for the v8 chart types."""
import numpy as np
import pandas as pd
import pytest
from types import SimpleNamespace
from engine import new_project, new_layer, render_project


def axes(kind, columns, ys):
    project = new_project()
    layers = project['panels'][0]['layers']
    layers.extend(dict(new_layer('source', 'x', y), kind=kind) for y in ys)
    source = SimpleNamespace(frame=pd.DataFrame(columns))
    return render_project(project, {'source': source}).axes[0]


def test_stacks_preserve_values_and_percentages():
    data = dict(x=['A','B'], a=[1,4], b=[3,6])
    raw = axes('stack_bar', data, ['a','b']).patches
    np.testing.assert_allclose([r.get_y() for r in raw[2:]], [1,4])
    percent = axes('stack_percent', data, ['a','b']).patches
    np.testing.assert_allclose([r.get_height() for r in percent[:2]], [25,40])
    np.testing.assert_allclose([r.get_y()+r.get_height() for r in percent[2:]], 100)


def test_paired_omits_incomplete_pairs():
    ax = axes('paired', dict(x=[1,2,np.nan], a=[1.5,2.4,8]), ['a'])
    assert len(ax.lines) == 2
    np.testing.assert_allclose(ax.lines[1].get_ydata(), [2,2.4])


def test_small_group_student_interval():
    ax = axes('mean_ci', dict(x=['A']*3, a=[2,3,4]), ['a'])
    actual = ax.collections[0].get_segments()[0][:,1]
    np.testing.assert_allclose(actual, 3 + np.array([-1,1])*4.30265273/np.sqrt(3))


@pytest.mark.parametrize('kind', ['raincloud','ridgeline'])
def test_profile_uses_valid_samples(kind):
    ax = axes(kind, dict(a=[1,2,np.nan,4], b=[2,4,5,6]), ['a','b'])
    assert [t.get_text() for t in ax.get_yticklabels()] == ['a','b']
    if kind == 'raincloud':
        assert sum(len(c.get_offsets()) for c in ax.collections if type(c).__name__=='PathCollection') == 7


@pytest.mark.parametrize(('kind','data'), [
    ('stack_percent',dict(x=['A','B'],a=[0,3])),
    ('stack_area',dict(x=[1,1],a=[1,3])),
    ('mean_ci',dict(x=['A','B'],a=[2,3])),
    ('raincloud',dict(x=[1,2],a=[3,3])),
])
def test_undefined_inputs_raise(kind, data):
    with pytest.raises(ValueError):
        axes(kind, data, ['a'])

