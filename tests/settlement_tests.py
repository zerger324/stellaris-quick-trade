"""Run the generated settlement effects without starting Stellaris or building a mod.

python3 -B settlement_tests.py

Only the settlement subset is interpreted. Economic side effects are recorded in
order; a missing scope/variable or unknown command fails rather than being ignored.
The engine's diplomacy and pricing calculations are controlled inputs here.
"""
import operator
import re
from decimal import Decimal as D
from pathlib import Path

RES = ('trade minerals food energy alloys consumer_goods volatile_motes '
       'exotic_gases rare_crystals sr_living_metal sr_zro sr_dark_matter').split()
CMP = {'=': operator.eq, '<': operator.lt, '>': operator.gt, '<=': operator.le, '>=': operator.ge}
OPS = {'set_variable': lambda old, n: n, 'change_variable': operator.add,
       'subtract_variable': operator.sub, 'multiply_variable': operator.mul,
       'divide_variable': operator.truediv}


def parse(text):
    # Preserve repeated `if`, `limit`, and scope entries and their execution order.
    tokens = iter(t for t in re.findall(r'"(?:\\.|[^"\\])*"|#[^\n]*|[{}]|[<>=]+|[^\s#{}=<>]+', text)
                  if not t.startswith('#'))

    def block(nested=False):
        result = []
        for key in tokens:
            if key == '}':
                assert nested, 'unexpected }'
                return result
            op, val = next(tokens), next(tokens)
            assert op in CMP, (key, op, val)
            result.append((key, op, block(True) if val == '{' else val))
        assert not nested, 'missing }'
        return result
    return block()


def fields(body):
    out = {k: v for k, _, v in body}
    assert len(out) == len(body), ('duplicate key', list(out))
    return out


class Country:
    def __init__(self):
        self.var = {}
        self.stock = dict.fromkeys(RES, D(2000))
        self.cap = dict.fromkeys(RES, D(10000))
        self.opinion = {}
        self.flags = set()

    def state(self):
        return self.stock.copy(), self.cap.copy(), self.var.copy(), self.opinion.copy(), self.flags.copy()


