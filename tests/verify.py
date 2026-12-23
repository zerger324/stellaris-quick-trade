"""Offline contract checks, not an implementation of the Stellaris runtime."""
import re, operator, random
from decimal import Decimal as D, ROUND_DOWN
from build import OUT, RES, LIMIT, LEVELS, UIOD, VERSION, paths
LIVE = PROBE = True  # live roster and independent scroll list are now standard

def text(p):return (OUT/p).read_text(encoding='utf-8-sig')
def parse(s):
    t=iter(re.findall(r'"[^"\n]*"|[{}]|[<>=]+|[^\s{}=<>]+',re.sub(r'#.*','',s)))
    def read(sub=False):
        result=[]
        for k in t:
            if k=='}':assert sub;return result
            a,v=next(t),next(t);assert a in ('=','<','>','>=','<='),(k,a,v)
            result.append((k,a,read(True) if v=='{' else v))
        assert not sub;return result
    return read()

def fields(body):return {k:v for k,_,v in body}
offer_gate=fields(parse(text('common/scripted_triggers/qt_offer.txt')))['qt_offer_allowed']
fx={}
for p in (OUT/'common/scripted_effects').glob('*.txt'):fx.update(fields(parse(text(p))))
weights=fields(parse(text('common/script_values/qt_formula_values.txt')))
ui_values=fields(parse(text('common/script_values/qt_ui_values.txt')))
assert not weights.keys() & ui_values.keys()
weights.update(ui_values)
ops={'=':operator.eq,'>':operator.gt,'<':operator.lt,'>=':operator.ge,'<=':operator.le}
class Run:
    def __init__(self):
        self.p={};self.targets={};self.ai=[];self.root=self.p;self.trace=[];self.names={};self.contacts=[]
        self.run(fx['qt_first']);self.run(fx['qt_clear']);self.p.update(qt_monthly=0,qt_years=10)
    def val(self,x,c,prev):
        if x.startswith('prev.'):return prev[x[5:]]
        if x.startswith('qt_'):return c[x]
        if x.startswith('value:'):
            z=D(0)
            def calc(lst):
                nonlocal z
                for k,_,v in lst:
                    if k=='modifier':
                        if v[0][0]=='is_variable_set':
                            if v[0][2] in c:calc(v[1:])
                        elif c.get('unused',False):calc(v)
                    elif k.startswith('country_uses_'):continue
                    else:z={'base':lambda y:y,'multiply':lambda y:z*y,'divide':lambda y:z/y,'min':lambda y:max(z,y),'max':lambda y:min(z,y),'add':lambda y:z+y}[k](self.val(v,c,prev))
            calc(weights[x[6:]]);return z
        return D(x)
    def scope(self,k):return self.root if k=='root' else self.targets[k.split(':')[1]]
    def test(self,ls,c,prev,join=all):
        def item(k,v):
            if k=='qt_offer_allowed':return self.test(offer_gate,c,prev)==(v=='yes')
            if k=='exists' and v=='overlord':return 'overlord' in c
            if k=='overlord':return self.test(v,c['overlord'],c)
            if k in ('resource_expenses_compare','resource_revenue_compare'):
                d=fields(v);assert v[-1]==('value','>','0')
                return c.get('budget',{}).get((k,d['category'],d['resource']),0)>0
            if k=='qt_panel_open':return c.get('panel_open',False)==(v=='yes')
            if k=='opinion_level':
                assert c is self.p and fields(v)['who']=='event_target:qt_ai'
                return self.targets['qt_ai'].get('level','neutral')==fields(v)['level']
            if k=='has_country_flag':return c.get(v,False)
            if k=='is_variable_set':return v.replace('@prev','@'+str(id(prev))) in c
            if k=='check_variable':return ops[v[1][1]](c.get(v[0][2].replace('@prev','@'+str(id(prev))),0),self.val(v[1][2],c,prev))
            if k=='NOT':return not self.test(v,c,prev,any)
            if k=='exists':return v.split(':')[1] in self.targets or v.split(':')[1] in self.names
            if k=='is_same_value':return self.targets.get(v.split(':')[1],self.names.get(v.split(':')[1])) is c
            if k in ('AND','OR'):return self.test(v,c,prev,any if k=='OR' else all)
            if k=='has_ai_personality':return c.get('persona')==v
            if k=='can_buy_on_market':return v not in c.get('blocked_'+k,())
            if k in ('qt_eligible','qt_relations'):return True
            if k in ('is_wilderness_empire','is_nomadic'):return c.get(k,False)
            if k=='root' or k.startswith('event_target:'):return self.test(v,self.scope(k),c)
            raise KeyError(k)
        return join(item(k,v) for k,_,v in ls)
    def run(self,body,c=None,prev=None):
        if c is None:c=self.p
        for k,_,v in body:
            if k=='if':
                ok=self.test(v[0][2],c,prev)
                if ok:self.run(v[1:],c,prev)
            elif k=='else':
                if not ok:self.run(v,c,prev)
            elif k=='every_country':
                for a in self.ai:
                    if self.test(v[0][2],a,c):self.run(v[1:],a,c)
            elif k=='log':
                assert PROBE and re.fullmatch(r'"QUICK_TRADE_VIEW [a-z_]+"',v)
                self.trace.append(v.split()[1].strip('"'))
            elif k=='country_event' and PROBE:
                assert c is self.p and fields(v)['id']=='quick_trade.2'
                self.contacts.append(self.scope(fields(fields(v)['scopes'])['from']))
            elif k=='set_country_flag':assert v=='qt_card_open';c[v]=True
            elif k=='save_event_target_as':self.targets[v]=c
            elif k=='save_global_event_target_as':
                assert PROBE
                if v.startswith('quick_trade_owner'):assert c is self.p and v not in self.names
                else:assert prev is self.p and self.names['quick_trade_owner'+v.split('_b')[1].split('_')[0]] is self.p
                self.names[v]=c
            elif k.startswith('event_target:') or k=='root':self.run(v,self.scope(k),c)
            elif k=='clear_variable':c.pop(v,None)
            elif k in ('round_variable','floor_variable'):c[v]=D(int(c[v]))
            elif k.startswith('export_'):
                d=fields(v);name=d['variable'];r=d.get('resource') or fields(d.get('parameters',[])).get('resource');kind=k.split('_')[2]
                if k=='export_modifier_to_variable':c[name]=D(0)
                elif k=='export_trigger_value_to_variable':
                    if d['trigger'] in ('opinion','their_opinion'):
                        assert c is self.p and fields(d['parameters'])=={'who':'event_target:qt_ai'}
                        c[name]=D(self.targets['qt_ai'].get(d['trigger'],0))
                    elif d['trigger']=='resource_revenue_compare':c[name]=D(c.get('rev_'+r,0))
                    else:
                        args=fields(d['parameters']); qty=self.val(args['amount'],c,prev)
                        c[name]=qty*D(c.get(args['trade_type']+'_'+r,1)) + (1 if qty>1 else 0)
                else:c[name]=D(c.get(kind+'_'+r,{'stockpile':2000,'maximum':10000,'income':100}[kind]))
            elif k.endswith('_variable'):
                d=fields(v);name=d['which'].replace('@prev','@'+str(id(prev)));n=self.val(d['value'],c,prev);old=c.get(name,0)
                value={'set':lambda:n,'multiply':lambda:old*n,'divide':lambda:old/n,'change':lambda:old+n,'subtract':lambda:old-n}[k.split('_')[0]]()
                c[name]=D(value).quantize(D('0.00001'),rounding=ROUND_DOWN)
            elif k in fx:self.run(fx[k],c,prev)
            else:raise KeyError(k)
    def scan(self,ai,**kw):
        self.p.update(kw);self.ai=ai;self.run(fx['qt_scan']);assert all(not any(k.startswith('qt_') for k in a) for a in ai);return self.p

