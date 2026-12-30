"""Auto Layout 引擎（学 Figma/Penpot flex 思路，自写）：row/col、gap、padding、
justify/align、wrap、hug/fill、约束缩放、导出 CSS。元素为 core 的 dict（x/y/w/h）。"""
import copy
JUSTIFY=("start","center","end","space-between","space-around")
ALIGN=("start","center","end","stretch")
def layout(items,x=0,y=0,width=None,height=None,direction="row",gap=16,padding=0,
           justify="start",align="start",wrap=False):
    """返回新元素列表（深拷贝，坐标已排）。width/height=None 表示 hug（贴合内容）。"""
    if direction not in ("row","col"): raise ValueError("direction 须 row/col")
    if justify not in JUSTIFY: raise ValueError(f"justify 可选 {JUSTIFY}")
    if align not in ALIGN: raise ValueError(f"align 可选 {ALIGN}")
    els=[copy.deepcopy(e) for e in items]; row=direction=="row"
    pad=padding if isinstance(padding,(int,float)) else 0
    pt,pr,pb,pl=(pad,pad,pad,pad) if not isinstance(padding,(list,tuple)) else (
        padding*4)[:4] if len(padding)==1 else (padding[0],padding[1],padding[0],padding[1]) if len(padding)==2 else tuple(padding)
    main=lambda e:e["w"] if row else e["h"]; cross=lambda e:e["h"] if row else e["w"]
    # wrap 分行
    lines=[[]]; limit=(width-pl-pr) if row and width else (height-pt-pb) if not row and height else None
    for e in els:
        cur=lines[-1]
        used=sum(main(i) for i in cur)+gap*len(cur)
        if wrap and limit and cur and used+main(e)>limit: lines.append([e])
        else: cur.append(e)
    content_main=max((sum(main(i) for i in ln)+gap*(len(ln)-1) if ln else 0) for ln in lines)
    content_cross=sum(max((cross(i) for i in ln),default=0) for ln in lines)+gap*(len(lines)-1)
    W=width if width is not None else (content_main+pl+pr if row else content_cross+pl+pr)
    H=height if height is not None else (content_cross+pt+pb if row else content_main+pt+pb)
    avail_main=(W-pl-pr) if row else (H-pt-pb)
    cross_pos=(y+pt) if row else (x+pl)
    for ln in lines:
        line_cross=max((cross(i) for i in ln),default=0)
        # fill: 主轴均分剩余
        fills=[i for i in ln if i.get("layout_sizing")=="fill"]
        fixed=sum(main(i) for i in ln if i not in fills)+gap*(len(ln)-1 if ln else 0)
        if fills:
            each=max(0,(avail_main-fixed)/len(fills))
            for i in fills: i["w" if row else "h"]=each
        total=sum(main(i) for i in ln)+gap*(len(ln)-1 if ln else 0)
        extra=max(0,avail_main-total)
        if justify=="center": start=extra/2; between=gap
        elif justify=="end": start=extra; between=gap
        elif justify=="space-between" and len(ln)>1: start=0; between=gap+extra/(len(ln)-1)
        elif justify=="space-around" and ln: start=extra/(len(ln)*2); between=gap+extra/len(ln)
        else: start=0; between=gap
        pos=((x+pl) if row else (y+pt))+start
        for e in ln:
            if align=="stretch": e["h" if row else "w"]=line_cross
            off=0 if align in("start","stretch") else (line_cross-cross(e))/2 if align=="center" else line_cross-cross(e)
            if row: e["x"],e["y"]=pos,cross_pos+off
            else: e["y"],e["x"]=pos,cross_pos+off
            pos+=main(e)+between
        cross_pos+=line_cross+gap
    return {"elements":els,"width":W,"height":H,"lines":len(lines)}
def apply_constraints(elements,old_w,old_h,new_w,new_h):
    """约束缩放（学 Figma constraints）：元素 constraint_x/y in left/right/center/stretch/scale。"""
    out=[]
    for e0 in elements:
        e=copy.deepcopy(e0)
        for axis,old,new in (("x",old_w,new_w),("y",old_h,new_h)):
            size="w" if axis=="x" else "h"; c=e.get(f"constraint_{axis}","left"); d=new-old
            if c=="right": e[axis]+=d
            elif c=="center": e[axis]+=d/2
            elif c=="stretch": e[size]=max(0,e[size]+d)
            elif c=="scale" and old: e[axis]*=new/old; e[size]*=new/old
            elif c!="left": raise ValueError(f"未知约束 {c}")
        out.append(e)
    return out
def to_css(direction="row",gap=16,padding=0,justify="start",align="start",wrap=False,selector=".puppy-layout"):
    jm={"start":"flex-start","center":"center","end":"flex-end","space-between":"space-between","space-around":"space-around"}
    am={"start":"flex-start","center":"center","end":"flex-end","stretch":"stretch"}
    pad=f"{padding}px" if isinstance(padding,(int,float)) else " ".join(f"{p}px" for p in padding)
    return (f"{selector} {{ display:flex; flex-direction:{'row' if direction=='row' else 'column'}; "
            f"gap:{gap}px; padding:{pad}; justify-content:{jm[justify]}; align-items:{am[align]};"
            f"{' flex-wrap:wrap;' if wrap else ''} }}")