class Trial:
    def __init__(self, effects, ai=None):
        self.fx = effects
        self.player, self.ai = Country(), ai or Country()
        self.targets = {'root': self.player, 'from': self.ai, 'event_target:qt_ai': self.ai}
        self.writes = []
        self.trade_flags = []
        self.eligible = self.relations = True
        self.score = 25
        self.valid = True
        self.days=359
        self.war=False
        self.countries=[self.player,self.ai]
        self.notices=[]
        self.player.var.update({f'qt_pay_{s}_{r}': D(0) for s in 'gr' for r in RES})

    def scope(self, key, cur, prev):
        if key == 'this':
            return cur
        if key == 'prev':
            assert prev is not None
            return prev
        return self.targets[key]

    def value(self, token, cur, prev):
        if token=='trigger:days_passed':return D(self.days)
        if re.fullmatch(r'[+-]?\d+(?:\.\d+)?', token):
            return D(token)
        if '.' in token:
            scope, token = token.split('.', 1)
            cur = self.scope(scope, cur, prev)
        return cur.var[token]

    def test(self, body, cur, prev, join=all):
        def one(k, v):
            if k=='qt_offer_allowed':return self.test(self.fx[k],cur,prev)==(v=='yes')
            if k=='exists' and v=='overlord':return hasattr(cur,'overlord')
            if k=='overlord':return self.test(v,cur.overlord,cur)
            if k in ('resource_expenses_compare','resource_revenue_compare'):
                d=fields(v);return (k,d['category'],d['resource']) in cur.flags
            if k == 'check_variable':
                (_, _, name), (label, op, amount) = v
                assert label == 'value'
                return CMP[op](cur.var.get(name, 0), self.value(amount, cur, prev))
            if k == 'is_variable_set':
                return v in cur.var
            if k=='is_at_war_with':return self.war
            if k == 'has_country_flag':
                return v in cur.flags
            if k in ('OR', 'AND', 'NOT', 'NOR'):
                passed = self.test(v, cur, prev, all if k == 'AND' else any)
                return not passed if k in ('NOT', 'NOR') else passed
            if k == 'exists':
                return v in self.targets
            if k == 'is_same_value':
                return cur is self.scope(v, cur, prev)
            if k in ('qt_relations', 'qt_eligible', 'always', 'is_ai', 'is_nomadic', 'is_wilderness_empire'):
                value = {'qt_relations': self.relations, 'qt_eligible': self.eligible,
                         'always': True, 'is_ai': cur is self.ai, 'is_nomadic': 'nomad' in cur.flags,
                         'is_wilderness_empire': False}[k]
                return value == (v == 'yes')
            return self.test(v, self.scope(k, cur, prev), cur)
        return join(one(k, v) for k, _, v in body)

    def call(self, name):
        self.run(self.fx[name], self.player, None)

    def run(self, body, cur, prev):
        matched = None
        for k, op, v in body:
            assert op == '='
            if k in ('if', 'else_if'):
                assert v[0][0] == 'limit'
                if k == 'if':
                    matched = False
                assert matched is not None
                if not matched and self.test(v[0][2], cur, prev):
                    self.run(v[1:], cur, prev)
                    matched = True
                continue
            if k == 'else':
                assert matched is not None
                if not matched:
                    self.run(v, cur, prev)
                matched = None
                continue
            matched = None
            if k=='every_country':
                for c in self.countries:
                    if v[0][0]!='limit' or self.test(v[0][2],c,cur):
                        self.run(v[1:] if v[0][0]=='limit' else v,c,cur)
            elif k=='while':
                for _ in range(int(cur.var[v[0][2]])):self.run(v[1:],cur,prev)
            elif k=='floor_variable':cur.var[v]=D(int(cur.var[v]))
            elif k in ('export_resource_income_to_variable','export_trigger_value_to_variable'):
                cur.var[fields(v)['variable']]=D(100 if k.startswith('export_trigger') else 40)
            elif k in OPS:
                d = fields(v)
                name = d['which']
                cur.var[name] = OPS[k](cur.var.get(name, D(0)), self.value(d['value'], cur, prev))
            elif k == 'clear_variable':
                cur.var.pop(v, None)
            elif k == 'set_country_flag':
                if v=='has_negotiated_trade_deal':
                    assert cur is self.player and len(self.writes)>0
                    self.trade_flags.append(len(self.writes))
                cur.flags.add(v)
            elif k == 'remove_country_flag':
                cur.flags.discard(v)
            elif k == 'save_event_target_as':
                self.targets['event_target:' + v] = cur
            elif k in ('export_resource_maximum_to_variable', 'export_resource_stockpile_to_variable'):
                d = fields(v)
                source = cur.cap if k == 'export_resource_maximum_to_variable' else cur.stock
                cur.var[d['variable']] = source[d['resource']]
            elif k == 'add_resource':
                d = fields(v)
                mult = self.value(d.pop('mult', '1'), cur, prev)
                assert d
                for resource, unit in d.items():
                    delta = self.value(unit, cur, prev) * mult
                    cur.stock[resource] = min(cur.cap[resource],cur.stock[resource]+delta)
                    assert 0 <= cur.stock[resource] <= cur.cap[resource], (resource, delta, cur.stock[resource])
                    self.writes.append((cur, resource, delta))
            elif k == 'add_opinion_modifier':
                d = fields(v)
                who = self.scope(d['who'], cur, prev)
                assert cur is self.ai and who is self.player and d['modifier'] == 'opinion_trade_gift'
                inc = self.value(d.get('mult', '1'), cur, prev)
                # Vanilla base=1, accumulative=yes, max=100. Also check raw mult.
                cur.opinion[who] = min(100, cur.opinion.get(who, 0) + inc)
                self.writes.append((cur, 'opinion_trade_gift', inc))
            elif k == 'qt_evaluate':
                assert cur is self.player and self.targets['event_target:qt_ai'] is self.ai
                cur.var.update(qt_ok=int(self.valid), qt_score=self.score, qt_gets=self.score+5, qt_gives=5)
            elif k in ('qt_market','qt_edit','log'):
                continue  # UI and valuation are exercised separately in verify.py
            elif k == 'country_event':
                assert fields(v)['id'] in ('quick_trade.3','quick_trade.33')
                self.notices.append(fields(v)['id'])
            elif k in self.fx:
                assert v == 'yes'
                self.run(self.fx[k], cur, prev)
            elif k == 'hidden_effect':
                self.run(v, cur, prev)
            elif k in ('root', 'from', 'prev', 'this') or k.startswith('event_target:'):
                self.run(v, self.scope(k, cur, prev), cur)
            else:
                raise AssertionError(('unsupported settlement command', k, v))

    def check(self, expected):
        before = self.ai.state(), self.player.stock.copy(), self.player.opinion.copy(), self.writes.copy()
        self.call('qt_spot_check')
        assert self.player.var['qt_pay_ok'] == expected, (expected, self.player.var['qt_pay_ok'])
        assert before == (self.ai.state(), self.player.stock, self.player.opinion, self.writes), 'check mutated state'

    def apply(self):
        self.check(1)
        p, a = self.player, self.ai
        original = p.stock.copy(), a.stock.copy(), a.var.copy(), a.opinion.copy()
        self.call('qt_payment_apply')
        for r in RES:
            delta = p.var['qt_pay_g_' + r] - p.var['qt_pay_r_' + r]
            assert p.stock[r] == original[0][r] - delta, (r, 'player')
            assert a.stock[r] == original[1][r] + delta, (r, 'AI')
            assert p.stock[r] + a.stock[r] == original[0][r] + original[1][r], (r, 'conservation')
        assert a.var == original[2] and a.opinion == original[3] and not p.opinion