def check_restrictions():
    for monthly in (0,1):
        for resource in ('energy','minerals'):
            for seller in ('g','r'):
                for nomad in ('g','r'):
                    r=Run();a={'rev_'+resource:100,'rev_alloys':100}
                    (r.p if nomad=='g' else a)['is_nomadic']=True
                    q=r.scan([a],qt_monthly=monthly,**{'qt_'+seller+'_'+resource:1,
                        'qt_'+('r' if seller=='g' else 'g')+'_alloys':1})
                    assert q['qt_count']==int(seller!=nomad)
                    assert q['qt_error']==(2 if seller==nomad=='g' else 0)
        for group in (('energy','minerals','food'),('consumer_goods','alloys'),('rare_crystals','volatile_motes','exotic_gases')):
            for flow in (('resource_expenses_compare','subject_tax'),('resource_revenue_compare','overlord_subsidy')):
                for player_subject in (False,True):
                    for side in ('g','r'):
                        for resource in group:
                            r=Run();a={'rev_'+resource:100};other={'rev_'+resource:100}
                            subject,lord=(r.p,a) if player_subject else (a,r.p)
                            subject['overlord']=lord;key=(*flow,group[0]);subject['budget']={key:1}
                            draft={'qt_g_trade':100,'qt_'+side+'_'+resource:1,'qt_monthly':monthly}
                            q=r.scan([a,other],**draft)
                            assert q['qt_count']==1 and r.targets['qt_row1'] is other
                            assert r.scan([a],qt_monthly=monthly,**{'qt_'+side+'_'+resource:0})['qt_count']==1
                            subject['budget'][key]=0
                            assert r.scan([a],**draft)['qt_count']==1
    print('OK: directional nomad offers, bilateral tax and subsidy groups, zero and unrelated partners')

check_restrictions()

def check_ui_values():
    r=Run();foreign={'id':'diplomacy_target'}
    expected={f'qt_text_{s}_{res}' for res in RES for s in 'gr'}
    expected.update('qt_text_'+key for key in ('sell','buy','net'))
    expected.update(f'qt_text_{field}{n}' for n in range(1,LIMIT+1) for field in ('score','bilateral'))
    assert ui_values.keys()==expected
    for value in expected:
        key=value.replace('qt_text_','qt_',1)
        assert r.val('value:'+value,foreign,None)==0
        for amount in (-55,0,123):
            assert r.val('value:'+value,{key:amount},None)==amount
    assert foreign=={'id':'diplomacy_target'}
    print('OK:',len(expected),'labels tolerate missing foreign-scope variables and preserve signed values')
check_ui_values()
def quote(a=None,**q):return Run().scan([a or {}],**dict({'qt_g_trade':120,'qt_r_alloys':8},**q))
assert quote({'stockpile_alloys':507})['qt_count']==0
assert quote({'stockpile_alloys':508})['qt_count']==1
assert quote({'stockpile_trade':8001})['qt_gets']==0
assert quote({'stockpile_trade':7994})['qt_cap']==1
assert quote({'stockpile_trade':7880})['qt_cap']==0
assert quote({'persona':'honorbound_warriors'})['qt_will']==D('.7')
assert quote({'unused':True},qt_g_food=1,qt_g_consumer_goods=1)['qt_wg_food']==D('1.01')
assert quote({'unused':True},qt_g_consumer_goods=1)['qt_wg_consumer_goods']==D('1.05')
for year in (10,20,30):
    q=quote({'rev_alloys':100,'income_alloys':40,'stockpile_trade':9999},qt_r_alloys=30,qt_g_trade=1,qt_monthly=1,qt_years=year)
    assert q['qt_count']==1 and q['qt_gets']==year and q['qt_gives']==int(30*.75*year)
for rev,net in [(99,50),(100,39)]:assert quote({'rev_alloys':rev,'income_alloys':net},qt_r_alloys=30,qt_monthly=1)['qt_count']==0
assert quote(qt_g_trade=0,qt_g_exotic_gases=2,qt_g_rare_crystals=2,qt_g_volatile_motes=2)['qt_gets']==1
assert quote(qt_g_trade=6000)['qt_error']==1
assert quote(qt_g_trade=2000,qt_g_exotic_gases=2000,qt_g_rare_crystals=2000)['qt_score']==1000
assert quote(qt_g_trade=24)['qt_gift']==0
assert quote(qt_g_trade=25)['qt_gift']==1
assert quote(qt_g_trade=1200)['qt_gift']==100
assert quote(qt_g_trade=0)['qt_count']==0
def check_edit_sequence():
    ai=[{'id':'wild','is_wilderness_empire':True}, {'id':'ordinary'},
        {'id':'low','stockpile_food':599}, {'id':'partial','stockpile_food':1499}]
    original=[dict(x) for x in ai]
    viewer=Run()
    def rows(**changes):
        q=viewer.scan(ai,**changes)
        return [(viewer.targets[f'qt_row{i}']['id'],q[f'qt_ordinal{i}'],q[f'qt_score{i}'])
                for i in range(1,int(q['qt_count'])+1)]
    give={f'qt_g_{r}':100 for r in ('exotic_gases','volatile_motes','rare_crystals')}
    assert rows(qt_r_food=100)==[]
    both=rows(**give)
    assert [r[0] for r in both]==['wild','ordinary','partial']
    assert [r[:2] for r in rows(qt_g_consumer_goods=1)]==[('ordinary',2),('partial',4)]
    assert rows(qt_g_consumer_goods=0)==both
    assert [r[0] for r in rows(qt_r_food=1000)]==['wild','ordinary']
    assert all(viewer.p[k]==v for k,v in give.items())
    assert len(rows(qt_r_food=0))==4 and viewer.p['qt_gives1']==0
    assert rows(qt_r_food=100)==both
    viewer.run(fx['qt_clear']);assert rows()==[]
    assert len(rows(**give))==4 and rows(qt_r_food=100)==both
    assert ai==original
