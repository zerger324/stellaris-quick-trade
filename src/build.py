"""Offline builder. The installed mod requires only Stellaris."""
from pathlib import Path
import os, re, sys
import paths, shutil
import eligibility, formula
BASE=paths.ROOT/'assets'
VERSION='0.4.5'
LEVELS=('terrible','poor','neutral','good','excellent')
VIEWER='event_target:qt_viewer'
UIOD=os.environ.get('QUICK_TRADE_TARGET')=='uiod'
SLUG='quick_trade_uiod' if UIOD else 'quick_trade'
OUT=Path(os.environ.get('QUICK_TRADE_OUTPUT',paths.ROOT/'mod'))/SLUG
RES=formula.RESOURCES
VISIBLE=10
LIMIT=40  # native scroll buffer, keep the event under 256 options
NAMES=dict(zip(RES,'贸易值 矿物 食物 能量币 合金 消费品 易爆微粒 异星天然气 稀有水晶 活体金属 泽珞 暗物质'.split()))
LOC={'qt_title':'快速交易','qt_empty':' '}

def save(path,s,bom=False):
    p=OUT/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s,encoding='utf-8-sig' if bom else 'utf-8')

def op(k,v,verb='set'): return f'{verb}_variable = {{ which = qt_{k} value = {v} }}\n'
def ck(k,sign,v): return f'check_variable = {{ which = qt_{k} value {sign} {v} }} '
def cond(c,b): return 'if = { limit = { '+c+' } '+b+' }\n'
def block(k,v):return k+' = {\n'+v+'\n}\n'
def var(k): return '[Root.qt_'+k+']'

def ranking():
    # Stable insertion: shift only the occupied suffix. Slots are on the viewer;
    # country pointers are local to the event chain, never global flags.
    fields='score gets gives gift relation bilateral ordinal'.split()
    body=op('pos',1)
    for i in reversed(range(1,LIMIT+1)):
        shift=''
        if i<LIMIT:
            shift=block(f'event_target:qt_row{i}',f'save_event_target_as = qt_row{i+1}')+''.join(op(f'{k}{i+1}',f'qt_{k}{i}') for k in fields)
        body+=cond(ck('count','>=',i)+ck('pos','=',1),cond(ck('score','>',f'qt_score{i}'),shift)+'else = { '+op('pos',i+1)+' }')
    for i in range(1,LIMIT+1):
        body+=cond(ck('pos','=',i),block('event_target:qt_ai',f'save_event_target_as = qt_row{i}')+''.join(op(f'{k}{i}',f'qt_{k}') for k in fields))
    body+=op('count',1,'change')
    return block('qt_insert',body)

def scan():
    init=op('monthly',0)+op('years',10)
    init+=''.join(op(k+str(i),0) for k in ('score',) for i in range(1,LIMIT+1))
    clear=''.join(op(s+'_'+r,0) for s in 'gr' for r in RES)
    s=op('count',0)+op('error',0)+op('sumg',0)+op('sumr',0)+op('sell',0)+op('buy',0)
    for side,market,typ in [('g','sell','market_sell'),('r','buy','market_buy')]:
        for r in RES:
            k=side+'_'+r
            s+=op('na_'+k,0)
            b=op('sum'+side,'qt_'+k,'change')
            if side=='g':
                b+=cond(ck('monthly','=',0),f'export_resource_stockpile_to_variable = {{ resource = {r} variable = qt_have }} '+cond(ck('have','<','qt_'+k),op('error',1)))
                if r in eligibility.NOMAD_SUPPLY: b+=cond('is_nomadic = yes',op('error',2))
            if r=='consumer_goods': b+=cond('is_wilderness_empire = yes',op('error',3))
            if r=='trade': b+=op(market,'qt_'+k,'change')
            else:
                def price(amount):
                    return f'export_trigger_value_to_variable = {{ trigger = market_resource_price parameters = {{ resource = {r} amount = {amount} trade_type = {typ} }} variable = qt_quote }}\n'
                quote=op('quote',0)+cond(ck('monthly','=',1),price(1)+op('quote','qt_'+k,'multiply'))+block('else',price('qt_'+k))
                quote+=cond(ck('quote','>',0),op(market,'qt_quote','change'))+block('else',op('na_'+k,1))
                # The scoped country selects its domestic or Galactic market.
                # Galactic listing alone says nothing about local availability.
                access=f'can_buy_on_market = {r}'
                if side=='g' and r in eligibility.NOMAD_SUPPLY:
                    access+=' NOT = { is_nomadic = yes }'
                b+=cond(access,quote)+block('else',op('na_'+k,1))
            s+=cond(ck(k,'>',0),b)
    s+='round_variable = qt_sell\nround_variable = qt_buy\n'
    s+=op('net','qt_sell')+op('net','qt_buy','subtract')
    market_effect=block('qt_market',s)
    s='save_event_target_as = qt_viewer\n'+'qt_market = yes\n'
    gift=op('gift',0)+cond(ck('score','>=',2)+'event_target:qt_ai = { qt_relations = yes }',op('gift','qt_score')+op('gift',1,'subtract')+cond(ck('gift','>',100),op('gift',100)))
    # A page starts after the (score, traversal ordinal) of the preceding last row.
    # A new edit/refresh always discards the cursor; no country ever stores a rank.
    s+=op('ordinal',0)
    cursor='OR = { '+ck('score','<','qt_after')+' AND = { '+ck('score','=','qt_after')+ck('ordinal','>','qt_last')+' } }'
    # Keep candidate ordinals independent of the proposal. A wilderness empire
    # can drop out of a consumer-goods quote without renumbering later empires.
    # Ask the engine for bilateral relations, not one empire's opinion.
    relation=op('relation',2)
    # The diplomacy panel sums both opinions. Only the viewer stores the snapshot.
    for trigger,key in [('opinion','bilateral'),('their_opinion','reciprocal')]:
        relation+=f'export_trigger_value_to_variable = {{ trigger = {trigger} parameters = {{ who = event_target:qt_ai }} variable = qt_{key} }}\n'
    relation+=op('bilateral','qt_reciprocal','change')+'round_variable = qt_bilateral\n'
    for index,level in enumerate(LEVELS):
        if level!='neutral':
            relation+=cond('opinion_level = { who = event_target:qt_ai level = '+level+' }',op('relation',index))
    calc='qt_evaluate = yes\n'+cond(ck('ok','=',1)+cursor,gift+relation+'qt_insert = yes')
    for r in RES:
        calc+=cond('OR = { '+ck('g_'+r,'>',0)+ck('r_'+r,'>',0)+' }',f'clear_variable = qt_d_{r}')
    gate=ck('sumg','>',0)+ck('error','=',0)
    candidates='limit = { qt_eligible = yes }\n'+block(VIEWER,op('ordinal',1,'change'))
    import live
    candidates+=live.check_identity(sys.modules[__name__])
    candidates+='save_event_target_as = qt_ai\n'+block(VIEWER,cond('qt_offer_allowed = yes',calc))
    s+=cond(gate,block('every_country',candidates))
    return market_effect+block('qt_first',op('after',1001)+op('last',0)+op('page',1))+block('qt_clear',clear)+block('qt_init',cond('NOT = { is_variable_set = qt_monthly }',init+'qt_clear = yes qt_first = yes'))+block('qt_scan',s)+ranking()