def payments(fx):
    # Every resource in each direction, including exact equality and a fractional
    # deficit. Run success AFTER failures to catch sticky error and temp state.
    for i, r in enumerate(RES):
        for side in 'gr':
            t = Trial(fx)
            src, dest = (t.player, t.ai) if side == 'g' else (t.ai, t.player)
            amount = D(100 + i)
            t.player.var[f'qt_pay_{side}_{r}'] = amount
            src.stock[r] = amount - D('0.01')
            t.check(0)
            src.stock[r] = amount
            dest.stock[r] = dest.cap[r] - amount + D('0.01')
            t.check(1)
            dest.stock[r] = dest.cap[r] - amount
            t.apply()
            assert src.stock[r] == 0 and dest.stock[r] == dest.cap[r]
    for reverse in (0, 1):
        t = Trial(fx)
        for n, r in enumerate(RES):
            side = 'gr'[(n + reverse) % 2]
            t.player.var[f'qt_pay_{side}_{r}'] = 1 + n * 17
        last = t.player if side == 'g' else t.ai
        last.stock[r] = D(0)
        t.check(0)
        last.stock[r] = D(2000)
        t.apply()
    print('OK: 12 resources both ways, payer shortages, multi-resource baskets and conservation within capacity')


def rewards(fx):
    for score in (-1000, -1, 0, 1, *range(2, 103), 1000):
        t = Trial(fx)
        t.player.var['qt_score'] = score
        t.call('qt_reward')
        expected = min(100, max(0, score - 1))
        assert t.writes == ([(t.ai, 'opinion_trade_gift', expected)] if expected else []), (score, t.writes)
        assert not t.ai.var
    t = Trial(fx)
    t.player.var['qt_score'] = 25
    t.ai.opinion[t.player] = 90
    t.call('qt_reward')
    assert t.ai.opinion[t.player] == 100
    print('OK: gift modifier direction, raw mult for scores -1000..1000 (all steps 1..102), accumulation cap')


def proposal(fx, ai=None, *, gift=False, overlap=False):
    t = Trial(fx, ai)
    v = t.player.var
    t.player.flags.add('qt_card_open')
    v.update({'qt_slot@prev':257,'qt_selected':257,'qt_count':5})
    t.targets.update({'event_target:qt_contact': t.ai, 'event_target:qt_viewer': t.player})
    v.update(qt_mode=1,qt_pending=0, qt_changed=0, qt_monthly=0, qt_years=10, qt_error=0, qt_dirty=0,
             qt_sumg=120, qt_sumr=0 if gift else 10, qt_contact_score=t.score,
             qt_contact_gets=30, qt_contact_gives=5)
    v.update({f'qt_{s}_{r}': 0 for s in 'gr' for r in RES})
    v.update(qt_g_trade=100, qt_g_food=20)
    if not gift:
        v['qt_r_trade' if overlap else 'qt_r_alloys'] = 10
    t.call('qt_copy_draft')
    t.call('qt_prepare')
    assert not t.writes and not t.trade_flags, 'preview must not settle a trade'
    return t


def reject(t, label):
    flags = list(t.trade_flags)
    before = t.player.stock.copy(), t.ai.stock.copy(), t.ai.opinion.copy(), t.writes.copy()
    t.call('qt_commit')
    assert before == (t.player.stock, t.ai.stock, t.ai.opinion, t.writes), label
    assert t.player.var.get('qt_pending', 0) == 0, label
    assert t.trade_flags==flags, label