check_edit_sequence()
print('OK: gift ↔ exchange, both input orders, full delivery and stable candidate identities')
assert quote(qt_g_trade=0,qt_g_food=100,qt_g_volatile_motes=100,qt_g_exotic_gases=100,qt_r_alloys=0,qt_r_food=1000)['qt_count']==1
# Populate every weight and check the adjacent cutoff values for equal scores.
r=Run();a=[{'rev_trade':i%11*10,'id':i,'level':LEVELS[i%5],'opinion':i*3,'their_opinion':-i-40} for i in range(77)];random.Random(4).shuffle(a);order=[]
for page in range(20):
    q=r.scan(a,qt_g_trade=600,qt_r_alloys=100)
    for j in range(1,min(int(q['qt_count']),LIMIT)+1):
        peer=r.targets[f'qt_row{j}']
        assert q[f'qt_relation{j}']==LEVELS.index(peer['level'])
        assert q[f'qt_bilateral{j}']==peer['id']*2-40
        order.append((peer['id'],q['qt_score'+str(j)]))
    if q['qt_count']<=LIMIT:break
    q.update(qt_last=q[f'qt_ordinal{LIMIT}'],qt_after=q[f'qt_score{LIMIT}'])
assert len(order)==len(a) and len(set(k for k,v in order))==len(a)
assert order==sorted(order,key=lambda v:(-v[1],next(j for j,i in enumerate(a) if i['id']==v[0])))
assert len({v for k,v in order})>5
p=quote(**{'qt_g_'+k:100 for k in RES});assert all(1<=p['qt_wg_'+k]<=2 for k in RES)
for path in OUT.rglob('*'):
    if not path.is_file():continue
    if path.suffix=='.dds':
        raw=path.read_bytes();height=26 if re.fullmatch(r'(add|sub)10{0,3}',path.stem) else 32
        assert raw[:4]==b'DDS ' and int.from_bytes(raw[12:16],'little')==height and len(raw)==128+32*height*4;continue
    if path.name=='thumbnail.png':
        raw=path.read_bytes()
        assert raw[:8]==b'\x89PNG\r\n\x1a\n' and raw[16:24]==(512).to_bytes(4,'big')*2
        continue
    if path.suffix in ('.txt','.gui','.gfx'):assert path.read_bytes().startswith(b'# Quick Trade | '),path
    s=text(path)
    if path.suffix=='.yml':assert path.read_bytes().startswith(b'\xef\xbb\xbf');continue
    z=re.sub(r'"[^"\n]*"|#.*','',s);assert z.count('{')==z.count('}'),path
    if PROBE and path.name=='qt_panel.txt':
        s=re.sub(r'save_global_event_target_as = quick_trade_(owner\d+|b\d+_n\d+)\b','',s)
    if path.name in ('qt_settle.txt','qt_contracts.txt'):continue  # audited by settlement_tests
    s=s.replace('set_country_flag = qt_card_open','')
    assert not re.search(r'\b(add_resource|add_opinion_modifier|set_country_flag|save_global_event_target_as|random_country)\s*=',s)
e=text('events/qt_events.txt');g=text('interface/qt_window.gui');loc=text('localisation/simp_chinese/qt_l_simp_chinese.yml')
events={fields(v)['id']:v for k,_,v in parse(e) if k=='country_event'}
assert set(events)=={'quick_trade.'+str(i) for i in (1,2,3,4,30,31,32,33)}
def check_preview_only():
    # Audit every generated action, even if no simulated quote selected it.
    blocks=set('effect immediate hidden_effect if else every_country root from option'.split())
    metadata=set('limit trigger potential allow name title desc diplomatic custom_gui custom_gui_option custom_tooltip is_triggered_only'.split())
    setters=set('set_variable change_variable subtract_variable multiply_variable divide_variable'.split())
    exports=set('export_resource_stockpile_to_variable export_resource_maximum_to_variable export_resource_income_to_variable export_trigger_value_to_variable export_modifier_to_variable'.split())
    def owned(v):return isinstance(v,str) and re.fullmatch(r'qt_\w+',v)
    def audit(seq):
        for k,_,v in seq:
            if k in metadata:continue
            if k in blocks or k.startswith('event_target:qt_'):audit(v)
            elif k=='set_country_flag':assert v=='qt_card_open'
            elif k in setters:assert owned(fields(v)['which']) or (PROBE and fields(v)['which']=='qt_slot@prev'),v
            elif k in exports:assert owned(fields(v)['variable']),v
            elif k in ('clear_variable','floor_variable','round_variable','save_event_target_as'):assert owned(v),v
            elif k=='save_global_event_target_as':assert PROBE and re.fullmatch(r'quick_trade_(owner\d+|b\d+_n\d+)',v),v
            elif PROBE and k=='picture_event_data':assert fields(v)=={'portrait':'from','room':'from.ruler'}
            elif PROBE and k=='every_system_within_border':audit(v)
            elif PROBE and k=='move_camera_to':
                assert fields(v) in ({'target':'event_target:qt_visible_system','galaxy':'yes','instant':'yes'}, {'target':'from.capital_scope','galaxy':'no','instant':'yes'})
            elif PROBE and k=='country_event' and fields(v).get('id')=='quick_trade.2':
                assert set(fields(v))=={'id','scopes'} and fields(fields(v)['scopes'])=={'from':'event_target:qt_contact'}
            elif k=='country_event':
                assert fields(v).get('id') in ('quick_trade.1','quick_trade.30') and set(fields(v))<={'id','scopes'},v
            elif k in fx:assert k.startswith('qt_') and v=='yes',k
            elif k=='log' and PROBE:assert v.startswith('"QUICK_TRADE_VIEW ')
            else:raise AssertionError(('not a preview action',k))
    for folder in ('common/button_effects','common/scripted_effects','events'):
        for path in (OUT/folder).glob('*.txt'):
            if path.name in ('qt_settle.txt','qt_contracts.txt'):continue
            for key,_,body in parse(text(path)):
                if folder!='events':
                    assert owned(key),key
                    audit(body)
                elif key=='namespace':assert body=='quick_trade'
                else:
                    assert key=='country_event' and fields(body)['id'] in events
                    if fields(body)['id'] in ('quick_trade.1','quick_trade.2'):audit([item for item in body if item[0]!='id'])
    for bad in ('add_resource = { alloys = -1 }','add_opinion_modifier = { who = root }',
                'country_event = { id = other.1 }','set_variable = { which = external value = 1 }'):
        try:audit(parse('hidden_effect = { from = { '+bad+' } }'))
        except AssertionError:continue
        raise AssertionError(('unsafe effect accepted',bad))
