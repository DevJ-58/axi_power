"""Animations natives PowerPoint : entrées enchaînées, révélations au clic,
rotation lente et flottement des objets 3D, lecture vidéo (repris de la compétence, seve/anim.py)."""
from lxml import etree
from pptx.oxml.ns import qn
P='http://schemas.openxmlformats.org/presentationml/2006/main'
def timing(slide,groups,spin=None,float_=None,video=None):
    """groups : liste d'étapes ; la 1re part seule, les suivantes au clic. étape = [(spid,type,effet,delai)]"""
    n=[2];bld={}
    def i():n[0]+=1;return n[0]
    def tgt(s):return f'<p:tgtEl><p:spTgt spid="{s}"/></p:tgtEl>'
    def vis(s):return f'<p:set><p:cBhvr><p:cTn id="{i()}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>{tgt(s)}<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>'
    def fx(s,f,d):return f'<p:animEffect transition="in" filter="{f}"><p:cBhvr><p:cTn id="{i()}" dur="{d}"/>{tgt(s)}</p:cBhvr></p:animEffect>'
    def prop(s,a,v0,d):return f'<p:anim calcmode="lin" valueType="num"><p:cBhvr additive="base"><p:cTn id="{i()}" dur="{d}" decel="100000" fill="hold"/>{tgt(s)}<p:attrNameLst><p:attrName>{a}</p:attrName></p:attrNameLst></p:cBhvr><p:tavLst><p:tav tm="0"><p:val><p:strVal val="{v0}"/></p:val></p:tav><p:tav tm="100000"><p:val><p:strVal val="#{a}"/></p:val></p:tav></p:tavLst></p:anim>'
    def effect(pid,cls,sub,node,delay,body,grp='grpId="0" ',extra=''):
        return lambda me:f'<p:par><p:cTn id="{me}" presetID="{pid}" presetClass="{cls}" presetSubtype="{sub}" {extra}fill="hold" {grp}nodeType="{node}"><p:stCondLst><p:cond delay="{delay}"/></p:stCondLst><p:childTnLst>{body()}</p:childTnLst></p:cTn></p:par>'
    steps=''
    allg=[list(g) for g in groups] or [[]]
    for k,g in enumerate(allg):
        outer,inner=i(),i();parts=''
        items=[]
        for s,kind,e,delay in g:
            if e=='wipe':items.append((22,'entr',8,delay,lambda s=s:vis(s)+fx(s,'wipe(left)',700),s,kind,''))
            elif e=='up':items.append((22,'entr',4,delay,lambda s=s:vis(s)+fx(s,'wipe(down)',900),s,kind,''))
            elif e=='rise':items.append((42,'entr',0,delay,lambda s=s:vis(s)+fx(s,'fade',700)+prop(s,'ppt_y','#ppt_y+.08',700),s,kind,''))
            elif e in('left','right','down'):
                at,v={'left':('ppt_x','#ppt_x-.18'),'right':('ppt_x','#ppt_x+.18'),'down':('ppt_y','#ppt_y-.14')}[e]
                items.append((2,'entr',{'left':8,'right':2,'down':1}[e],delay,lambda s=s,at=at,v=v:vis(s)+fx(s,'fade',600)+prop(s,at,v,800),s,kind,''))
            elif e=='zoom':items.append((23,'entr',16,delay,lambda s=s:vis(s)+fx(s,'fade',300)+prop(s,'ppt_w','0',650)+prop(s,'ppt_h','0',650),s,kind,''))
            else:items.append((10,'entr',0,delay,lambda s=s:vis(s)+fx(s,'fade',600),s,kind,''))
            bld[s]=kind
        if k==0:
            if video:items.append((1,'mediacall',0,0,lambda:f'<p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr><p:cTn id="{i()}" dur="{video[1]}" fill="hold"/>{tgt(video[0])}</p:cBhvr></p:cmd>',None,None,''))
            if spin:items.append((8,'emph',0,0,lambda:f'<p:animRot by="21600000"><p:cBhvr><p:cTn id="{i()}" dur="30000" fill="hold"/>{tgt(spin)}<p:attrNameLst><p:attrName>r</p:attrName></p:attrNameLst></p:cBhvr></p:animRot>',None,None,'repeatCount="indefinite" '))
            if float_:items.append((64,'path',0,0,lambda:f'<p:animMotion origin="layout" path="M 0 0 L 0 -0.03 E" pathEditMode="relative"><p:cBhvr><p:cTn id="{i()}" dur="3200" accel="50000" decel="50000" fill="hold"/>{tgt(float_)}<p:attrNameLst><p:attrName>ppt_x</p:attrName><p:attrName>ppt_y</p:attrName></p:attrNameLst></p:cBhvr></p:animMotion>',None,None,'repeatCount="indefinite" autoRev="1" '))
        for j,(pid,cls,sub,delay,body,s,kind,extra) in enumerate(items):
            node=('afterEffect' if k==0 else 'clickEffect') if j==0 else 'withEffect'
            me=i();parts+=effect(pid,cls,sub,node,delay,body,'grpId="0" ' if s else '',extra)(me)
        if not parts:continue
        start='<p:cond delay="indefinite"/>'+('<p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond>' if k==0 else '')
        steps+=f'<p:par><p:cTn id="{outer}" fill="hold"><p:stCondLst>{start}</p:stCondLst><p:childTnLst><p:par><p:cTn id="{inner}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>{parts}</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>'
    if not steps:return
    vn=f'<p:video><p:cMediaNode mute="1"><p:cTn id="{i()}" repeatCount="indefinite" fill="hold" display="0"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst></p:cTn>{tgt(video[0])}</p:cMediaNode></p:video>' if video else ''
    b=''.join(f'<p:bldGraphic spid="{s}" grpId="0"><p:bldAsOne/></p:bldGraphic>' if k in('chart','table') else f'<p:bldP spid="{s}" grpId="0"{" animBg=\"1\"" if k=="shape" else ""}/>' for s,k in bld.items() if k!='pic')
    b=f'<p:bldLst>{b}</p:bldLst>' if b else ''
    x=f'<p:timing xmlns:p="{P}"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst><p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>{steps}</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst><p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>{vn}</p:childTnLst></p:cTn></p:par></p:tnLst>{b}</p:timing>'
    for old in slide._element.findall(qn('p:timing')):slide._element.remove(old)
    slide._element.append(etree.fromstring(x))