def commits(fx):
    for player_subject in (True,False):
        for gift in (True,False):
            t=proposal(fx,gift=gift);assert t.player.var['qt_pending']==1
            sub,lord=(t.player,t.ai) if player_subject else (t.ai,t.player)
            sub.overlord=lord;sub.flags.add(('resource_expenses_compare','subject_tax','energy'))
            reject(t,'new basic tax blocks food at confirmation')
    for side in ('g','r'):
        t=proposal(fx);v=t.player.var
        v['qt_'+side+'_minerals']=v['qt_contact_'+side+'_minerals']=1
        t.call('qt_prepare');assert v['qt_pending']==1
        (t.player if side=='g' else t.ai).flags.add('nomad')
        reject(t,'nomadic seller at confirmation')
    print('OK: recheck new agreement and nomadic supplier before settlement')
    # Control the accepted valuation separately: a mixed gift can have a
    # worthless full-stock component while the other resource carries value.
    for is_gift in (False,True):
        for room in (0,3):
            t=proposal(fx,gift=is_gift)
            t.ai.cap['food']=2000+room
            t.player.cap['alloys']=2000+room
            t.call('qt_prepare');assert t.player.var['qt_pending']==1
            t.call('qt_commit')
            assert t.trade_flags and t.player.stock['food']==1980 and t.ai.stock['food']==2000+room
            assert t.ai.stock['alloys']==(2000 if is_gift else 1990)
            assert t.player.stock['alloys']==(2000 if is_gift else 2000+room)
            assert t.ai.stock['trade']==2100 and t.player.stock['trade']==1900
    print('OK: full/partial receivers do not block accepted exchanges or gifts; full debit and capped receipt')
    for score in (0,1):
        t=proposal(fx,gift=True);t.score=score
        t.player.var.update(qt_contact_score=score,qt_contact_gets=score+5)
        t.call('qt_prepare')
        if score==0:
            reject(t,'zero value gift')
        else:
            t.call('qt_commit');assert t.trade_flags==[4] and not t.ai.opinion
    closed=proposal(fx);closed.call('qt_release');reject(closed,'cancelled card')
    gift = proposal(fx,gift=True)
    gift.call('qt_commit')
    assert gift.trade_flags==[4] and 'has_negotiated_trade_deal' in gift.player.flags
    assert 'has_negotiated_trade_deal' not in gift.ai.flags
    assert gift.player.stock['trade']==1900 and gift.ai.stock['trade']==2100
    assert gift.player.stock['alloys']==gift.ai.stock['alloys']==2000
    assert gift.ai.opinion[gift.player]==24
    reject(gift,'duplicate gift')
    t = proposal(fx)
    assert t.player.var['qt_pending'] == 1
    t.call('qt_commit')
    assert (t.player.stock['trade'], t.player.stock['food'], t.player.stock['alloys']) == (1900, 1980, 2010)
    assert (t.ai.stock['trade'], t.ai.stock['food'], t.ai.stock['alloys']) == (2100, 2020, 1990)
    assert t.ai.opinion[t.player] == 24
    assert t.trade_flags==[6] and 'has_negotiated_trade_deal' in t.player.flags
    reject(t, 'double click')
    reject(proposal(fx, overlap=True), 'same resource on both sides')
    for label, change in (
        ('replaced target', lambda t: t.player.var.update(qt_selected=258)),
        ('expired card', lambda t: t.player.flags.clear()),
        ('edited draft', lambda t: t.player.var.update(qt_r_alloys=11)),
        ('edited mode', lambda t: t.player.var.update(qt_monthly=1)),
        ('changed flag', lambda t: t.player.var.update(qt_changed=1)),
        ('AI spent resources', lambda t: t.ai.stock.update(alloys=9)),
        ('player spent resources', lambda t: t.player.stock.update(food=19)),
        ('ineligible', lambda t: setattr(t, 'eligible', False)),
        ('rejected', lambda t: setattr(t, 'valid', False)),
        ('new score zero', lambda t: setattr(t, 'score', 0)),
    ):
        t = proposal(fx)
        change(t)
        reject(t, label)
    # Both users see the same initial inventory. A later commit must re-check
    # the changed stock, with no shared pending state or opinion attribution.
    ai = Country()
    ai.stock['alloys'] = D(15)
    a, b = proposal(fx, ai), proposal(fx, ai)
    untouched = b.player.state()
    a.call('qt_commit')
    assert ai.stock['alloys'] == 5 and b.player.state() == untouched
    reject(b, 'two players racing for last available stock')
    assert ai.opinion == {a.player: 24}
    assert a.trade_flags==[6] and not b.trade_flags
    print('OK: proposer-only vanilla flag after all debits and credits; no zero-value, cancelled or failed writes')
    print('OK: commit rechecks, stale and double clicks, no partial transfer, two players sharing an AI')