check_preview_only()
print('OK: preview and navigation audit; forbidden action fixtures rejected')
parse(e);assert set(re.findall(r'custom_gui(?:_option)? = "(\w+)"',e))<=set(re.findall(r'name = "(\w+)"',g))
assert set(re.findall(r'(?:name|custom_tooltip|title|desc) = (qt_\w+)',e)) <= set(re.findall(r' (qt_\w+):',loc))
assert not re.search(r'qt_f_(?:ai_rev|stock|balance|max)',loc)
print('OK: generated effects, fixed-point model, boundaries, 12 resources, 77-country stable pagination, localisation, GUI references, read-only scans')
left,right=Run(),Run();shared=[{'rev_trade':25,'rev_alloys':10}];left.scan(shared,qt_g_trade=200,qt_r_alloys=20);before=dict(left.p);right.scan(shared,qt_g_food=50,qt_r_minerals=5);assert left.p==before and left.p['qt_g_trade']!=right.p['qt_g_trade'];assert shared==[{'rev_trade':25,'rev_alloys':10}]
assert quote(qt_r_alloys=1500,qt_r_sr_dark_matter=1500,qt_r_sr_zro=1500,qt_r_sr_living_metal=1500)['qt_score']==-1000
assert 'market_resource_price' not in text('common/scripted_effects/qt_formula_effects.txt')
for n in (0,1,5,6,10,11):
    s=Run();q=s.scan([{'id':i} for i in range(n)],qt_g_trade=500,qt_r_alloys=1);assert q['qt_count']==n
print('OK: independent viewer state, saturation vs hard rejection, market separation, ties')
for qty,gain in [(1,0),(7,0),(13,1),(120,18),(700,100)]:
    row=quote(qt_g_trade=qty,qt_r_alloys=0)
    assert row['qt_count']==1 and row['qt_gift1']==gain and row['qt_gives1']==0
assert quote({'stockpile_trade':8000},qt_r_alloys=0)['qt_gift1']==0
assert quote(qt_g_trade=0,qt_r_alloys=0)['qt_count']==0
assert quote(qt_r_alloys=0,qt_monthly=1,qt_years=10,qt_g_trade=2)['qt_gift1']==19
for yrs in (10,20,30):
    row=quote({'rev_alloys':100,'rev_sr_zro':20},qt_g_food=5,qt_g_minerals=2,qt_r_sr_zro=2,qt_monthly=1,qt_years=yrs,
              blocked_can_buy_on_market={'minerals','sr_zro'},
              market_sell_food=3,market_buy_alloys=5)
    assert (row['qt_sell'],row['qt_buy'],row['qt_net'])==(135,40,95)
    assert row['qt_na_g_minerals']==row['qt_na_r_sr_zro']==1 and row['qt_count']==1
