import ast
import datetime

from pedal.core.feedback import Feedback
from pedal.core.final_feedback import FinalFeedback
from pedal.sandbox.result import is_sandbox_result
from pedal.types import new_types

# acbart: Provide JSONEncoder for Skulpt compatibility
try:
    from json import JSONEncoder
except AttributeError:
    class JSONEncoder:
        pass


class PedalJSONEncoder(JSONEncoder):
    """
    Custom JSON Encoder to handle weird Pedal values nested in Feedback Functions,
    including things like SandboxResult.
    """
    def _iterencode(self, o, markers=None):
        if is_sandbox_result(o):
            return super()._iterencode(o._actual_value, markers)
        else:
            return super()._iterencode(o, markers)

    def iterencode(self, o, _one_shot=False):
        if is_sandbox_result(o):
            return super().iterencode(o._actual_value, _one_shot)
        else:
            return super().iterencode(o, _one_shot)

    def default(self, obj):
        if not isinstance(obj, type) and callable(getattr(obj, 'to_json', None)):
            return obj.to_json()
        if isinstance(obj, (datetime.datetime, datetime.date, datetime.time)):
            return obj.isoformat()
        elif isinstance(obj, datetime.timedelta):
            if obj.days:
                return str(obj)
            return (datetime.datetime.min + obj).time().isoformat()
        elif isinstance(obj, new_types.Type):
            return str(obj)
        elif isinstance(obj, ast.AST):
            return obj.__class__.__name__
        try:
            return repr(obj)
        except:
            return '<not serializable>'


def clean_json(obj):
    """Normalize objects for JSON, truncating only references to ancestors."""
    active = set()
    encoder = PedalJSONEncoder()
    primitives = (str, int, float, bool, type(None))

    def clean(value):
        if type(value) in primitives:
            return value
        marker = id(value)
        if marker in active:
            return '<recursive>'
        active.add(marker)
        try:
            if is_sandbox_result(value):
                return clean(value._actual_value)
            if isinstance(value, primitives):
                return value
            if isinstance(value, Feedback):
                return clean(value._json_data())
            if isinstance(value, FinalFeedback):
                return clean(value._json_data(clean))
            if isinstance(value, dict):
                return {key if isinstance(key, primitives) else repr(key): clean(item)
                        for key, item in value.items()}
            if isinstance(value, (set, frozenset, list, tuple)):
                return [clean(item) for item in value]
            return clean(encoder.default(value))
        finally:
            active.remove(marker)

    return clean(obj)