def months(fx):
    def sign(years=10):
        t=proposal(fx); v=t.player.var
        v.update(qt_mode=2,qt_monthly=1,qt_years=years,qt_g_trade=1,qt_g_food=0,qt_r_alloys=1,qt_sumg=1,qt_sumr=1)
        t.call('qt_copy_draft');t.call('qt_prepare');t.call('qt_commit')
        assert v['qt_success']==1 and v['qt_mc_left1']==years*12 and t.player.stock['trade']==2000
        return t
    for years in (10,20,30):
        t=sign(years);v=t.player.var
        v['qt_mode']=0  # disabling new contracts must not cancel existing ones
        for m in range(12*years+1):
            t.days=359+30*m
            t.targets={'root':t.player}
            t.call('qt_mc_tick')
            if m<years*12:t.call('qt_mc_tick')
            assert t.player.stock['trade']==2000-m and t.ai.stock['alloys']==2000-m
        assert 'qt_mc_count' not in v and v['qt_mc_end0']==1 and t.ai.opinion[t.player]==24
    t=proposal(fx); t.player.var.update(qt_monthly=1,qt_mode=2);t.player.cap['alloys']=2000
    t.call('qt_copy_draft'); t.call('qt_prepare');reject(t,'no space for installment')
    assert 'qt_mc_count' not in t.player.var
    for why in ('war','gone','stock','space'):
        t=sign(); t.days+=30
        if why=='war':t.war=True
        if why=='gone':t.countries=[t.player]
        if why=='stock':t.ai.stock['alloys']=0
        if why=='space':t.player.stock['alloys']=10000
        t.call('qt_mc_tick')
        assert t.player.stock['trade']==2000 and 'qt_mc_count' not in t.player.var
        assert t.player.var['qt_mc_end'+str({'stock':2,'space':3}.get(why,1))]==1
    t=sign();v=t.player.var
    for n,expected in [(29,1),(30,0)]:
        v['qt_r_alloys']=n;t.call('qt_contract_check');assert v['qt_contract_ok']==expected
    print('OK: 120/240/360 month schedules, duplicate pulse, expiry, war, loss, cash, capacity and combined reservations')


def audit(out):
    # Check all callers, including button effects, not just the settlement module.
    allowed={'add_resource':{'qt_payment_apply'},'add_opinion_modifier':{'qt_reward'},
             'qt_payment_apply':{'qt_commit','qt_mc_step'}, 'qt_reward':{'qt_commit'},
             'qt_contract_sign':{'qt_commit'}, 'qt_commit':{'quick_trade.2'},
             'qt_mc_step':{'qt_mc_tick'},'qt_mc_tick':{'quick_trade.31'}}
    seen=[]
    def walk(owner,body):
        for k,_,v in body:
            if k=='set_country_flag' and v=='has_negotiated_trade_deal':
                assert owner=='qt_commit'
                seen.append(v)
            if k in allowed:
                assert owner in allowed[k],(owner,k)
                seen.append(k)
            if isinstance(v,list):walk(owner,v)
    for folder in ('common/scripted_effects','common/button_effects','events'):
        for path in (out/folder).glob('*.txt'):
            for k,_,body in parse(path.read_text(encoding='utf-8-sig')):
                if k=='namespace':continue
                owner=dict((a,c) for a,_,c in body)['id'] if k=='country_event' else k
                if owner=='quick_trade.2':
                    for a,_,opt in body:
                        if a!='option':continue
                        name=fields(opt)['name']; before=seen.count('qt_commit')
                        walk(owner,opt)
                        assert seen.count('qt_commit')-before==int(name in ('qt_exchange','qt_donate','qt_sign'))
                    walk(owner,[item for item in body if item[0]!='option'])
                else:walk(owner,body)
    from monthly import SLOTS
    assert seen.count('qt_commit')==3
    assert seen.count('has_negotiated_trade_deal')==1
    assert seen.count('qt_payment_apply')==1+SLOTS
    assert seen.count('qt_contract_sign')==1
    assert (out/'common/on_actions/qt_monthly.txt').exists()
    print('OK: audited event, button, payment, opinion and monthly effect callers')


