"""Live view. Only unsorted name references may outlive a chain, keyed by viewer."""

SLOTS=96
NAME_SLOTS=256
BANKS=range(1,33)

def claim(b):
    # Scope suffixes work in scripts but not in game_text promotions. Each
    # viewer owns a separate, explicitly named, unsorted directory instead.
    code=b.op('bank',0)
    for free in (False,True):
        for p in BANKS:
            owner=f'quick_trade_owner{p}'
            test=f'exists = event_target:{owner}'
            test=b.block('NOT',test) if free else test+f' is_same_value = event_target:{owner}'
            code+=b.cond(b.ck('bank','=',0)+test,b.op('bank',p)+(f'save_global_event_target_as = {owner}' if free else ''))
    return code

def effects(b):
    # Window-owned roster, independent of both the draft and the sort order.
    # Snapshot all eligible countries up front, including for an empty draft.
    record=b.op('slots',1,'change')
    # Key by AI on the viewer only. Reject stale slots from prior windows.
    record+=b.cond(b.ck('slots','<=',NAME_SLOTS),b.op('slot@prev','qt_epoch')+b.op('slot@prev','qt_slots','change'))
    loop='limit = { qt_eligible = yes }\n'+b.block(b.VIEWER,record)
    for n in range(1,NAME_SLOTS+1):
        bind=f'save_event_target_as = qt_ref{n}' if n<=SLOTS else ''
        bind+='\n'+''.join(b.cond(b.block(b.VIEWER,b.ck('bank','=',p)),f'save_global_event_target_as = quick_trade_b{p}_n{n}') for p in BANKS)
        loop+=b.cond(b.block(b.VIEWER,b.ck('slots','=',n)),bind)
    start='save_event_target_as = qt_viewer\n'
    start+=claim(b)
    start+=b.cond('NOT = { is_variable_set = qt_epoch }',b.op('epoch',0))+b.op('epoch',NAME_SLOTS+1,'change')+b.op('mismatch',0)
    start+=b.op('slots',0)+b.block('every_country',loop)
    start+=b.op('live',0)+b.op('dirty',0)
    # A button may be invoked with a selected object or outside this event's
    # target chain. Never pair a newly calculated score with a stale name.
    checks=[('chain','exists = event_target:qt_viewer'),
            ('viewer','is_same_value = event_target:qt_viewer'),
            ('capacity',b.ck('slots','<=',SLOTS))]
    def trace(reason):
        return f'log = "QUICK_TRADE_VIEW {reason}"\n'
    start+=trace('opened')
    edit=b.op('dirty',1)+b.op('live',0)
    edit+=b.cond('NOT = { exists = event_target:qt_viewer } is_variable_set = qt_epoch',
                 'save_event_target_as = qt_viewer\n'+trace('rebind'))
    valid=b.ck('ordinal','=','qt_slots')+b.ck('mismatch','=',0)
    rescan=b.op('mismatch',0)+'qt_scan = yes\n'
    rescan+=b.cond('OR = { '+b.ck('count','=',0)+b.block('AND',valid)+' }',b.op('dirty',0)+b.op('live',1)+trace('rescan'))
    rescan+=b.block('else',trace('roster_changed'))
    # A missing event target must not be dereferenced, even by diagnostics.
    for reason,check in reversed(checks):
        rescan=b.cond(check,rescan)+b.block('else',trace('fallback_'+reason)+'qt_market = yes')
    # Navigation preserves the cursor; changing any proposal restarts it.
    invalidate=b.op('changed',1)
    return (b.block('qt_roster',invalidate+start)+b.block('qt_requote',edit+rescan)
            +b.block('qt_edit',invalidate+'qt_first = yes\nqt_requote = yes'))

def check_identity(b):
    # Reject same-size roster substitutions as well as additions/removals.
    expected=b.op('expected','qt_epoch')+b.op('expected','qt_ordinal','change')
    valid='is_variable_set = qt_slot@prev '+b.ck('slot@prev','=','qt_expected')
    out=b.block(b.VIEWER,expected+b.cond(b.block('NOT',b.block('AND',valid)),b.op('mismatch',1)))
    for n in range(1,SLOTS+1):
        out+=b.cond(b.block(b.VIEWER,b.ck('ordinal','=',n)+b.ck('mismatch','=',0)),f'save_event_target_as = qt_ref{n}')
    return b.cond(b.block(b.VIEWER,'is_variable_set = qt_epoch'),out)+b.block('else',b.block(b.VIEWER,b.op('mismatch',1)))

def name_binding(b,n,script_loc):
    key=f'QtLiveName{n}'
    body=f'name = {key}\nrandom = no\n'
    for j in range(1,NAME_SLOTS+1):
        if n==1:
            entry=f'name = QtEmpire{j}\nrandom = no\n'
            for p in BANKS:
                ref=f'quick_trade_b{p}_n{j}'
                b.LOC[ref]=f'[event_target:{ref}.GetName]'
                gate=b.ck('bank','=',p)+f'exists = event_target:quick_trade_owner{p} is_same_value = event_target:quick_trade_owner{p} exists = event_target:{ref}'
                entry+=f'text = {{ trigger = {{ {gate} }} localization_key = {ref} }}\n'
            script_loc.append(b.block('defined_text',entry+'default = qt_empty'))
        b.LOC[f'qt_ref_name{j}']=f'[QtEmpire{j}]'
        body+=f'text = {{ trigger = {{ {b.ck("ordinal"+str(n),"=",j)} }} localization_key = qt_ref_name{j} }}\n'
    script_loc.append(b.block('defined_text',body+'default = qt_empty'))
    return f'[{key}]'

