"""Player country preference. Missing/unknown modes never authorize a payment."""


def permission(b):
    ck, block = b.ck, b.block
    return 'is_variable_set = qt_mode ' + block('OR',
        ck('mode','=',2) + block('AND',ck('mode','=',1)+ck('monthly','=',0)))


def event(b, script_loc):
    # A perpetual edict can be unchecked without changing the saved mode.
    b.save('common/edicts/qt_settings.txt','''quick_trade_settings = {
 icon = "GFX_diplomacy_status_trade"
 length = -1
 resources = { category = edicts }
 potential = { is_ai = no }
 effect = { country_event = { id = quick_trade.4 } }
 ai_weight = { weight = 0 }
}
''')
    b.LOC.update(edict_quick_trade_settings='快速交易：控制面板',
                 edict_quick_trade_settings_desc='取消勾选后重新启用即可再次打开设置。取消法令不改变交易模式。')
    b.LOC.update(qt_settings='快速交易 · 设置',qt_mode0='仅查看',qt_mode1='单次支付',
                 qt_mode2='§R单次支付与每月支付§!',
                 qt_mode2_tip='§R实验性功能§!：每月支付仍在测试中，可能出现结算错误或可被利用的游戏漏洞。',
                 qt_settings_desc=r'当前模式：§Y[Root.QtMode]§!\n\n单次支付包括资源交换和赠礼。停用每月支付后，已签订的贸易协定仍将继续履行。')
    desc='name = QtMode\nrandom = no\n'
    for i in (1,2):
        desc+=b.block('text',b.block('trigger','is_variable_set = qt_mode '+b.ck('mode','=',i))+f'localization_key = qt_mode{i}')
    script_loc.append(b.block('defined_text',desc+'default = qt_mode0'))
    body='''id = quick_trade.4
 title = qt_settings
 desc = qt_settings_desc
 picture = GFX_evt_galactic_market
 is_triggered_only = yes
 trigger = { is_ai = no }
 option = { name = qt_close }
'''
    for i in range(3):
        # An old quote must never become an authorization to pay after a switch.
        change=b.op('mode',i)+b.op('pending',0)+b.op('ready',0)+b.op('changed',1)
        tip='custom_tooltip = qt_mode2_tip\n' if i==2 else ''
        body+=b.block('option',f'name = qt_mode{i}\n'+tip+b.block('hidden_effect',change))
    return b.block('country_event',body)