assert quote(qt_g_trade=1,market_buy_alloys=5)['qt_net']==-40
assert 'is_on_market' not in str(fx['qt_market'])
assert '无市价' in loc and 'No price' in text('localisation/english/qt_l_english.yml')
# Change only the player's market, keeping the same draft and partner. The
# simulated whole-order quote includes a one-unit adjustment, unlike monthly.
session=Run();peer={'market_sell_alloys':99,'market_buy_food':99}
q=session.scan([peer],qt_g_alloys=1000,market_sell_alloys=2)
assert q['qt_sell']==2001 and not q['qt_na_g_alloys'] and q['qt_count']==1
q=session.scan([peer],qt_r_food=10,market_buy_food=3,blocked_can_buy_on_market={'food'})
assert q['qt_na_r_food'] and q['qt_buy']==0 and q['qt_sell']==2001
old_score=q['qt_score1']
q=session.scan([peer],market_sell_alloys=3,market_buy_food=4,blocked_can_buy_on_market=set())
assert (q['qt_sell'],q['qt_buy'],q['qt_net'])==(3001,41,2960)
assert not q['qt_na_r_food'] and q['qt_score1']==old_score
q=session.scan([peer],qt_monthly=1,qt_years=20)
assert (q['qt_sell'],q['qt_buy'])==(3000,40)
q=session.scan([peer],market_sell_alloys=0)
assert q['qt_na_g_alloys'] and q['qt_sell']==0 and q['qt_buy']==40
print('OK: domestic 1000 alloys, current-country market transition, unavailable prices and monthly quotes')
assert not re.search('性格|仓储|稀释|意愿|已排除|上限|名义增量|波动|计入|系数|权重|衰减',loc)
assert ('x = 1228 y = 49' if PROBE else 'x = 1228 y = 324') in g and 'standardlistbox_slider' in g
assert re.search(r'name = "alien_message"[^\n]*scrollbartype = "standardtext_slider"',g)
assert not re.search(r'\bbase\s*=\s*value:',text('common/script_values/qt_formula_values.txt'))
assert {k for k in fx if not k.startswith(('qt_mc_','qt_contract_'))} - {'qt_prepare','qt_commit','qt_validate','qt_payment_check','qt_spot_check','qt_payment_apply','qt_release','qt_reward'}=={'qt_evaluate','qt_market','qt_scan','qt_init','qt_clear','qt_first','qt_insert'} | ({'qt_roster','qt_edit'} if LIVE else set()) | ({'qt_requote','qt_copy_draft'} if PROBE else set())
assert text('common/scripted_effects/qt_formula_effects.txt').splitlines()[1]=='qt_evaluate = {'
meta=text('descriptor.mod');market=text('interface/market_view.gui')
assert (OUT/'thumbnail.png').read_bytes()==(paths.ROOT/'assets/thumbnail.png').read_bytes()
assert meta.splitlines()[0]=='name="Quick Trade | 快速交易'+(' (UI Overhaul Dynamic)' if UIOD else '')+'"'
assert f'version="{VERSION}"' in meta and 'picture="thumbnail.png"' in meta and (OUT/'thumbnail.png').is_file()
assert ('dependencies=' in meta)==UIOD and ('UI Overhaul Dynamic' in meta)==UIOD
assert market.count('"qt_tab"')==market.count('effect = "qt_open"')==1
assert ('x = 310 y = 0' if UIOD else 'x= 238 y = @tabheight') in market.split('"qt_tab"')[1].split('buttonText')[0]
for s in ('性格','稀释','权重','已排除','信号传输接入'):assert s not in loc
assert 'name = "qt_heading" text = "qt_heading"' in g
assert 'name = "heading" position = { x = -2000' in g
assert 'diplomacy_event_view.gui' not in (paths.ROOT/'src/build.py').read_text(encoding="utf-8")
print('OK: script file headers, only named top-level effects, gift, market, UI text')
options=[v for k,_,v in events['quick_trade.1'] if k=='option']
assert len(options)==(4 if PROBE else LIMIT+4)
assert all('qt_ui_' not in str(o) for o in options)
heights={k:int(h) for k,h in re.findall(r'name = "(qt_gui_\w+)" position = [^\n]*?height = (\d+)',g)}
s=Run()
for n,give,ask in [(11,100,0),(10,100,9),(1,1,0),(2,0,10),(0,0,0),(41,200,0)]:
    s.scan([{} for _ in range(n)],qt_g_trade=give,qt_r_alloys=ask)
    active=[fields(o) for o in options if s.test(fields(o).get('trigger',[]),s.p,None)]
    keys=[o['name'] for o in active]
    assert sum(k.startswith('qt_row') for k in keys)==(min(n,LIMIT) if give and not PROBE else 0)
    if n==10:
        used=sum(heights[o['custom_gui'].strip('"')] for o in active)
        viewport=int(re.search(r'name = "option_list".*?size = \{ x = \d+ y = (\d+)',g)[1])
        if PROBE:assert used<=viewport and 'qt_refresh' in keys
        else:assert 20 <= viewport-used < heights['qt_gui_row1'], (used,viewport)
    if n==1:assert s.p['qt_gift1']==0
    if n==41:assert 'qt_next' in keys
if PROBE:
    assert 'verticalScrollbar = "right_vertical_slider_s"' in g and 'smooth_scrolling = yes' in g
    assert 'x = 26 y = 807' in g and 'width = 1228 height = 270' in g
    assert all(fields(o)['name'] in ('qt_close','qt_refresh','qt_next','qt_first') for o in options)
    print('OK: independent ten-row scroll area and fixed native footer')
else:print('OK: one native option per country, ten initial rows + refresh')
def rectangles(gui):
    for line in gui.splitlines():
        if 'effectButtonType' not in line:continue
        numbers=list(map(int,re.findall(r'\b[xy] = (-?\d+)',line)))
        name=re.search(r'name = "(\w+)"',line)[1]
        yield name,tuple(numbers)
fixed=g.split('name = "EVENT_DIPLO"')[0].split('name = "qt_results_scroll"')[0]
rects=dict(rectangles(fixed));buttons=fields(parse(text('common/button_effects/qt_open.txt')))
for name,btn in buttons.items():
    effects=fields(fields(btn)['effect'])
    if PROBE and name.endswith('label'):
        assert set(effects)=={'custom_tooltip','hidden_effect'},name
    else:assert not effects or set(effects) in ({'hidden_effect'},{'hidden_effect','custom_tooltip'}),name
def visible_buttons(user,group,choices):
    return [(i,on) for i in range(choices) for on in (0,1)
            if user.test(fields(buttons[f'qt_ui_{group}{i}_{on}'])['potential'],user.p,None)]
for current in range(4):
    user=Run();user.p.update(qt_monthly=int(current>0),qt_years=max(1,current)*10)
    assert visible_buttons(user,'period',4)==[(i,int(i==current)) for i in range(4)]
    for destination in range(4):
        user.p.update(qt_monthly=int(current>0),qt_years=max(1,current)*10)
        target=buttons[f'qt_ui_period{destination}_{int(destination==current)}']
        user.run(fields(fields(fields(target)['effect'])['hidden_effect'])['from'])
        assert visible_buttons(user,'period',4)==[(i,int(i==destination)) for i in range(4)]
assert not any('qt_step' in text(p) for p in ['common/button_effects/qt_open.txt','common/scripted_effects/qt_panel.txt'])
assert 'qt_stride' not in g and 'qt_ui_step' not in g
print('OK: 16 period transitions, no global step')
for k,box in rectangles(g):
    assert k in buttons and k+':0' in loc,k
    x,y,w,h=box
    if PROBE and k.startswith('qt_ui_row'):
        idx=int(re.match(r'qt_ui_row(\d+)',k)[1])-1
        assert 27*idx<=y and y+h<=27*(idx+1) and x+w<=1204
        if k.endswith('label'):assert x==0 and y==27*idx and w==1204
        continue
    assert x>=0 and y>=0 and x+w<=1280 and y+h<=876,(k,box)
    if PROBE and k in ('qt_ui_more','qt_ui_home'):assert x>=680 and 807<=y and y+h<=856
    elif k.startswith('qt_ui_notice'):assert 562<=y and y+h<=852
    elif k in rects:assert y+h<=533,(k,box)
    else:assert x+w<=1204 and y+h<=heights['qt_gui_row1'],(k,box)
