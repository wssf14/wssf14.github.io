"""Close-only market context, sector participation and auction watch order."""
from math import ceil

def environment(d,ctx):
    mood=d['phase']
    up=d['mood'][-1]
    prev=d['mood'][-2]
    breadth=up['up']>prev['up'] and (up.get('advance') or 0)>(prev.get('advance') or 0)
    rate=d['advanced']/d['prev'] if d['prev'] else None
    positive=(d.get('premium') or 0)>0 and (rate is None or rate>=.2)
    red=ctx.get('deflow')
    surplus=(ctx.get('spread') or 0)>0 and (ctx.get('div') or [0])[-1]>0
    shelter=bool(surplus and (any(g['shelter'] for g in d['groups']) or
        (red and ctx['flow'][red][0]>0)) and (d['mode']=='防守' or (ctx.get('wide') or [0])[-1]<0))
    buying=[g['g'] for g in d['groups'] if g['ns'][-1]>=3 and g['ns'][-1]>g['ns'][-2]
            and g['strong']>=2 and g['flowSupport']>0]
    spreading=(mood in ('发酵','回暖','冰点后回暖') and positive and breadth and not shelter)
    strong=[g['g'] for g in d['groups'] if g['resilient']]
    focus=[g['g'] for g in d['groups'] if g['focused']]
    if shelter:
        flow='防守方向相对走强'
        why='红利上涨且跑赢沪深300，防守方向也有正净额。先核对防守板块中军和前排，留意进攻方向能否重新扩散。'
    elif strong or focus:
        flow='主线分歧' if strong else '核心待验证'
        why=(('、'.join(strong)+'的涨停占比保持稳定或上升，连板梯队和昨日封板股收益仍有支撑。') if strong else '')+(('、'.join(focus)+'封板集中，相关概念资金净流入，仍需验证是否有新股跟进。') if focus else '')
    elif buying:
        flow='多板块扩散' if spreading and len(buying)>=2 else '局部回流'
        why='、'.join(buying[:3])+'封板增多且相关概念录得净流入。'+('赚钱效应改善，可比较低位接力。' if spreading else '资金集中在部分方向，后排仍需独立验证。')
    elif not ctx.get('flow'):
        flow='资金缺少验证'
        why='缺少同日概念净额，先比较昨日封板股表现和今日梯队。'
    else:
        flow='轮动方向待核'
        why='未发现封板扩张与相关概念净流入同时出现的活跃方向。'
    if d['mode']=='防守':
        plan='先看核心承接'
        path='原龙头与中军先止跌，再比较有资金配合的前排。跌停未收窄前，普通后排暂缓。'
    elif shelter:
        plan='防守方向优先核对'
        path='先核对防守中军的相对强弱，进攻题材要看到前排与后排同步转强。'
    elif mood in ('弱市局部修复','弱市分歧'):
        plan='核对主线前排'
        path=d['outlook']+'若板块高标走弱、中军失去承接，降低后排预期。'
    elif mood=='高潮候选':
        plan='先防高位兑现'
        path='观察龙头能否带动中军，尾部集中补涨时降低后排排序。'
    elif spreading:
        plan='从核心看向低位补涨'
        path='先核对龙头溢价。若中军放量守住均价、首板开始晋级，再扩大到有分支带动的低位后排。'
    elif mood in ('回暖','冰点后回暖','发酵'):
        plan='先看修复前排'
        path='市场回升，昨日涨停股溢价与晋级尚未同步改善。优先验证率先转强的个股。'
    else:
        plan='分歧期看辨识度'
        path='比较龙头、中军与率先回封的前排。若只有单股拉升，跟风股继续等确认。'
    return dict(flow=flow,why=why,plan=plan,path=path,shelter=shelter,spread=spreading,
                risk=d['mode']=='防守',fragile=mood in ('弱市局部修复','弱市分歧'),late=mood in ('高潮候选','数据待核'))

def sector(g,env):
    before,n=g['ns'][-2:]
    fund=g['flowSupport']
    carry=g['carry']
    fading=(n<before and not (g['resilient'] or g['focused'])) or g['scene'] in ('退潮','休整','降温') or (g['drain'] and fund<=0)
    positive=(fund>0 or carry>0) and fund>=0 and carry>=0
    broad=(n>=4 and n>=before and g['strong']>=2 and (g['k'] or n>before))
    opened=bool(env['spread'] and broad and positive and not fading and not g['drain'])
    defensive=bool(env['shelter'] and g['shelter'])
    if defensive:
        stance,guide='防守观察','先看中军相对强度，防守净额转弱时下调。'
    elif g['resilient']:
        stance,guide='主线前排','比较二板首封和回封速度，后排仍要等高标和中军确认。'
    elif g['focused']:
        stance,guide='看高度代表','样本较少。先看板块最高股能否带出新首板，资金净额只作旁证。'
    elif fading or (fund<0 and carry<0):
        stance,guide='等核心修复','先等原高标止跌和中军企稳，单只首板回封不够。'
    elif opened:
        stance,guide='可看补涨','先看前排晋级，再比较有分支共振的低位换手股。'
    elif n<3:
        stance,guide='梯队偏薄','先等新增首板或连板补位，不把小样本中军当作板块核心。'
    elif g['scene']=='新题材试探':
        stance,guide='首板试探','先核对最早封住的首板，等走出二板再看持续性。'
    elif not positive:
        stance,guide='等资金验证','先比较前排和中军，观察昨日涨停股能否转强。'
    else:
        stance,guide='前排优先','先看前排与中军能否同步走强，后排等待市场情绪改善。'
    return dict(stance=stance,guide=guide,opened=opened,positive=positive,
                defensive=defensive,fading=fading,wide=n>=3)

