"""English text for Quick Trade. Keep vanilla keys and UI bindings."""
import re


def english(zh, b):
    en = dict(zh)
    en.update(qt_title='Quick Trade', qt_heading='Quick Trade', qt_refresh='Refresh',
              qt_next='More', qt_first='First', qt_ui_more='More', qt_ui_home='First',
              qt_ui_notice0='No matching empires', qt_ui_notice1='Insufficient resources',
              qt_ui_notice2='Nomads cannot offer Energy Credits or Minerals', qt_ui_notice3='Resource unavailable',
              qt_locate='Go to System', qt_capital='Go to Capital', qt_card_once='Instant',
              qt_card_Period='Monthly · [Root.qt_contact_years] years', qt_sign='Sign Monthly Deal',
              qt_invalid='Offer expired', qt_recheck='No trade was made. Check the offer again.',
              qt_donate='$CONFIRM$ $GIFT$',qt_ui_contracts='Active Deals',
              edict_quick_trade_settings='Quick Trade: Control Panel',
              edict_quick_trade_settings_desc='Turn this edict off and on to reopen settings. Turning it off does not change your trade mode.',
              qt_settings='Quick Trade · Settings',qt_mode0='View only',qt_mode1='Instant Transfer',
              qt_mode2='§RInstant Transfer and Monthly Transfer§!',
              qt_mode2_tip='§RExperimental§!: Monthly transfers may contain settlement bugs or gameplay exploits.',
              qt_settings_desc=r'Current mode: §Y[Root.QtMode]§!\n\nInstant transfers include exchanges and gifts. Disabling monthly transfers does not cancel existing deals.',
              qt_mc_title='Monthly Deals',qt_mc_desc='Active: [Root.qt_mc_total]',
              qt_mc_close='Close',qt_mc_back='Back to list',qt_mc_detail='Monthly Deal · [Root.qt_mc_view_id]',
              qt_mc_report='Monthly Settlement',
              qt_mc_report_desc=r'Completed: [Root.qt_mc_end0]\nStopped: [Root.qt_mc_end1]\nInsufficient resources: [Root.qt_mc_end2]\nStorage full: [Root.qt_mc_end3]')
    en.update(qt_rel_plus=' (+',qt_rel_open=' (')
    for k in zh:
        if '[QtRelOpen' in zh[k]:en[k]=zh[k].replace('）',')')
        if k.startswith('qt_mc_row') or k=='qt_mc_body':
            en[k]=(zh[k].replace('对方已消失','Empire no longer exists').replace('剩余 ','')
                   .replace(' 期',' payments left').replace('每月提供：','Monthly offer: ')
                   .replace('每月获得：','Monthly receipt: '))
    for i, label in enumerate(('Instant','10 years','20 years','30 years')):
        for state in (0,1):en[f'qt_ui_period{i}_{state}']=label
    for i,label in enumerate(('Offer expired','Offer refused','Insufficient resources',
                              'View only','Monthly limit reached','Insufficient resources or storage'),1):
        en[f'qt_block_{i}']=('§L' if i==4 else '§R')+label+'§!'
    for side in 'gr':
        for r in b.RES:
            key=f'qt_ui_{side}_{r}_v1'
            en[key]=zh[key].replace('无市价','No price')
    for field,label in [('sell','Market sale'),('buy','Market cost'),('net','Difference')]:
        key='qt_ui_'+field
        en[key]=label+'    '+zh[key].split('    ',1)[1]
    for key in ['qt_contact_text','qt_card_Demand']+[f'qt_tip{i}' for i in range(1,b.LIMIT+1)]:
        en[key]=(zh[key].replace('我方总计提供：','Our Offer Total: ')
                 .replace('对方总计提供：','Their Offer Total: ')
                 .replace('我方提供：','Our Offer: ').replace('我方要求：','Our Demands: ')
                 .replace('：',': '))
    assert en.keys()==zh.keys()
    for key,text in en.items():
        if re.search('[\u3400-\u9fff]',text):raise ValueError(f'Missing English translation: {key}')
    return en