def main():
    if not __debug__:
        raise SystemExit('Run without -O: tests require assertions')
    from build import OUT as out
    path = out / 'common/scripted_effects/qt_settle.txt'
    audit(out)
    fx = fields(parse(path.read_text(encoding='utf-8-sig')))
    fx.update(fields(parse((out/'common/scripted_triggers/qt_offer.txt').read_text(encoding='utf-8'))))
    assert 'export_resource_maximum_to_variable' not in str(fx['qt_spot_check'])
    def messages(lang):
        raw=(out/f'localisation/{lang}/qt_l_{lang}.yml').read_text(encoding='utf-8-sig')
        assert raw.startswith('l_'+lang+':\n')
        return dict(re.findall(r'^ (\w+):0 "(.*)"$',raw,re.M))
    zh,en=messages('simp_chinese'),messages('english')
    assert zh.keys()==en.keys() and en['qt_title']=='Quick Trade'
    for key,text in en.items():
        assert not re.search('[\u3400-\u9fff]',text),key
        tokens=r'\[[^\]]+\]|\$[^$]+\$|£[^£]+£|§.|\\n'
        assert re.findall(tokens,text)==re.findall(tokens,zh[key]),key
    for lang,title in [('french','Commerce rapide'),('russian','Быстрая торговля'),('spanish','Comercio rápido')]:
        translated=messages(lang)
        assert translated.keys()==zh.keys() and translated['qt_title']==title
        for key,value in translated.items():
            assert re.findall(tokens,value)==re.findall(tokens,en[key]),(lang,key)
            assert not re.search('[一-鿿]',value),(lang,key)
    print('OK: five languages and identical runtime bindings:',len(en))
    payments(fx)
    rewards(fx)
    panel = fields(parse((path.parent / 'qt_panel.txt').read_text(encoding='utf-8-sig')))
    fx['qt_copy_draft'] = panel['qt_copy_draft']
    commits(fx)
    fx.update(fields(parse((path.parent/'qt_contracts.txt').read_text(encoding="utf-8"))))
    months(fx)
    edict=fields(fields(parse((out/'common/edicts/qt_settings.txt').read_text(encoding="utf-8")))['quick_trade_settings'])
    assert fields(edict['potential'])=={'is_ai':'no'} and fields(edict['ai_weight'])=={'weight':'0'}
    assert edict['length']=='-1' and 'on_disabled' not in edict
    assert zh['qt_opinion']=='$RELATIONS$' and '$opinion_trade_gift$' not in zh.values()
    assert zh['qt_mode1']=='单次支付' and zh['qt_mode2']=='§R单次支付与每月支付§!'
    assert fields(fields(edict['effect'])['country_event'])['id']=='quick_trade.4'
    events={dict((a,c) for a,_,c in v)['id']:v for k,_,v in parse((out/'events/qt_events.txt').read_text(encoding="utf-8")) if k=='country_event'}
    options=[fields(o) for k,_,o in events['quick_trade.4'] if k=='option']
    assert [o['name'] for o in options]==['qt_mode0','qt_mode1','qt_mode2']
    modes={o['name']:o['hidden_effect'] for o in options}
    assert [(fields(o)['name'],fields(o)['custom_tooltip']) for k,_,o in events['quick_trade.4'] if k=='option' and 'custom_tooltip' in fields(o)]==[('qt_mode2','qt_mode2_tip')]
    for mode in (None,0,1,2,99):
        for monthly in (0,1):
            t=proposal(fx);v=t.player.var;v.pop('qt_mode');v['qt_monthly']=monthly
            if mode in (0,1,2):t.run(modes['qt_mode'+str(mode)],t.player,None)
            elif mode is not None:v['qt_mode']=mode
            v['qt_changed']=0;t.call('qt_copy_draft');t.call('qt_prepare')
            allowed=mode==2 or (mode==1 and not monthly)
            assert v['qt_pending']==int(allowed),(mode,monthly)
            if allowed:
                t.run(modes['qt_mode0'],t.player,None)
            reject(t,'disabled or stale offer')
    print('OK: player-only edict, default read-only, three modes, stale and invalid mode guards')


if __name__ == '__main__':main()