for side in 'gr':
    for r in RES:
        for action in ('v0','v1'):
            k=f'qt_ui_{side}_{r}_{action}';assert k in rects
            assert (rects[k][0]<640)==(side=='g')
        base=f'qt_ui_{side}_{r}_';vx,vy,vw,_=rects[base+'v0']
        label_x=33+(628 if side=='r' else 0)
        assert f'name = "qt_res_{side}_{r}" text = "qt_res_{side}_{r}" position = {{ x = {label_x} y = {vy+3} }} font = "cg_16b" maxWidth = 202' in g
        assert label_x+202+7==rects[base+'sub1000'][0]
        for sign,mark,direction in [('add','+',1),('sub','−',-1)]:
            for level,amount in enumerate((1,10,100,1000)):
                icon=sign+str(amount);name=base+icon
                assert rects[name]==((vx+vw if direction>0 else vx-32)+direction*34*level,vy,32,26)
                effect=fields(fields(buttons[name])['effect'])
                assert effect['custom_tooltip']=='qt_delta_'+icon and f'qt_delta_{icon}:0 "{mark}{amount}"' in loc
                act=fields(effect['hidden_effect'])['from'];user=Run();key=f'qt_{side}_{r}'
                user.p[key]=1500;user.run(act)
                assert user.p[key]==1500+direction*amount and user.p['qt_dirty']==1
                assert sum(user.p[f'qt_{s}_{res}'] for s in 'gr' for res in RES)==user.p[key]
                if direction<0:
                    user.p[key]=amount-1;user.run(act);assert user.p[key]==0
for name,box in rects.items():
    if name.endswith('_v1') or name.endswith('_1') or 'notice' in name:continue
    x,y,w,h=box
    for other,(a,b,c,d) in rects.items():
        if other<=name or other.endswith('_v1') or other.endswith('_1') or 'notice' in other:continue
        assert x+w<=a or a+c<=x or y+h<=b or b+d<=y,(name,other)
sprites=text('interface/qt_skin.gfx')
assert set(re.findall('GFX_qt_\\w+',g))<=set(re.findall('GFX_qt_\\w+',sprites))
for path in re.findall('textureFile = "([^"]+)"',sprites,re.I):assert (OUT/path).is_file()
def check_arrow_art():
    # Check the emitted GUI -> sprite -> pixel chain, not just button names.
    textures=dict(re.findall(r'name = "GFX_qt_(\w+)" texturefile = "([^"]+)"',sprites,re.I))
    bindings=re.findall(r'effectButtonType = \{ name = "(qt_ui_[gr]_\w+_((?:sub|add)10{0,3}))"[^\n]*?quadTextureSprite = "GFX_qt_(\w+)"[^\n]*?effect = "(\w+)"',fixed)
    assert len(bindings)==len(RES)*2*8
    for name,icon,sprite,action in bindings:
        assert name==action and icon==sprite,(name,sprite,action)
    for order in range(4):
        for sign in ('add','sub'):
            icon=sign+str(10**order);raw=(OUT/textures[icon]).read_bytes()
            assert int.from_bytes(raw[16:20],'little')==32 and set(raw[131::4])=={255}
            def strokes(y):
                # Bright pixels are the ink. Read left-to-right for both signs.
                row=raw[128+y*128:128+(y+1)*128]
                bits=''.join('1' if x>150 else '0' for x in row[2::4])
                return [m.start() for m in re.finditer('1+',bits)]
            center,outer=strokes(12),strokes(7)
            if not order:
                assert len(center)==1 and len(outer)==int(sign=='add'),icon
            else:
                assert len(center)==len(outer)==order,icon
                assert all((mid-edge)*(1 if sign=='add' else -1)>0 for mid,edge in zip(center,outer)),icon
check_arrow_art()
print('OK: 24 independent resource cells, 192 arrow actions, tooltips, zero clamp, layout and skin')
def navigate(v):
    action=next(fields(o)['hidden_effect'] for o in options if fields(o)['name']=='qt_next')
    assert action[-1][0]=='country_event'
    v.run(action[:-1])
    if LIVE:v.run(fx['qt_roster'])
    v.run(fx['qt_scan'])
many=[{'id':i,'rev_trade':10*i} for i in range(LIMIT+3)]
v=Run();v.scan(many,qt_g_trade=600,qt_dirty=0);navigate(v)
assert v.p['qt_page']==2 and v.p['qt_count']==3
v.p.update(qt_dirty=1,qt_count=LIMIT+3);navigate(v)
assert v.p['qt_page']==1 and v.p['qt_count']==LIMIT+3
for n in range(1,LIMIT+1):
    if PROBE:
        label=fields(buttons[f'qt_ui_row{n}label']);tip_gate=label['potential']
        assert fields(label['effect'])['custom_tooltip']==f'qt_tip{n}'
        pending=fields(buttons[f'qt_ui_row{n}pending'])
        assert not pending['effect']
        for dirty,slots,give,visible in [(1,n,1,True),(0,n,1,False),(1,n-1,1,False),(1,n,0,False)]:
            v.p.update(qt_dirty=dirty,qt_snapshot_size=slots,qt_sumg=give)
            assert v.test(pending['potential'],v.p,None)==visible
    else:
        tip=fields(next(o for o in options if fields(o)['name']==f'qt_row{n}'))['if']
        assert fields(tip)['custom_tooltip']==f'qt_tip{n}'
        tip_gate=fields(tip)['limit']
    for dirty,count in [(0,n),(0,n-1),(1,n)]:
        v.p.update(qt_dirty=dirty,qt_count=count)
        assert v.test(tip_gate,v.p,None)==(not dirty and count>=n)
        for suffix in ('s0','s1','zero',*LEVELS):
            gate=fields(buttons[f'qt_ui_row{n}{suffix}'])['potential']
            if dirty or count<n:assert not v.test(gate,v.p,None)