def market():
    s=(MARKET_ROOT/'interface/market_view.gui').read_text(encoding='utf-8-sig');m=re.search(r'containerWindowType\s*=\s*\{\s*name\s*=\s*"market"',s)
    assert m
    # Inherit the target's native tab style, never its keyboard shortcut.
    tab=re.search(r'buttonType\s*=\s*\{\s*name\s*=\s*"tab_slave_market".*?\n\t\t\}',s[:m.start()],re.S)
    position, replacement=('x = 155 y = 0','x = 310 y = 0') if UIOD else ('x= 109 y = @tabheight','x= 238 y = @tabheight')
    if not tab or position not in tab[0] or '"qt_tab"' in s:
        raise ValueError(f'{MARKET_ROOT}: market tabs changed; check layout before building')
    button=tab[0].replace('buttonType','effectButtonType',1).replace('"tab_slave_market"','"qt_tab"').replace('"SLAVE_MARKET"','"qt_title"').replace(position,replacement)
    button=re.sub(r'shortcut\s*=\s*"x"','effect = "qt_open"',button)
    assert 'effect = "qt_open"' in button and '"qt_title"' in button and 'shortcut' not in button
    save('interface/market_view.gui',s[:m.start()]+button+'\n\t\t'+s[m.start():])

def headers():
    sections={'qt_events':'Panel, offer, settings and contract events', 'qt_open':'Market tab action',
        'qt_contracts':'Monthly contract settlement', 'qt_monthly':'Monthly contracts',
        'qt_eligibility':'Diplomatic eligibility', 'qt_offer':'Bilateral resource eligibility', 'qt_window':'Trade panel', 'qt_skin':'Sprites',
        'qt_formula_values':'Resource weights','qt_formula_effects':'Offer valuation',
        'qt_panel':'Roster, ranking and pagination','qt_settle':'Offer validation and payment',
        'qt_settings':'Control panel edict','qt_ui_values':'Display values','qt_ui_loc':'Dynamic labels',
        'market_view':('UIOD' if UIOD else 'Vanilla')+' override: inserts qt_tab after the slave market tabs'}
    for p in OUT.rglob('*'):
        if p.suffix in ('.txt','.gfx','.gui','.yml'):
            s=p.read_text(encoding='utf-8-sig')
            if p.suffix=='.yml':
                first,body=s.split('\n',1)
                save(p,first+'\n # Quick Trade | '+p.parent.name+'\n'+body,True)
            else:
                save(p,'# Quick Trade | '+sections[p.stem]+'\n'+s)

if __name__=='__main__':
    GAME=paths.game()
    MARKET_ROOT=paths.local(paths.cfg.get('uiod') or GAME.parents[1]/'workshop/content/281990/1623423360') if UIOD else GAME
    eligibility.generate(GAME,OUT,VIEWER);print(formula.generate(GAME,OUT,VIEWER))
    save('common/scripted_triggers/qt_offer.txt',eligibility.resource_gate(sys.modules[__name__]))
    effects=scan()
    import live
    effects+=live.effects(sys.modules[__name__])
    effects+=live.copy_draft(sys.modules[__name__])
    save('common/scripted_effects/qt_panel.txt',effects);market()
    import panel
    panel.generate(sys.modules[__name__])
    name='Quick Trade | 快速交易'+(' (UI Overhaul Dynamic)' if UIOD else '')
    meta=f'name="{name}"\nversion="{VERSION}"\nsupported_version="v4.6.*"\ntags={{ "Diplomacy" "Economy" "Utilities" }}\npicture="thumbnail.png"\n'
    if UIOD:meta+='dependencies={ "UI Overhaul Dynamic" }\n'
    save('descriptor.mod',meta)
    shutil.copyfile(BASE/'thumbnail.png',OUT/'thumbnail.png')
    headers()
