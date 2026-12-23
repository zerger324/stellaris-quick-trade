"""Generate the explicitly requested mirror formula; not an engine query API.

All persistent state belongs to the viewing player. qt_f_tmp on the candidate
contains only its own public-to-the-calculation scalar and is cleared in-place.
"""
from pathlib import Path
import re

RESOURCES = ('trade minerals food energy alloys consumer_goods volatile_motes '
             'exotic_gases rare_crystals sr_living_metal sr_zro sr_dark_matter').split()


def _tokens(text):
    return re.findall(r'"(?:\\.|[^"\\])*"|[{}=]|[^\s{}=]+', re.sub(r'#[^\n]*', '', text))


def _blocks(text):
    """Top-level key/body pairs, retaining nested source tokens."""
    ts = _tokens(text)
    i = 0
    while i + 2 < len(ts):
        key = ts[i]
        if ts[i + 1:i + 3] != ['=', '{']:
            i += 1
            continue
        j, depth = i + 3, 1
        while j < len(ts) and depth:
            depth += (ts[j] == '{') - (ts[j] == '}')
            j += 1
        if depth:
            raise ValueError(f'Unclosed block {key}')
        yield key, ' '.join(ts[i + 3:j - 1])
        i = j


def _load(game, folder):
    result = {}
    for p in sorted((game / 'common' / folder).glob('*.txt')):
        result.update(_blocks(p.read_text(encoding='utf-8-sig')))
    return result


