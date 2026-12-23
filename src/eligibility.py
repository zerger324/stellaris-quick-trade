"""Generate Quick Trade's country-scope triggers from the local Stellaris data."""
import pathlib
import re

_TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|#[^\n]*|[{}=]|[^\s"#{}=]+')
# 需求.md §交易对象: mirrored_country and exiled are intentionally out of scope,
# even when their exclusive diplomacy module lists action_offer_trade_deal.
_TYPES = ('default', 'fallen_empire', 'awakened_fallen_empire')


def _tokens(path):
    text = path.read_text(encoding='utf-8-sig')
    return [s for s in _TOKEN.findall(text) if not s.startswith('#')]


def _fields(tokens):
    """Direct fields only. Lists/duplicate conditions inside blocks stay in order."""
    i = 0
    while i < len(tokens):
        if i + 2 >= len(tokens) or tokens[i + 1] != '=':
            raise ValueError(f'Unexpected field near {tokens[i:i+5]}')
        key, value = tokens[i], tokens[i + 2]
        i += 3
        if value == '{':
            start, depth = i, 1
            while i < len(tokens) and depth:
                depth += (tokens[i] == '{') - (tokens[i] == '}')
                i += 1
            if depth:
                raise ValueError(f'Unclosed block: {key}')
            value = tokens[start:i-1]
        yield key, value


def _action_conditions(common):
    actions = [block for path in sorted((common / 'diplomatic_actions').glob('*.txt'))
               for name, block in _fields(_tokens(path)) if name == 'action_offer_trade_deal']
    if len(actions) != 1:
        raise ValueError('Expected exactly one action_offer_trade_deal')
    fields = list(_fields(actions[0]))
    for name in ('potential', 'possible'):
        blocks = [v for k, v in fields if k == name]
        if len(blocks) != 1 or not isinstance(blocks[0], list) or not blocks[0]:
            raise ValueError(f'Missing or ambiguous action_offer_trade_deal.{name}')
        # Entering ROOT from the candidate puts the candidate in PREV. Only
        # accept the audited scope layout; nested scope changes could break PREV.
        stack = []
        line = []
        yield f'\t\t# action_offer_trade_deal.{name}'
        for i, token in enumerate(blocks[0]):
            if token.lower() == 'from':
                if any(k not in ('and', 'or', 'not', 'nor', 'hidden_trigger', 'custom_tooltip') for k in stack):
                    raise ValueError(f'Check FROM scope inside {stack}')
                token = 'prev'
            elif re.search(r'\b(?:prev|from)(?:\.|\b)', token, re.I) and not token.startswith('"'):
                raise ValueError(f'Check scope chain: {token}')
            if token == '}':
                stack.pop()
            line.append(token)
            if token in ('{', '}') or (i and blocks[0][i-1] == '='):
                yield '\t' * (2 + len(stack)) + ' '.join(line)
                line.clear()
            if token == '{':
                stack.append(blocks[0][i-2].lower())
        if stack or line:
            raise ValueError(f'Unexpected syntax in {name}')


def generate(game: pathlib.Path, out: pathlib.Path, viewer='root'):
    common = game / 'common'
    relations = sorted(name for path in (common / 'country_types').glob('*.txt')
                       for name, block in _fields(_tokens(path)) if isinstance(block, list)
                       and ('relations', 'yes') in _fields(block))
    if not relations:
        raise ValueError('No country types with relations = yes')
    types = '\n'.join(f'\t\tis_country_type = {name}' for name in _TYPES)
    relation_types = '\n'.join(f'\t\tis_country_type = {name}' for name in relations)
    conditions = '\n'.join(_action_conditions(common))
    text = f'''# Generated from country_types and action_offer_trade_deal. THIS = candidate, {viewer} = player.
qt_relations = {{
\tOR = {{
{relation_types}
\t}}
}}

qt_eligible = {{
\tis_ai = yes
\tNOT = {{ is_same_value = {viewer} }}
\tOR = {{
{types}
\t}}
\tqt_relations = yes
\thas_established_contact = {viewer}
\thas_communications = {viewer}
\tNOT = {{ is_at_war_with = {viewer} }}
\thas_attitude_behavior = {{ target = {viewer} behavior = trade }}
\t{viewer} = {{
{conditions}
\t}}
}}
'''
    dest = out / 'common' / 'scripted_triggers' / 'qt_eligibility.txt'
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding='utf-8')
