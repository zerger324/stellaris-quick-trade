"""Opt-in script settlement, gated at both quote creation and confirmation."""
import settings

AI = 'event_target:qt_ai'


def payment(b):
    op, ck, cond, block = b.op, b.ck, b.cond, b.block
    check = op('pay_ok', 1)
    space = ''
    transfers = [[], []]  # all debits before credits, all checks before either
    for res in b.RES:
        for direction in 'gr':
            amount = f'qt_pay_{direction}_{res}'
            active = ck(amount[3:], '>', 0)
            # prev is the payer's contract owner, even in an on_action chain.
            def scoped(body, foreign):
                if not foreign:
                    return body
                return block(AI, op('xfer', 'prev.'+amount) + body.replace(amount, 'qt_xfer') + 'clear_variable = qt_xfer\n')
            def result(value, foreign):
                body = op('pay_ok', value)
                if value == -1:
                    body = cond(ck('pay_ok', '=', 1), body)
                return block('prev', body) if foreign else body
            stock = f'export_resource_stockpile_to_variable = {{ resource = {res} variable = qt_stock }}\n'
            maximum = f'export_resource_maximum_to_variable = {{ resource = {res} variable = qt_space }}\n'
            taking = direction == 'r'
            # Tooltip evaluation may inspect limits without executing exports.
            exists = 'is_variable_set = '+amount+' '
            debit = stock + cond(exists+ck('stock','<',amount), result(0,taking)) + 'clear_variable = qt_stock\n'
            credit = stock + maximum + op('space','qt_stock','subtract')
            credit += cond(exists+ck('space','<',amount),result(-1,not taking)) + 'clear_variable = qt_space clear_variable = qt_stock\n'
            check += cond(active,scoped(debit,taking))
            space += cond(active,scoped(credit,not taking))
            for index, foreign in enumerate((taking, not taking)):
                value = 1 if index else -1
                transfer = f'add_resource = {{ {res} = {value} mult = {amount} }}\n'
                transfers[index].append(cond(active,scoped(transfer,foreign)))
    apply = cond(ck('pay_ok','=',1),op('pay_ok',0)+''.join(transfers[0]+transfers[1])+'log = "QUICK_TRADE_SETTLE paid"')
    # Only contracts check capacity, independent of the open editor's mode.
    return (block('qt_spot_check',check) + block('qt_payment_apply',apply)
            + block('qt_payment_check',check+space))


def reward(b):
    # Constant multipliers: opinion mult is not documented as accepting a variable.
    cases = ''
    for n in range(1,101):
        change = b.block(AI, f'add_opinion_modifier = {{ who = root modifier = opinion_trade_gift mult = {n} }}')
        cases += b.cond(b.ck('score', '=' if n < 100 else '>=', n+1), change)
    return b.block('qt_reward', cases)