def identity(r,g,peers):
    # Use all stock types for peer comparisons. Ties at the same minute share a rank.
    first=[x for x in peers if x['h']==1 and not x.get('limitNote')]
    top=max([x.get('closingRun',x['h']) for x in peers]+[0])
    rank=1+sum(x['f']<r['f'] for x in first)
    early=(r['h']==1 and len(first)>=2 and rank<=ceil(len(first)/3) and
           '09:25'<=r['f']<='10:00' and r['end'] and r['end']<='10:30')
    run=r.get('closingRun',r['h'])
    same=[x for x in peers if x['h']==2]
    if run==2 and run<top and len(same)>=2 and r['f']==min(x['f'] for x in same) and r['f']<='10:00' and r['end']<='10:15':
        role,why='二板前排',r['f']+' 首封，同题材二板中最早，上方有 '+str(top)+' 板'
    elif run>=2 and run==top:
        role='高度龙头候选' if len(peers)>=3 else '小梯队高标'
        why=str(run)+' 板，处于板块最高梯队'
    elif run>=2:
        role,why='中位连板',str(run)+' 板，上方还有 '+str(top)+' 板'
    elif len(peers)==1:
        role,why='独立首板','同题材没有其他封板股'
    elif len(peers)<3:
        role,why='小梯队首板','仅两只封板，缺少梯队验证'
    elif r['n']==g['mid'] and r.get('amt'):
        role,why='中军候选','池内除高度代表外，封板股成交额居首'
    elif early:
        role,why='主动前排',r['f']+' 首封，处在首板前 1/3，10:30 前封住'
    else:
        role,why='跟随首板',r['f']+' 首封，未同时满足前排时序与回封条件'
    if r['h']==1 and first:why+='（首封第 '+str(rank)+' / '+str(len(first))+'）'
    return role,why