print('OK: invalidated pagination cursor, stale score and tooltip guards')
if LIVE:
    def click(v,key):
        if key.endswith('_add'):key+='100'
        v.run(fields(fields(fields(buttons['qt_ui_'+key])['effect'])['hidden_effect'])['from'])
    def opened(ai):
        v=Run();v.ai=ai;v.run(fx['qt_roster']);v.run(fx['qt_scan']);return v
    ai=[{'id':'a','rev_trade':200},{'id':'b','rev_food':200},{'id':'c','stockpile_food':599}]
    v=opened(ai);w=opened(ai)
    if PROBE:
        assert 'event_target:qt_row' not in loc and 'event_target:qt_ref' not in loc
        assert 'background = { name = "background" quadTextureSprite = "GFX_qt_blank" }' in g.split('name = "qt_results_scroll"')[1]
        w.names=v.names;w.ai=list(reversed(ai));w.run(fx['qt_roster'])
        assert w.names['quick_trade_b2_n1'] is ai[-1] and v.names['quick_trade_b1_n1'] is ai[0]
        w.ai=ai;w.run(fx['qt_roster']);w.trace=['opened']
    bindings={fields(x)['name']:x for _,_,x in parse(text('common/scripted_loc/qt_ui_loc.txt'))}
    for n in range(1,LIMIT+1):
        sign=fields(bindings[f'QtRelOpen{n}']);rule=fields(sign['text'])
        for ours,theirs,expected in [(65,-25,'（+40）'),(-55,35,'（-20）'),(17,-17,'（0）'),(328,447,'（+775）')]:
            case=Run();case.scan([{'opinion':ours,'their_opinion':theirs}],qt_g_trade=100)
            case.p[f'qt_bilateral{n}']=case.p['qt_bilateral1']
            token=rule['localization_key'] if case.test(rule['trigger'],case.p,None) else sign['default']
            opening=re.search(r' '+token+r':0 "([^"]+)"',loc)[1]
            assert opening+str(int(case.val(f'value:qt_text_bilateral{n}',case.p,None)))+'）'==expected
        for level in LEVELS:
            assert f'qt_ui_row{n}{level}:0 "$OPINION_{level.upper()}$[QtRelOpen{n}][QtValue_bilateral{n}]）"' in loc
    print('OK: bilateral opinion totals, signs, five levels and all 40 row bindings')
    def identities(v):
        assert v.p['qt_live']==1 and v.p['qt_dirty']==0
        names=[]
        for n in range(1,int(v.p['qt_count'])+1):
            name=next(fields(x)['localization_key'] for k,_,x in bindings[f'QtLiveName{n}'] if k=='text' and v.test(fields(x).get('trigger',[]),v.p,None))
            ref=name.replace('qt_ref_name','qt_ref');assert v.targets[ref] is v.targets[f'qt_row{n}']
            if PROBE:
                bank=re.search(r' '+name+r':0 "\[(QtEmpire\d+)\]"',loc)[1]
                target=next(fields(x)['localization_key'] for k,_,x in bindings[bank] if k=='text' and v.test(fields(x)['trigger'],v.p,None))
                assert f' {target}:0 "[event_target:{target}.GetName]"' in loc and v.names[target] is v.targets[ref]
            names.append(v.targets[ref]['id'])
        return names
    click(v,'g_trade_add');assert identities(v)==['b','c','a']
    click(w,'g_food_add');assert identities(w)==['a','c','b'] and identities(v)==['b','c','a']
    click(v,'r_food_add');assert identities(v)==['b','a']
    click(v,'clear');assert identities(v)==[]
    v.ai=list(reversed(ai));click(v,'g_trade_add');assert v.p['qt_dirty']==1 and not v.p['qt_live']
    window=w.targets;w.targets={};click(w,'g_trade_add')
    if PROBE:
        assert w.trace==['opened','rescan','rebind','rescan'] and v.trace[-1]=='roster_changed'
        assert sorted(identities(w))==['a','b','c']
        for n in range(1,4):assert window[f'qt_ref{n}'] is w.targets[f'qt_ref{n}']
        w.ai=[ai[0],{'id':'d'},ai[2]];w.run(fx['qt_roster']);w.targets={};w.ai=ai
        click(w,'g_trade_add');assert w.p['qt_dirty']==1 and w.trace[-1]=='roster_changed'
        w.targets={};w.p.pop('qt_epoch');click(w,'g_trade_add');assert w.trace[-1]=='fallback_chain'
        # Exercise the exact arrow sequence from the UI report, with a fresh
        # button chain on every click and the original window chain retained.
        sellers=[{'id':i,'stockpile_consumer_goods':stock,'rev_consumer_goods':100*i}
                 for i,stock in enumerate((10499,10500,11499,11500,18000))]
        trial=opened(sellers);view=trial.targets
        def compare_edit(key,quantity,eligible):
            trial.targets={};click(trial,key)
            assert trial.trace[-2:]==['rebind','rescan']
            assert trial.p['qt_g_volatile_motes']==1000 and trial.p['qt_r_consumer_goods']==quantity
            actual=identities(trial)
            assert sorted(actual)==eligible,(quantity,actual)
            manual=Run();manual.scan(sellers,qt_g_volatile_motes=1000,qt_r_consumer_goods=quantity)
            for index,identity in enumerate(actual,1):
                slot=int(trial.p[f'qt_ordinal{index}'])
                assert view[f'qt_ref{slot}']['id']==identity==manual.targets[f'qt_row{index}']['id']
                for field in ('score','gets','gives','gift','relation','bilateral'):
                    name=f'qt_{field}{index}'
                    assert trial.p[name]==manual.p[name]
        compare_edit('g_volatile_motes_add1000',0,list(range(5)))
        for i in range(1,10):compare_edit('r_consumer_goods_add1000',i*1000,list(range(5)))
        compare_edit('r_consumer_goods_add1000',10000,[1,2,3,4])
        compare_edit('r_consumer_goods_add1000',11000,[3,4])
        compare_edit('r_consumer_goods_sub1000',10000,[1,2,3,4])
        print('OK: 1000 motes vs 10000 -> 11000 -> 10000 goods; names, totals, scores and gifts match manual scan')
        # A selected foreign object can own ROOT; the editor's FROM owns the draft.
        foreign=opened(ai);foreign.root={'id':'selected_object'};foreign.targets={}
        click(foreign,'g_trade_add');assert identities(foreign)==['b','c','a']
        assert foreign.root=={'id':'selected_object'}
        for filename in ('scripted_triggers/qt_eligibility.txt','scripted_effects/qt_formula_effects.txt','scripted_effects/qt_panel.txt'):
            assert not re.search(r'\broot\b',re.sub(r'#[^\n]*','',text('common/'+filename)),re.I),filename
        print('OK: isolated viewer with selected foreign ROOT and detached button chain')
        for reason in ('viewer','capacity'):
            candidate=opened(ai)
            if reason=='viewer':candidate.targets['qt_viewer']={}
            if reason=='capacity':candidate.p['qt_slots']=97
            click(candidate,'g_trade_add')
            # Trade itself is accounted at face value, without a market purchase.
            assert candidate.trace==['opened','fallback_'+reason] and candidate.p['qt_sell']==100, (reason,candidate.trace,candidate.p['qt_sell'])
    else:
        assert w.p['qt_dirty']==1 and not w.p['qt_live']
        assert 'QUICK_TRADE_VIEW' not in text('common/scripted_effects/qt_panel.txt')
    v=opened(many)
    assert any(fields(o)['name']=='qt_next' and v.test(fields(o)['trigger'],v.p,None) for o in options)==(not PROBE)
    if PROBE:
        v.p.update(qt_snapshot_size=0,qt_snapshot_page=1)
        def nav_visible(key):return v.test(fields(buttons['qt_ui_'+key])['potential'],v.p,None)
        assert not nav_visible('more') and not nav_visible('home')
    click(v,'g_trade_add');assert v.p['qt_live']==1 and v.p['qt_count']==LIMIT+3
    if PROBE:
        assert nav_visible('more') and not nav_visible('home')
        v.targets={};click(v,'more');assert v.p['qt_count']==3 and v.p['qt_page']==2
        assert not nav_visible('more') and nav_visible('home')
        click(v,'home');assert v.p['qt_page']==1 and v.p['qt_count']==LIMIT+3
        v.p['qt_snapshot_size']=LIMIT+3
        assert not nav_visible('more') and not nav_visible('home')
    navigate(v);assert v.p['qt_count']==3 and v.p['qt_page']==2
    click(v,'r_food_add')
    if PROBE:assert v.p['qt_page']==1 and v.p['qt_dirty']==0 and v.p['qt_live']==1 and v.p['qt_count']==LIMIT+3
    else:assert v.p['qt_dirty']==1 and v.p['qt_live']==0
    print('OK: live binding, edit reorder, two viewers, stale roster and missing chain fallback')

