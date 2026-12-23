"""Quick Trade's private monthly ledger. ROOT is the signing country throughout.

Only the signer's variables persist. A per-slot serial tagged with @prev binds a
contract to a particular country, not a position in a changing list. The monthly
pulse resolves these bindings afresh, independently of UI targets and qt_bank.
"""

SLOTS = 32


def generate(b):
    op, ck, block, cond = b.op, b.ck, b.block, b.cond
    slots = range(1, SLOTS + 1)
    fields = [s+'_'+r for s in 'gr' for r in b.RES]
    def active(n): return f'is_variable_set = qt_mc_id{n} '
    def marker(n): return f'mc_peer{n}@prev'
    def matches(n):
        return (active(n)+f'is_variable_set = qt_{marker(n)} '
                +ck(marker(n), '=', f'qt_mc_id{n}'))
    def amt(n, k): return f'mc_{n}_{k}'
    def clock():
        # Stellaris months contain 30 days. No load hook, no delayed event queue.
        return op('mc_month','trigger:days_passed')+op('mc_month',30,'divide')+'floor_variable = qt_mc_month\n'
    def free(n): return block('NOT',active(n))
    def plus(k,v): return op(k,v,'change')
    def minus(k,v): return op(k,v,'subtract')
    def clear(k): return 'clear_variable = qt_'+k+'\n'
    def evt(num,body): return block('country_event',f'id = quick_trade.{num}\npicture = GFX_evt_galactic_market\nis_triggered_only = yes\n'+body)
    def fire(num): return f'country_event = {{ id = quick_trade.{num} }}\n'
    def option(name,body='',gate=''):
        return block('option','name = '+name+'\n'+(block('trigger',gate) if gate else '')+(block('hidden_effect',body) if body else ''))
    def src(n,k): return 'qt_'+amt(n,k)
    def head(n): return f'mc_id{n}'
    def left(n): return f'mc_left{n}'
    def last(n): return f'mc_last{n}'
    def partner(n): return f'event_target:qt_mc_peer{n}'
    def test_ai(rule): return block('event_target:qt_ai',rule)
    def set_from_ai(cmd, var):
        return test_ai(cmd+'\n'+block('root',op(var,'prev.qt_mc_tmp'))+clear('mc_tmp'))
    def fail(test): return cond(test,op('contract_ok',0))

    # A reservation is an outstanding obligation, not a projection of trades
    # we hope to receive. Sum the same AI's promises across ALL signers; no AI
    # cache to invalidate if a signer disappears. PREV in this iterator is AI.
    check = op('contract_ok',0)+op('mc_free',0)
    valid = ('is_ai = no exists = event_target:qt_ai '+test_ai('is_ai = yes NOT = { is_same_value = root } NOT = { is_at_war_with = root }')
             +block('OR',''.join(ck('years','=',y) for y in (10,20,30)))
             +block('OR',''.join(ck('g_'+r,'>',0) for r in b.RES)))
    cap = op('contract_ok',1)
    for k in fields:
        cap += fail(ck(k,'<',0))+op('mc_total_'+k,'qt_'+k)
    others = 'limit = { is_variable_set = qt_mc_count }\n'
    for n in slots:
        cap += cond(ck('mc_free','=',0)+free(n),op('mc_free',n))
        cap += cond(active(n),''.join(plus('mc_total_g_'+r,src(n,'g_'+r)) for r in b.RES))
        others += cond(matches(n),block('root',''.join(plus('mc_total_r_'+r,'prev.'+src(n,'r_'+r)) for r in b.RES)))
    cap += fail(ck('mc_free','=',0))+test_ai(block('every_country',others))
    for r in b.RES:
        cap += cond(ck('g_'+r,'>',0),f'export_resource_stockpile_to_variable = {{ resource = {r} variable = qt_mc_stock }}\n'+fail(ck('mc_stock','<','qt_mc_total_g_'+r)))
        pay = set_from_ai(f'export_resource_income_to_variable = {{ resource = {r} variable = qt_mc_tmp }}','mc_net')
        pay += set_from_ai(f'export_trigger_value_to_variable = {{ trigger = resource_revenue_compare parameters = {{ resource = {r} }} variable = qt_mc_tmp }}','mc_rev')
        pay += minus('mc_net','qt_mc_total_r_'+r)+fail(ck('mc_net','<',10))
        pay += cond(ck('mc_rev','<',1),op('mc_rev',1))+op('mc_ratio','qt_mc_total_r_'+r)+op('mc_ratio','qt_mc_rev','divide')+fail(ck('mc_ratio','>',0.3))
        cap += cond(ck('r_'+r,'>',0),pay)
    check += cond(valid,cap)
    effects = block('qt_contract_check',check)

    # Signing consumes a successful check once. The first installment is due
    # next calendar month; no immediate transfer, opinion, or second charge.
    sign = clock()+cond('NOT = { is_variable_set = qt_mc_serial }',op('mc_serial',0))
    sign += cond('NOT = { is_variable_set = qt_mc_count }',op('mc_count',0))+plus('mc_serial',1)
    for n in slots:
        write = op(head(n),'qt_mc_serial')+op(left(n),'qt_years')+op(left(n),12,'multiply')+op(last(n),'qt_mc_month')
        write += test_ai(block('root',op(marker(n),'qt_mc_serial')))
        write += ''.join(op(amt(n,k),'qt_'+k) for k in fields)+plus('mc_count',1)+op('mc_free',0)
        sign += cond(ck('mc_free','=',n)+free(n),write)
    effects += block('qt_contract_sign',cond(ck('contract_ok','=',1)+ck('mc_free','>',0),sign))

    # Do not assume event targets survive save/load, or a previous chain's
    # target is absent. Explicit found bits guard every use, even in the list.
    resolve = ''.join(op('mc_found'+str(n),0) for n in slots)
    loop = ''
    for n in slots:
        loop += cond(block('root',matches(n)),f'save_event_target_as = qt_mc_peer{n}\n'+block('root',op('mc_found'+str(n),1)))
    effects += block('qt_mc_resolve',resolve+block('every_country',loop))
    def found(n):return ck('mc_found'+str(n),'=',1)+f'exists = {partner(n)} '
    count = op('mc_due',0)
    choose = op('mc_next','qt_mc_serial')+plus('mc_next',1)+op('mc_pick',0)
    settle = ''
    for n in slots:
        due = active(n)+ck(last(n),'<','qt_mc_month')
        count += cond(due,plus('mc_due',1))
        choose += cond(due+ck(head(n),'<','qt_mc_next'),op('mc_next','qt_'+head(n))+op('mc_pick',n))
        # Stamp before making any economic change. Skipped partners never
        # inherit qt_ai from another contract, even when two settle together.
        work = op(last(n),'qt_mc_month')+op('mc_stop',1)
        pay = block(partner(n),'save_event_target_as = qt_ai')
        pay += ''.join(op('pay_'+k,src(n,k)) for k in fields)+'qt_payment_check = yes\n'
        pay += cond(ck('pay_ok','=',1),'qt_payment_apply = yes\n'+minus(left(n),1)+op('mc_stop',0))
        pay += block('else',cond(ck('pay_ok','=',0),op('mc_stop',2))+block('else',op('mc_stop',3)))
        gate = 'is_ai = no '+found(n)+block(partner(n),'is_ai = yes NOT = { is_at_war_with = root }')
        work += cond(gate,pay)
        finish = cond(found(n),block(partner(n),block('root',clear(marker(n)))))
        finish += ''.join(cond(ck('mc_stop','=',j),plus('mc_end'+str(j),1)) for j in range(4))
        finish += ''.join(clear(amt(n,k)) for k in fields)+clear(head(n))+clear(left(n))+clear(last(n))+minus('mc_count',1)
        work += cond(block('OR',ck('mc_stop','>',0)+ck(left(n),'<=',0)),finish)
        settle += cond(ck('mc_pick','=',n),work)
    effects += block('qt_mc_step',choose+settle)
    tick = clock()+count
    reset = ''.join(op('mc_end'+str(j),0) for j in range(4))
    notify = 'is_ai = no '+block('OR',''.join(ck('mc_end'+str(j),'>',0) for j in range(4)))
    tick += cond(ck('mc_due','>',0),reset+'qt_mc_resolve = yes\n'+block('while','count = qt_mc_due\nqt_mc_step = yes')+cond(notify,fire(33)))
    tick += cond(ck('mc_count','=',0),clear('mc_count'))
    effects += block('qt_mc_tick',tick)
    events = evt(31,'hide_window = yes\n'+block('trigger','is_variable_set = qt_mc_count')+block('immediate','qt_mc_tick = yes'))
    b.save('common/on_actions/qt_monthly.txt',block('on_monthly_pulse_country','events = { quick_trade.31 }'))

    # Native event options keep each partner name in the event's own chain.
    # Click to see a snapshot, not an editable or cancellable agreement.
    b.LOC.update(qt_mc_title='月供合同',qt_mc_desc='执行中：[Root.qt_mc_total]',qt_mc_close='关闭',qt_mc_back='返回清单',
                 qt_mc_detail='月供合同 · [Root.qt_mc_view_id]',qt_mc_report='月供结算',
                 qt_mc_report_desc=r'到期：[Root.qt_mc_end0]\n停止：[Root.qt_mc_end1]\n支付不足：[Root.qt_mc_end2]\n接收空间不足：[Root.qt_mc_end3]')
    listing='title = qt_mc_title\ndesc = qt_mc_desc\n'
    listing+=block('immediate',op('mc_total',0)+cond('is_variable_set = qt_mc_count',op('mc_total','qt_mc_count')+'qt_mc_resolve = yes'))
    listing+=option('qt_mc_close')
    for n in slots:
        key=f'qt_mc_row{n}'
        b.LOC[key]=f'#[Root.qt_mc_id{n}]  [{partner(n)}.GetName] · 剩余 [Root.qt_mc_left{n}] 期'
        b.LOC[key+'_lost']=f'#[Root.qt_mc_id{n}]  对方已消失 · 剩余 [Root.qt_mc_left{n}] 期'
        snapshot=op('mc_view_id','qt_'+head(n))+op('mc_view_left','qt_'+left(n))
        snapshot+=''.join(op('mc_view_'+k,src(n,k)) for k in fields)
        snapshot+=block(partner(n),'save_event_target_as = qt_mc_view_peer')+fire(32)
        listing+=option(key,cond(active(n)+found(n),snapshot)+block('else',fire(30)),active(n)+found(n))
        listing+=option(key+'_lost',fire(30),active(n)+block('NOT',block('AND',found(n))))
    events += evt(30,listing)
    fragments=[];lines=[r'[event_target:qt_mc_view_peer.GetName] · 剩余 [Root.qt_mc_view_left] 期']
    b.LOC['qt_mc_blank']=' '
    for s,title in [('g','每月提供'),('r','每月获得')]:
        line=title+'：'
        for j,r in enumerate(b.RES):
            field='mc_view_'+s+'_'+r;name=f'QtContract{s.upper()}{j}'
            b.LOC['qt_'+field]=f'£{r}£ §Y[Root.qt_{field}]§!  '
            fragments.append(block('defined_text',f'name = {name}\ntext = {{ trigger = {{ {ck(field,">",0)} }} localization_key = qt_{field} }}\ndefault = qt_mc_blank'))
            line+=f'[Root.{name}]'
        lines.append(line)
    b.LOC['qt_mc_body']=r'\n'.join(lines)
    b.save('common/scripted_loc/qt_monthly.txt',''.join(fragments))
    events += evt(32,'title = qt_mc_detail\ndesc = qt_mc_body\n'+option('qt_mc_back',fire(30))+option('qt_mc_close'))
    events += evt(33,'title = qt_mc_report\ndesc = qt_mc_report_desc\n'+option('qt_mc_close'))
    return effects, events