def decide(r,g,env):
    a=g['access']
    role=r['seat']
    core=role in ('二板前排','高度龙头候选','中军候选','主动前排')
    branch=next((b['name'] for b in g['branches'] if r['n'] in b['names'] and len(b['names'])>=2 and len(b['names'])>b['prev']),None)
    relay=bool(r.get('handoff',{}).get('bonus'))
    extended=r['excess']
    low=r['lowBase'] and not extended
    quality=low and 3<=r['turn']<25 and r['end']<='11:00' and r['v5']>=1.2
    reason=a['guide']
    if r['lunch']:
        band=1 if a['positive'] and not a['fading'] and a['wide'] else 2
        reason='午后开盘五分钟内首封，保留观察。次日若竞价弱于前排或开盘失守昨收，取消转强预期。'
    elif r['mild']:
        band=1 if a['positive'] and not a['fading'] else 2
        reason='早盘二板较昨天温和放量，达到前五日均量。需竞价量能与同题材前排配合。'
    elif r['h']==2 and g['resilient']:
        if core and low and not (env['risk'] or env['late'] or env['shelter']) and g['flowSupport']>0 and r['end']<='10:15':
            band=0
            reason='板块连板梯队有支撑，二板靠前。核对上方高标与中军，若前排低开走弱则降级。'
        else:
            band=1
            reason='板块仍有承接。'+('位置偏高，先看换手后能否守住均价。' if r['position']=='高位' else '先看高标能否稳住，同梯队有无溢价。')
    elif role=='小梯队高标' and g['focused']:
        band=1
        reason='同题材高度领先，昨日涨停股整体有溢价。相关概念净流入，但封板样本少，先等新增首板跟上。'
    elif role=='跟随首板':
        if a['opened'] and quality and (branch or relay):
            band=0
            reason=(branch+'分支有多只封板' if branch else '原龙头断板后板块仍有承接')+'，低位放量且上午封住，等前排晋级验证。'
        elif a['opened'] and low:
            band,reason=1,'板块可以扩散，但这只缺少分支带动或换手验证。'
        elif env['risk'] or env['late'] or a['fading'] or env['shelter']:
            band,reason=2,'跟随首板容易受前排回落影响，先等亏钱效应收窄、板块继续扩散。'
        else:
            band,reason=1,'先看前排晋级与中军承接，再核对低位首板。'
    elif role in ('小梯队首板','小梯队高标','独立首板'):
        band=2 if a['fading'] or extended or (env['risk'] and not a['positive']) else 1
        reason='板块封板不足三只，先等其他股票跟上。'
    elif role=='中位连板':
        band=0 if a['opened'] and low and g['k']>=2 else 2 if env['risk'] or a['fading'] else 1
        reason='中位股先看上方高标能否维持溢价，下方是否有首板补充。'
    elif a['fading'] or g['flowSupport']<0:
        band=2 if extended or not core else 1
        reason='板块收缩或资金净流出，先等高标和中军一起修复。'
    elif a['defensive']:
        band,reason=0,'防守风格和板块相对强度一致，先核对核心溢价。'
    elif env['shelter'] or env['late'] or not a['positive']:
        band=1
        reason='资金偏防守，先等进攻题材重新扩散。' if env['shelter'] else '等待板块溢价和资金方向确认。'
    elif env['risk'] and (not a['wide'] or g['strong']<2 or not (g['flowSupport']>0 and g['ns'][-1]>=g['ns'][-2])):
        band,reason=1,'防守期缺少板块放量与资金的同步验证。'
    else:
        band=0
        reason='只核对前排承接，若高开后中军走弱，降低预期。' if env['risk'] else '板块有支撑，先核对前排与中军是否同步。'
    if env['fragile'] and r['h']==1 and not (g['resilient'] or a['defensive'] or g['ns'][-1]>g['ns'][-2]):
        band=max(1,band)
    if env['fragile'] and not r['lunch'] and role in ('跟随首板','独立首板','小梯队首板') and not (a['opened'] or a['defensive'] or relay):
        band=2
        reason='市场广度仍弱，普通首板等前排确认和更多同题材晋级。'
    if r['accelerating']:
        reason='首封从昨日 '+r['priorSeal']+' 提前到 '+r['f']+'。'+reason
    if r['bursts']>=2 and not extended:
        reason+='两次放量，关注次日放量后能否守住均价。'
    if env['shelter'] and not a['defensive'] and band==0:
        band=1
    if extended:
        band=max(band,2 if env['risk'] and not core else 1)
        reason+=('前一板一字，成交基数偏低。' if r.get('prevFlat') else '两次放量且位置或换手偏高，留意兑现。' if r['bursts']>=2 else '巨量或换手偏高，留意兑现。')
    if r['h']==2 and r['position']=='高位' and r['bursts']>=2:
        role_points_risk=2
    else:
        role_points_risk=0
    if env['risk'] and r['position']=='高位':
        band=max(1,band)
        reason+='退潮期留意高位回撤。'
    r['tier']=['先看承接','等确认','暂缓'][band]
    r['decision']=reason
    # Sector heat is shared less by peripheral names. Price only breaks ties.
    weight=1 if core else .65 if (g['focused'] or g['resilient']) and r['h']==2 else .7 if a['opened'] and low else .28
    role_points={'高度龙头候选':2,'中军候选':1.5,'主动前排':2,'中位连板':.5,
                 '跟随首板':1 if a['opened'] and quality and (branch or relay) else -1}.get(role,0)
    if role=='二板前排':role_points+=2
    if role=='小梯队高标' and g['focused'] and not extended:role_points+=1.5
    if r['accelerating']:role_points+=1
    if r['lunch'] or r['mild']:role_points-=1
    if a['defensive'] and core:role_points+=2
    if env['shelter'] and not a['defensive']:role_points-=1
    r['contextScore']=round(r['contextScore']*weight+role_points-role_points_risk,2)
    r['priority']=round(r['score']+r['contextScore'],2)

def apply(d,ctx):
    env=d['playbook']=environment(d,ctx)
    by={g['g']:g for g in d['groups']}
    for name,g in by.items():
        g['access']=sector(g,env)
        peers=[x for x in d['rows'] if x['g']==name and (x['h'] or x.get('closingRun'))]
        top=sorted(peers,key=lambda x:(-x['closingRun'],x['f'],x['c']))
        g['access']['anchor']=top[0]['n'] if top else ''
        g['access']['closeOnly']=bool(top and top[0]['closingRun']!=top[0]['h'])
        for r in peers:
            r['seat'],r['seatWhy']=identity(r,g,peers)
            if r['watch']:decide(r,g,env)
    def key(r):
        return (['先看承接','等确认','暂缓'].index(r['tier']),-r['priority'],r['end'],r['f'],r['cap']>=100,r['px'],r['c'])
    ranked=sorted((r for r in d['rows'] if r['watch']),key=key)
    env['counts']=[sum(r['tier']==t for r in ranked) for t in ('先看承接','等确认','暂缓')]
    print('PLAYBOOK',env['plan'],env['flow'],env['counts'])
    return ranked
