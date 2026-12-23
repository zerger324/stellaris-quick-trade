"""Quick Trade fixed editor. The event list is for country snapshots only."""
import skin


def generate(b):
    skin.generate(b)
    loc=b.LOC
    loc.update(qt_heading='快速交易',qt_give='我方提供',qt_take='我方要求',qt_empire='帝国',
               qt_accept='贸易接受度  ▼',qt_refresh='刷新',qt_close='关闭')
    defs=[]; values=[]; script_loc=[]; nodes=[]; options=[]; templates=[]
    def value(key):
        name='QtValue_'+key
        if name not in keys:
            keys.add(name)
            # UIOD also evaluates labels in the selected diplomatic target's
            # scope. Missing draft variables must not be read or created there.
            values.append(f'qt_text_{key} = {{ base = 0 modifier = {{ is_variable_set = qt_{key} add = qt_{key} }} }}')
            script_loc.append(f'defined_text = {{ name = {name} value = value:qt_text_{key} }}')
        return f'[{name}]'
    keys=set()
    def text(k,x,y,w,large=False,align='center'):
        font='malgun_goth_24' if large else 'cg_16b'
        nodes.append(f' instantTextBoxType = {{ name = "{k}" text = "{k}" position = {{ x = {x} y = {y} }} font = "{font}" maxWidth = {w} maxHeight = 32 fixedSize = yes format = {align} alwaysTransparent = yes }}')
    def bg(k,x,y,w,h,sprite='GFX_qt_box'):
        nodes.append(f' containerWindowType = {{ name = "qt_bg_{k}" position = {{ x = {x} y = {y} }} size = {{ width = {w} height = {h} }} background = {{ name = "background" quadTextureSprite = "{sprite}" }} }}')
    def button(k,label,x,y,sprite,action='',test='always = yes',extra='',tip=''):
        name='qt_ui_'+k;loc[name]=label
        body='hidden_effect = { from = { '+action+' } }' if action else ''
        if tip:body='custom_tooltip = '+tip+' '+body
        defs.append(f'{name} = {{ potential = {{ {test} }} allow = {{ always = yes }} effect = {{ {body} }} }}')
        passive=('no_clicksound = yes' if tip else 'alwaysTransparent = yes no_clicksound = yes') if not action else ''
        return f' effectButtonType = {{ name = "{name}" position = {{ x = {x} y = {y} }} quadTextureSprite = "GFX_{sprite}" buttonText = "{name}" buttonFont = "cg_16b" font = "cg_16b" effect = "{name}" {passive} {extra} }}'
    def option(k,style,gate='',action='',tip=''):
        out=f'name = qt_{k}\ncustom_gui = "qt_gui_{style}"\n'
        if gate:out+=b.block('trigger',gate)
        if tip:
            row=int(tip.removeprefix('qt_tip'))
            valid=b.ck('dirty','=',0)+b.ck('count','>=',row)
            out+=b.cond(valid,f'custom_tooltip = {tip}')
        if action:out+=b.block('hidden_effect',action+'country_event = { id = quick_trade.1 scopes = { from = root } }')
        options.append(b.block('option',out))
    # UIOD clips the final 29px row even at a 324px viewport. Keep one
    # row's clearance and size the hit region to the actual row, not its art.
    row_height=27
    def template(k,height,x,width,contents='',sprite='tiles_dark_area_cut_8',align='center'):
        templates.append(f'''containerWindowType = {{
 name = "qt_gui_{k}" position = {{ x = 0 y = 0 }} size = {{ width = 1024 height = {height} }} moveable = no
 buttonType = {{ name = "option_button" quadTextureSprite = "GFX_{sprite}" position = {{ x = {x} y = 0 }} size = {{ x = {width} y = {max(1,height-1)} }} font = "cg_16b" format = {align} text = "OPTION_TEXT" }}
 {contents}
 OverlappingElementsBoxType = {{ name = "trigger_icons" position = {{ x = -3000 y = 0 }} size = {{ x = 1 y = 1 }} }}
 OverlappingElementsBoxType = {{ name = "effect_icons" position = {{ x = -3000 y = 0 }} size = {{ x = 1 y = 1 }} }}
}}''')
    op,ck=b.op,b.ck
    bg('mast',3,3,1094,49,'GFX_qt_mast')
    bg('left',18,62,526,382);bg('right',556,62,526,382)
    bg('market',18,453,1064,38,'GFX_qt_bar');bg('results',18,500,1064,360)
    bg('head',20,502,1060,30,'GFX_qt_bar')
    for pos,tag,color in [(18,'give','mint'),(556,'take','gold')]:
        bg(tag,pos+2,64,522,34,'GFX_qt_bar');bg(tag+'line',pos+2,64,3,34,'GFX_qt_'+color)
    text('qt_heading',26,12,207,True,'left')
    text('qt_give',37,71,450,False,'left');text('qt_take',576,71,450,False,'left')
    text('qt_empire',43,507,420,False,'left');text('qt_accept',646,507,172);text('qt_opinion',864,507,155)
    def cell(key,label,x,y,w,kind='blank',act='',gate='always = yes',h=26):
        return button(key,label,x,y,'qt_'+kind,act,gate,f'size = {{ x = {w} y = {h} }}')
    def put(*args,**kw): nodes.append(cell(*args,**kw))
    update='qt_edit = yes\n'
    for j,(yr,label) in enumerate([(0,'单次'),(10,'10 年'),(20,'20 年'),(30,'30 年')]):
        active=ck('monthly','=',int(bool(yr)))+(ck('years','=',yr) if yr else '')
        for on in (0,1):
            # Stellaris NOT negates each clause. Negate the conjunction as one trigger.
            put(f'period{j}_{on}',label,388+j*82,14,78,'active' if on else 'button',op('monthly',int(bool(yr)))+op('years',yr or 10)+update,active if on else b.block('NOT',b.block('AND',active)))
    put('clear','清空',940,14,85,'button','qt_clear = yes\n'+update)
    loc['qt_heading']='快速交易'
    loc.update(qt_give='$TRADE_VIEW_OFFER_TAB$',qt_take='$TRADE_VIEW_DEMANDS_TAB$',
               qt_empire='$EMPIRE$',qt_accept='$TRADE_ACCEPTANCE$  ▼',
               qt_opinion='$RELATIONS$',qt_close='$CLOSE$',qt_ui_clear='$CLEAR$')
    put('contracts','履约中',812,14,112,'button','country_event = { id = quick_trade.30 }',
        'OR = { is_variable_set = qt_mc_count AND = { is_variable_set = qt_mode '+ck('mode','=',2)+' } }')
    for column,side in enumerate('gr'):
        for i,r in enumerate(b.RES):
            x=28+column*538;y=104+i*28;k=side+'_'+r
            bg(k,x,y,506,26,'GFX_qt_field')
            loc['qt_res_'+k]=f'£{r}£ ${r}$'
            text('qt_res_'+k,x+5,y+3,112,False,'left')
            for j,amount in enumerate((1,10,100,1000)):
                for sign,offset,verb,mark in [('sub',226-j*34,'subtract','−'),('add',372+j*34,'change','+')]:
                    icon=sign+str(amount);tip='qt_delta_'+icon;loc[tip]=mark+str(amount)
                    action=op(k,amount,verb)
                    if sign=='sub':action+=b.cond(ck(k,'<',0),op(k,0))
                    nodes.append(button(k+'_'+icon,' ',x+offset,y,'qt_'+icon,action+update,extra='size = { x = 32 y = 26 }',tip=tip))
            for na in (0,1):
                label='§Y'+value(k)+'§!' if not na else '§Y'+value(k)+'§! §L无市价§!'
                put(k+'_v'+str(na),label,x+258,y,114,gate=ck('na_'+k,'=',na))
    for j,(k,label) in enumerate([('sell','市场卖出可得'),('buy','市场买入需付'),('net','差额')]):
        if j:bg('rule'+k,18+j*355,459,1,26,'GFX_qt_rule')
        put(k,label+'    £trade£ §Y'+value(k)+'§! '+'$trade$',26+j*355,459,339)
    template('hidden',0,-3000,1,sprite='qt_blank');option('close','hidden')
    template('action',23,400,224,sprite='qt_button')
    option('refresh','action',action='qt_first = yes\n')
    import live
    scroll=[]
    loc.update(qt_rel_plus='（+',qt_rel_open='（')
    for n in range(1,b.LIMIT+1):
        i=str(n);key='row'+i
        loc['qt_tip'+i]=f'§S我方总计提供：§!{b.var("gets"+i)}\\n§S对方总计提供：§!{b.var("gives"+i)}'
        cells=[]
        occupied=ck('dirty','=',0)+ck('count','>=',n)
        for yes in (0,1):
            shown=occupied+ck('score'+i,'>=' if yes else '<',1)
            if not yes:shown+='OR = { '+ck('score'+i,'<',0)+ck('sumr','>',0)+' }'
            cells.append(cell(key+'s'+str(yes),('§G+' if yes else '§R')+value('score'+i)+'§!',620,1,172,gate=shown))
        cells.append(cell(key+'zero','$GIFT$',620,1,172,gate=occupied+ck('sumr','=',0)+ck('score'+i,'=',0)))
        sign='QtRelOpen'+i
        positive='is_variable_set = qt_bilateral'+i+' '+ck('bilateral'+i,'>',0)
        script_loc.append(b.block('defined_text',f'name = {sign}\nrandom = no\n'+
            b.block('text',b.block('trigger',positive)+'localization_key = qt_rel_plus')+'default = qt_rel_open'))
        total=f'[{sign}]'+value('bilateral'+i)+'）'
        for index,level in enumerate(b.LEVELS):
            cells.append(cell(key+level,'$OPINION_'+level.upper()+'$'+total,809,1,213,
                              gate=occupied+ck('relation'+i,'=',index)))
        # Only actual country rows scroll. The native event options stay
        # in a separate footer, never in the wheel's item sequence.
        row_y=(n-1)*row_height
        name=live.name_binding(b,n,script_loc)
        line=button(key+'label','     '+name,0,0,'qt_row' if n%2 else 'qt_alt',action=live.contact(b,i,occupied),test=occupied,extra='size = { x = 1024 y = 26 } format = left',tip='qt_tip'+i)
        # If the button loses the event chain, keep only the last snapshot's
        # names in grey. Never display old scores or a stale tooltip.
        pending=ck('dirty','=',1)+ck('snapshot_size','>=',n)+ck('sumg','>',0)
        scroll.append(button(key+'pending',f'     §L{name}§!',0,row_y,'qt_field',test=pending,extra='size = { x = 1024 y = 26 } format = left'))
        scroll.append(line.replace(' y = 0 }',f' y = {row_y} }}',1))
        scroll.extend(c.replace(' y = 1 }',f' y = {row_y+1} }}',1) for c in cells)
    loc.update(qt_next='更多',qt_first='首页')
    overflow=ck('count','>',b.LIMIT)
    next_page=op('after','qt_score'+str(b.LIMIT))+op('last','qt_ordinal'+str(b.LIMIT))+op('page',1,'change')
    next_gate=overflow
    overlay=[]
    # Empty drafts must not reserve a second native Refresh. If editing
    # produces >40 rows after the window opened, navigate in-place.
    dynamic=ck('snapshot_size','<=',b.LIMIT)+ck('dirty','=',0)+ck('live','=',1)
    more=dynamic+overflow
    overlay.append(cell('more','更多',706,808,100,'button',b.cond(more,next_page+'qt_requote = yes'),more))
    home=dynamic+ck('snapshot_page','=',1)+ck('page','>',1)
    overlay.append(cell('home','首页',820,808,100,'button',b.cond(home,'qt_edit = yes'),home))
    next_page=b.cond(ck('dirty','=',0)+overflow,next_page)+b.block('else','qt_first = yes')
    option('next','action',next_gate,next_page)
    first_gate=ck('page','>',1)
    first_gate+=ck('count','<=',b.LIMIT)
    option('first','action',first_gate,'qt_first = yes\n')
    for i,label in enumerate(('无匹配帝国','我方库存不足','游牧：不能提供能量币或矿物','资源不可用')):
        gate=ck('dirty','=',0)+ck('error','=',i)
        if not i:gate+=ck('count','=',0)+ck('sumg','>',0)
        put('notice'+str(i),label,365,597,370,gate=gate)
    src=(b.BASE/'window.gui').read_text(encoding='utf-8')
    # Preserve the engine's required EVENT_DIPLO binding. The second
    # footer slot is reserved for More/Home when pagination is needed.
    view=' containerWindowType = { name = "qt_results_scroll" position = { x = 26 y = 533 } size = { width = 1048 height = 270 } verticalScrollbar = "right_vertical_slider_s" smooth_scrolling = yes clipping = yes\n background = { name = "background" quadTextureSprite = "GFX_qt_blank" }\n'+'\n'.join(scroll)+'\n }'
    src=src.replace('# QT_FIXED', '# QT_FIXED\n'+view).replace('x = 26 y = 533 } size = { width = 1048 height = 324','x = 26 y = 807 } size = { width = 1048 height = 49').replace('x = 1048 y = 324','x = 1048 y = 49')
    src=src.replace('# QT_FIXED','\n'.join(nodes)).replace('# QT_ROWS','\n'.join(templates)).replace('# QT_OVERLAY','\n'.join(overlay))
    b.save('interface/qt_window.gui',src)
    event='''id = quick_trade.1
 title = qt_title
 desc = qt_empty
 diplomatic = yes
 custom_gui = "qt_window"
 custom_gui_option = "qt_gui_action"
 is_triggered_only = yes
 immediate = { qt_init = yes qt_scan = yes set_variable = { which = qt_dirty value = 0 } }
'''+''.join(options)
    event=event.replace('qt_init = yes qt_scan', 'qt_init = yes qt_roster = yes qt_scan')
    event=event.replace('qt_scan = yes','qt_scan = yes '+op('snapshot_size','qt_count')+op('snapshot_page','qt_page'))
    script_loc[:]=[s.replace('which = qt_count','which = qt_snapshot_size') if 'name = QtSnapshot' in s else s for s in script_loc]
    card=live.contact_event(b,script_loc)
    import settlement
    card=settlement.generate(b,card,script_loc)
    b.save('events/qt_events.txt','namespace = quick_trade\n'+b.block('country_event',event)+card)
    b.save('common/scripted_triggers/qt_window.txt','qt_panel_open = { has_active_event = { quick_trade.1 } }\n')
    b.save('common/button_effects/qt_open.txt','''qt_open = {
 potential = { always = yes }
 allow = { always = yes }
 effect = { hidden_effect = { from = { if = { limit = { qt_panel_open = no } qt_first = yes country_event = { id = quick_trade.1 scopes = { from = this } } } } } }
}
'''+'\n'.join(defs)+'\n')
    b.save('common/script_values/qt_ui_values.txt','\n'.join(values)+'\n')
    b.save('common/scripted_loc/qt_ui_loc.txt','\n'.join(script_loc)+'\n')
    for lang in ('simp_chinese','english'):
        entries=loc
        if lang=='english':
            from translations import english
            entries=english(loc,b)
        b.save(f'localisation/{lang}/qt_l_{lang}.yml',f'l_{lang}:\n'+''.join(f' {k}:0 "{v}"\n' for k,v in entries.items()),True)