def lifecycle(b):
    op, ck, cond, block = b.op, b.ck, b.cond, b.block
    # The engine preserves FROM, not the button's local event targets.
    same = ('has_country_flag = qt_card_open is_ai = no exists = from '
            'from = { qt_eligible = yes '
            'root = { is_variable_set = qt_slot@prev '+ck('slot@prev','=','qt_selected')+' } } ')
    same += ck('changed','=',0) + ck('monthly','=','qt_contact_monthly') + ck('years','=','qt_contact_years')
    same += block('OR', ''.join(ck('years','=',n) for n in (10,20,30)))
    same += block('OR',ck('monthly','=',0)+ck('monthly','=',1))
    same += 'NOT = { AND = { from = { is_nomadic = yes } '+ck('r_energy','>',0)+' } } '
    same += 'NOT = { AND = { from = { is_wilderness_empire = yes } OR = { '+ck('g_consumer_goods','>',0)+ck('r_consumer_goods','>',0)+' } } } '
    copy = ''
    for r in b.RES:
        same += block('OR',ck('g_'+r,'=',0)+ck('r_'+r,'=',0))
        for s in 'gr':
            key=s+'_'+r
            same += ck(key,'>=',0)+ck(key,'=','qt_contact_'+key)
            copy += op('pay_'+key,'qt_'+key)
    # Recompute independently of row caches. qt_market resets qt_count, so
    # preserve the table's count until the subsequent explicit refresh.
    verify = 'save_event_target_as = qt_viewer\n'+op('ready',0)+op('reason',1)
    bind = 'from = { save_event_target_as = qt_ai }\n'
    bind += op('saved_count','qt_count')+'qt_market = yes\n'+op('count','qt_saved_count')
    eval_ok = ck('error','=',0)+ck('sumg','>',0)+ck('sumr','=','qt_contact_sumr')
    price = 'qt_evaluate = yes\n'
    match = ck('ok','=',1)+''.join(ck(k,'=','qt_contact_'+k) for k in ('gets','gives','score'))
    single = copy+'qt_spot_check = yes\n'+op('reason',3)+cond(ck('pay_ok','=',1),op('ready',1))
    monthly = copy+'qt_payment_check = yes\n'+op('reason',6)+cond(ck('pay_ok','=',1),
        op('reason',5)+'qt_contract_check = yes\n'+cond(ck('contract_ok','=',1),op('ready',1)))
    authorize = cond(ck('monthly','=',0),single)+block('else',monthly)
    price += cond(match,op('reason',2)+cond(ck('score','>=',1),authorize))
    verify += cond(settings.permission(b),cond(same,bind+cond(eval_ok,price)))+block('else',op('reason',4))
    prepare = 'qt_validate = yes\n'+op('pending','qt_ready')
    release = op('pending',0)+op('ready',0)+'remove_country_flag = qt_card_open\n'
    # Only the proposer earns the vanilla trade flag, after a paid spot deal.
    # Keep the monthly pulse, quote preview and release paths free of this flag.
    paid = 'qt_payment_apply = yes\nset_country_flag = has_negotiated_trade_deal\n'
    execute = cond(ck('pay_ok','=',1),paid+op('success',1))
    execute = cond(ck('monthly','=',1),'qt_contract_sign = yes\n'+op('success',1))+block('else',execute)
    execute += cond(ck('success','=',1),'qt_reward = yes\nlog = "QUICK_TRADE_SETTLE committed"')
    commit = op('success',0)+cond(ck('pending','=',1),op('pending',0)+'qt_validate = yes\n'+cond(ck('ready','=',1),execute))
    commit += 'qt_release = yes\n'+cond(ck('success','=',0),'country_event = { id = quick_trade.3 }')
    return ''.join(block('qt_'+k,v) for k,v in [('validate',verify),('prepare',prepare),('release',release),('commit',commit)])


def generate(b, card, script_loc):
    effects = payment(b)+reward(b)+lifecycle(b)
    import monthly
    extra, events = monthly.generate(b)
    b.save('common/scripted_effects/qt_contracts.txt',extra)
    b.save('common/scripted_effects/qt_settle.txt',effects)
    b.LOC.update(qt_exchange='$TRADE_VIEW_CONFIRM_BUTTON$',qt_donate='$CONFIRM$$GIFT$',qt_sign='签订月供',
                 qt_invalid='报价已失效', qt_recheck='未成交，请重新核对报价。')
    # First option remains a safe close, including when the event times out.
    card = card.replace('immediate = {','immediate = {\n  qt_prepare = yes',1)
    card = card.replace('hidden_effect = {','hidden_effect = {\n   qt_release = yes')
    buttons = 'option = { name = qt_close hidden_effect = { qt_release = yes } }\n'
    for key,gate in [('exchange',b.ck('monthly','=',0)+b.ck('sumr','>',0)),
                     ('donate',b.ck('monthly','=',0)+b.ck('sumr','=',0)),
                     ('sign',b.ck('monthly','=',1))]:
        buttons += b.block('option','name = qt_'+key+'\n'+b.block('trigger',settings.permission(b)+b.ck('pending','=',1)+gate)+'hidden_effect = { qt_commit = yes qt_edit = yes }')
    card = card.replace('option = { name = qt_close }',buttons)
    status='name = QtBlockReason\n'
    for i,message in enumerate(['报价已失效','对方不接受','库存不足','仅查看','可用月供额度或合同位不足','库存或接收空间不足'],1):
        key=f'qt_block_{i}'
        b.LOC[key]=('§L' if i==4 else '§R')+message+'§!'
        status+=b.block('text',b.block('trigger',b.ck('pending','=',0)+b.ck('reason','=',i))+'localization_key = '+key)
    script_loc.append(b.block('defined_text',status+'default = qt_empty'))
    b.LOC['qt_contact_text']+=r'\n[Root.QtBlockReason]'
    failed=b.block('country_event','id = quick_trade.3 title = qt_invalid desc = qt_recheck picture = GFX_evt_galactic_market is_triggered_only = yes option = { name = qt_close }')
    return card+failed+settings.event(b,script_loc)+events
