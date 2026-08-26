from jsonpath_ng import parse

def check_jsonpath(json_data, expr):
    matches = parse(expr).find(json_data)
    if not matches:
        return None
    return [m.value for m in matches]