def contact(b,i,occupied):
    # A click is a new chain. Identify the original empire by its viewer-owned
    # key, never by today's iteration position or the previous row's name.
    key=b.op('selected','qt_epoch')+b.op('selected','qt_ordinal'+i,'change')
    for field in ('gets','gives','score'):
        key+=b.op('contact_'+field,'qt_'+field+i)
    key+='qt_copy_draft = yes\n'
    key+='save_event_target_as = qt_viewer\n'
    match='is_variable_set = qt_slot@prev '+b.ck('slot@prev','=','qt_selected')
    gate='exists = event_target:qt_viewer '+b.block(b.VIEWER,match)+'qt_eligible = yes'
    occupied+='NOT = { has_country_flag = qt_card_open } '
    reserve='set_country_flag = qt_card_open\n'+b.op('pending',0)+b.op('changed',0)
    action='save_event_target_as = qt_contact\n'+b.block(b.VIEWER,
        reserve+'country_event = { id = quick_trade.2 scopes = { from = event_target:qt_contact } }')
    return b.cond(occupied+b.ck('ordinal'+i,'>=',1)+b.ck('ordinal'+i,'<=',NAME_SLOTS),
                  key+b.block('every_country',b.block('limit',gate)+action))

def copy_draft(b):
    fields=['monthly','years','sumr']+[s+'_'+r for s in 'gr' for r in b.RES]
    return b.block('qt_copy_draft',''.join(b.op('contact_'+field,'qt_'+field) for field in fields))

def contact_event(b,script_loc):
    b.LOC.update(qt_contact_title='[From.GetName]',qt_locate='定位星系',qt_capital='定位首都',
                 qt_contact_text=r'我方总计提供：§Y[Root.qt_contact_gets]§!\n对方总计提供：§Y[Root.qt_contact_gives]§!\n贸易接受度：§Y[Root.qt_contact_score]§!')
    def fragment(name,gate,text,default='qt_empty'):
        key='qt_card_'+name
        b.LOC[key]=text
        script_loc.append(b.block('defined_text',f'name = QtCard{name}\ntext = {{ trigger = {{ {gate} }} localization_key = {key} }}\ndefault = {default}'))
        return f'[Root.QtCard{name}]'
    b.LOC.update(qt_card_once='单次',qt_card_gift='赠礼')
    mode=fragment('Period',b.ck('contact_monthly','=',1),'每月 · [Root.qt_contact_years] 年','qt_card_once')
    lines=[mode]
    for side,title in [('g','我方提供'),('r','我方要求')]:
        parts=[]
        for index,r in enumerate(b.RES):
            field='contact_'+side+'_'+r
            parts.append(fragment(side.upper()+str(index),b.ck(field,'>',0),f'£{r}£ §Y[Root.qt_{field}]§!  '))
        line=title+'：'+''.join(parts)
        lines.append(line if side=='g' else fragment('Demand',b.ck('contact_sumr','>',0),line,'qt_card_gift'))
    b.LOC['qt_contact_text']=r'\n'.join(lines)+r'\n\n'+b.LOC['qt_contact_text']
    b.LOC['qt_card_gift']='$GIFT$'
    b.LOC['qt_contact_text']=b.LOC['qt_contact_text'].replace('贸易接受度：','$TRADE_ACCEPTANCE$：')
    # The vanilla diplomatic event gets its portrait, flag and name from FROM.
    # Only use systems actually visible to the viewer, not hidden capitals.
    return '''country_event = {
 id = quick_trade.2
 title = qt_contact_title
 desc = qt_contact_text
 diplomatic = yes
 picture_event_data = { portrait = from room = from.ruler }
 is_triggered_only = yes
 immediate = {
  log = "QUICK_TRADE_VIEW contact [From.GetName] [Root.qt_contact_gets] / [Root.qt_contact_gives] / [Root.qt_contact_score]"
  from = { every_system_within_border = {
   limit = { is_in_sensor_range_of_country = root }
   if = { limit = { NOT = { exists = event_target:qt_visible_system } } save_event_target_as = qt_visible_system }
  } }
 }
 option = { name = qt_close }
 option = {
  name = qt_capital
  trigger = { exists = from.capital_scope has_intel = { who = from intel = capital_location } }
  hidden_effect = {
   if = { limit = { exists = from.capital_scope has_intel = { who = from intel = capital_location } }
    move_camera_to = { target = from.capital_scope galaxy = no instant = yes }
   }
  }
 }
 option = {
  name = qt_locate
  trigger = { exists = event_target:qt_visible_system }
  hidden_effect = {
   if = { limit = { exists = event_target:qt_visible_system event_target:qt_visible_system = { is_in_sensor_range_of_country = root } }
    move_camera_to = { target = event_target:qt_visible_system galaxy = yes instant = yes }
   }
  }
 }
}
'''