if PROBE:
    # Start without the fixture defaults: run the actual market button and
    # generated immediate block, then traverse all native pages and reopen.
    immediate=fields(events['quick_trade.1'])['immediate']
    def enter(session,action):
        assert action[-1][0]=='country_event' and fields(action[-1][2])['id']=='quick_trade.1'
        session.run(action[:-1]);session.targets={};session.run(immediate)
        assert session.p['qt_snapshot_page']==session.p['qt_page']
        assert session.p['qt_snapshot_size']==session.p['qt_count']
        assert session.p['qt_dirty']==session.p['qt_live']==0
        return {fields(o)['name']:fields(o).get('hidden_effect',[]) for o in options
                if session.test(fields(o).get('trigger',[]),session.p,None)}
    assert text('common/scripted_triggers/qt_window.txt').splitlines()[1:]==['qt_panel_open = { has_active_event = { quick_trade.1 } }']
    guard=fields(fields(fields(buttons['qt_open'])['effect'])['hidden_effect'])['from']
    assert len(guard)==1 and guard[0][0]=='if'
    test=Run();test.p.update(panel_open=True,qt_page=3);before=test.p.copy()
    test.run(guard);assert test.p==before and not test.contacts
    test.p['panel_open']=False;assert test.test(guard[0][2][0][2],test.p,None)
    launch=guard[0][2][1:]
    for count in (96,97):
        session=Run();session.p.clear();session.ai=[{'id':i} for i in range(count)]
        menu=enter(session,launch)
        assert set(menu)=={'qt_close','qt_refresh'} and session.p['qt_count']==0
        assert len([k for k in session.p if k.startswith('qt_slot@')])==count
        session.targets={};click(session,'g_trade_add')
        assert session.trace[-1]==('rescan' if count==96 else 'fallback_capacity')
        assert session.p['qt_dirty']==int(count>96)
        menu=enter(session,menu['qt_refresh']);seen=[]
        for page in (1,2,3):
            assert session.p['qt_page']==page and session.p['qt_g_trade']==100
            seen.extend(session.targets[f'qt_row{i}']['id'] for i in range(1,min(LIMIT,int(session.p['qt_count']))+1))
            assert set(menu)=={'qt_close','qt_refresh','qt_next' if page<3 else 'qt_first'}
            if page<3:menu=enter(session,menu['qt_next'])
        assert seen==list(range(count))
        menu=enter(session,menu['qt_first']);assert session.p['qt_page']==1
        assert not menu['qt_close'];enter(session,launch)
        assert session.p['qt_g_trade']==100 and session.p['qt_count']==count
    print('OK: generated market/event lifecycle, 96/97 candidates, tied pages, refresh and reopen')
    assert e.count('is_in_sensor_range_of_country = root')==2
    assert e.count('move_camera_to =')==2 and 'force_show_diplomacy' not in e
    assert e.count('exists = from.capital_scope has_intel = { who = from intel = capital_location }')==2
    test=opened(many);click(test,'g_trade_add');ordered=test.targets.copy()
    test.ai=list(reversed(many));test.root={'id':'foreign'}
    for n in range(1,LIMIT+1):
        test.p.pop('qt_card_open',None);test.targets={};click(test,f'row{n}label')
        assert len(test.contacts)==n and test.contacts[-1] is ordered[f'qt_row{n}']
        for field in ('gets','gives','score'):assert test.p['qt_contact_'+field]==test.p[f'qt_{field}{n}']
    test.p.pop('qt_card_open',None)
    test.ai=[a for a in many if a is not ordered['qt_row1']]+[{'id':'new'}]
    click(test,'row1label');test.p['qt_dirty']=1;click(test,'row2label')
    assert len(test.contacts)==LIMIT and test.root=={'id':'foreign'}
    print('OK: 40 independent contact targets, reordered roster, missing empire and stale click')
    card=opened([{'id':'recipient','rev_alloys':150}]);click(card,'period2_0')
    for key in ('g_volatile_motes_add10','g_trade_add100','r_alloys_add10'):click(card,key)
    click(card,'row1label');click(card,'clear')
    assert card.p['qt_contact_years']==20 and card.p['qt_contact_monthly']==1
    assert card.p['qt_contact_g_volatile_motes']==10 and card.p['qt_contact_g_trade']==100
    assert card.p['qt_contact_r_alloys']==10 and card.p['qt_r_alloys']==0
    for side in 'gr':
        for idx,res in enumerate(RES):
            entry=bindings['QtCard'+side.upper()+str(idx)]
            gate=fields(fields(entry)['text'])['trigger']
            assert card.test(gate,card.p,None)==(card.p[f'qt_contact_{side}_{res}']>0)
    print('OK: selected monthly quote retains both baskets and duration after editor clear')

import settlement_tests
settlement_tests.main()