def generate(game: Path, out: Path, viewer='root'):
    """Write qt_evaluate plus recipient-side ai_weight script values.

    Inputs on viewer=this: qt_g_RESOURCE, qt_r_RESOURCE, qt_monthly (0/1),
    qt_years; event_target:qt_ai is the candidate. Outputs: qt_ok, qt_score,
    qt_gets (AI receives), qt_gives (AI pays), qt_will, qt_cap.
    Tooltip scalars: qt_wg_RESOURCE / qt_wr_RESOURCE (recipient weight factors),
    qt_d_RESOURCE (revenue denominator), qt_cut_RESOURCE (0/1 clipping flag).
    Only active resources' detail fields should be displayed by the caller.
    """
    game, out = Path(game), Path(out)
    resources = _load(game, 'strategic_resources')
    personalities = _load(game, 'personalities')
    defines = '\n'.join(p.read_text(encoding='utf-8-sig') for p in sorted((game / 'common/defines').glob('*.txt')))

    def define(key, fallback):
        hits = re.findall(r'\b' + re.escape(key) + r'\s*=\s*([-+.\d]+)', re.sub(r'#[^\n]*', '', defines))
        if not hits or float(hits[-1]) != fallback:
            raise ValueError(f'Check 4.6.2 baseline: {key}: {hits}')
        return float(hits[-1])

    reserve = define('TRADE_MIN_RESOURCE_STOCKPILE', 500)
    share = define('TRADE_MAX_RESOURCE_PERCENT', .3)
    delta = define('TRADE_MIN_RESOURCE_DELTA', 10)
    base = define('TRADE_VALUE_RESOURCE', 2)
    month = define('TRADE_VALUE_RESOURCE_MONTHLY_MULT', .5)
    income_div = 2 * define('TRADE_VALUE_RESOURCE_INCOME_BASE', 50)
    cap = define('OFFER_TRADE_MIN_RESOURCE_THRESHOLD', .8)
    assert set(RESOURCES) <= resources.keys()
    values = []
    for r in RESOURCES:
        weight = dict(_blocks(resources.get(r, ''))).get('ai_weight', 'weight = 0')
        # Script values and ai_weight share the documented weight/modifier system.
        # Explicit base/multiply avoid script_values' special weight/factor rules.
        weight = re.sub(r'\bweight\s*=', 'base =', weight)
        weight = re.sub(r'\bfactor\s*=', 'multiply =', weight)
        values.append(f'qt_f_base_{r} = {{ {weight} }}')
        values.append(f'qt_f_weight_{r} = {{ base = 0 add = value:qt_f_base_{r} divide = 10 add = 1 min = 1 max = 2 }}')
    lines = ['qt_evaluate = {']

    def emit(text):
        lines.append('\t' + text)

    def setv(name, value):
        emit(f'set_variable = {{ which = {name} value = {value} }}')

    def op(kind, name, value):
        emit(f'{kind}_variable = {{ which = {name} value = {value} }}')

    def clamp(name, low, high=None):
        emit(f'if = {{ limit = {{ check_variable = {{ which = {name} value < {low} }} }} set_variable = {{ which = {name} value = {low} }} }}')
        if high is not None:
            emit(f'if = {{ limit = {{ check_variable = {{ which = {name} value > {high} }} }} set_variable = {{ which = {name} value = {high} }} }}')

    def ai_read(command, target):
        # No player input is ever copied onto the candidate.
        emit('event_target:qt_ai = { ' + command +
             f' {viewer} = {{ set_variable = {{ which = {target} value = prev.qt_f_tmp }} }} clear_variable = qt_f_tmp }}')

    def revenue(r, target, ai=False):
        command = f'export_trigger_value_to_variable = {{ trigger = resource_revenue_compare parameters = {{ resource = {r} }} variable = '
        if ai:
            ai_read(command + 'qt_f_tmp }', target)
        else:
            emit(command + target + ' }')

    for name, value in [('qt_ok', 1), ('qt_score', 0), ('qt_gets', 0), ('qt_gives', 0), ('qt_cap', 0), ('qt_will', 1)]:
        setv(name, value)
    for key, body in personalities.items():
        m = re.search(r'\btrade_willingness\s*=\s*([-+.\d]+)', body)
        if m:
            emit(f'if = {{ limit = {{ event_target:qt_ai = {{ has_ai_personality = {key} }} }} set_variable = {{ which = qt_will value = {m.group(1)} }} }}')
    emit('export_modifier_to_variable = { modifier = country_trade_attractiveness variable = qt_f_attract }')
    op('change', 'qt_will', 'qt_f_attract')
    clamp('qt_will', 0)
    setv('qt_low', 2)
    setv('qt_high', 1)
    for r in RESOURCES:
        g, q = f'qt_g_{r}', f'qt_r_{r}'
        emit(f'if = {{ limit = {{ OR = {{ check_variable = {{ which = {g} value > 0 }} check_variable = {{ which = {q} value > 0 }} }} }}')
        setv(f'qt_cut_{r}', 0)
        revenue(r, 'qt_f_player_rev')
        revenue(r, 'qt_f_ai_rev', True)
        setv(f'qt_d_{r}', 'qt_f_player_rev')
        op('change', f'qt_d_{r}', 'qt_f_ai_rev')
        op('divide', f'qt_d_{r}', int(income_div))
        op('change', f'qt_d_{r}', 1)
        ai_read(f'set_variable = {{ which = qt_f_tmp value = value:qt_f_weight_{r} }}', f'qt_wg_{r}')
        setv(f'qt_wr_{r}', f'value:qt_f_weight_{r}')
        ai_read(f'export_resource_stockpile_to_variable = {{ resource = {r} variable = qt_f_tmp }}', 'qt_f_stock')
        ai_read(f'export_resource_maximum_to_variable = {{ resource = {r} variable = qt_f_tmp }}', 'qt_f_max')
        ai_read(f'export_resource_income_to_variable = {{ resource = {r} variable = qt_f_tmp }}', 'qt_f_balance')
        setv('qt_f_amount', g)
        emit('if = { limit = { check_variable = { which = qt_monthly value = 1 } }')
        setv('qt_f_remaining', 'qt_f_balance')
        op('subtract', 'qt_f_remaining', q)
        setv('qt_f_fraction', 'qt_f_ai_rev')
        clamp('qt_f_fraction', 1)
        setv('qt_f_ratio', q)
        op('divide', 'qt_f_ratio', 'qt_f_fraction')
        emit(f'if = {{ limit = {{ check_variable = {{ which = {q} value > 0 }} OR = {{ check_variable = {{ which = qt_f_remaining value < {delta:g} }} check_variable = {{ which = qt_f_ratio value > {share:g} }} }} }} set_variable = {{ which = qt_ok value = 0 }} }}')
        emit('} else = {')
        setv('qt_f_remaining', 'qt_f_stock')
        op('subtract', 'qt_f_remaining', q)
        emit(f'if = {{ limit = {{ check_variable = {{ which = {q} value > 0 }} check_variable = {{ which = qt_f_remaining value < {reserve:g} }} }} set_variable = {{ which = qt_ok value = 0 }} }}')
        setv('qt_f_room', 'qt_f_max')
        op('multiply', 'qt_f_room', cap)
        op('subtract', 'qt_f_room', 'qt_f_stock')
        clamp('qt_f_room', 0)
        emit(f'if = {{ limit = {{ is_variable_set = qt_f_room check_variable = {{ which = qt_f_amount value > qt_f_room }} }} set_variable = {{ which = qt_f_amount value = qt_f_room }} set_variable = {{ which = qt_cap value = 1 }} set_variable = {{ which = qt_cut_{r} value = 1 }} }}')
        emit('}')
        # Fixed-point division is not associative with later multiplication.
        for side, amount, total in [('g', 'qt_f_amount', 'qt_gets'), ('r', q, 'qt_gives')]:
            for field, cmp in [('low', '<'), ('high', '>')]:
                emit(f'if = {{ limit = {{ check_variable = {{ which = qt_{side}_{r} value > 0 }} check_variable = {{ which = qt_w{side}_{r} value {cmp} qt_{field} }} }} set_variable = {{ which = qt_{field} value = qt_w{side}_{r} }} }}')
            setv('qt_f_value', base)
            op('multiply', 'qt_f_value', f'qt_w{side}_{r}')
            if side == 'g':
                op('multiply', 'qt_f_value', 'qt_will')
            op('divide', 'qt_f_value', f'qt_d_{r}')
            emit(f'if = {{ limit = {{ check_variable = {{ which = qt_monthly value = 1 }} }} multiply_variable = {{ which = qt_f_value value = {month:g} }} }} else = {{ divide_variable = {{ which = qt_f_value value = 12 }} }}')
            op('multiply', 'qt_f_value', amount)
            emit('if = { limit = { check_variable = { which = qt_monthly value = 1 } } multiply_variable = { which = qt_f_value value = qt_years } }')
            op('change', total, 'qt_f_value')
        emit('}')
    emit('floor_variable = qt_gets')
    emit('floor_variable = qt_gives')
    setv('qt_score', 'qt_gets')
    op('subtract', 'qt_score', 'qt_gives')
    clamp('qt_score', -1000, 1000)
    for name in ('attract player_rev ai_rev stock max balance amount remaining fraction ratio room unit value').split():
        emit(f'clear_variable = qt_f_{name}')
    lines.append('}')
    for folder, filename, text in [('script_values', 'qt_formula_values.txt', '\n'.join(values)), ('scripted_effects', 'qt_formula_effects.txt', '\n'.join(lines))]:
        path = out / 'common' / folder / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        # Clausewitz data starts with the actual top-level key. Only localisation needs a BOM.
        path.write_text(text + '\n', encoding='utf-8')
    return {'resources': RESOURCES, 'personality_count': sum('trade_willingness' in b for b in personalities.values()), 'tooltip_fields': ['qt_wg_<res>', 'qt_wr_<res>', 'qt_d_<res>', 'qt_cut_<res>']}
