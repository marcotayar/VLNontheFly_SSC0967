#!/usr/bin/env python3
"""Export the revised paper slides to structured Google Slides request batches."""
from pathlib import Path
import json, argparse
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
H=Path(__file__).resolve().parent
args=argparse.ArgumentParser(description=__doc__)
args.add_argument("--techniques",action="store_true",help="export current quantization, pruning and results slides")
args.add_argument("--rejection",action="store_true",help="export only the right-hand logged rejection card, preserving the left GIF")
opts=args.parse_args(); mode=opts.techniques; rejection=opts.rejection
OUT=H.parents[1]/("data/slides-google-v4" if rejection else "data/slides-google-v3" if mode else "data/slides-google-v2")
OUT.mkdir(parents=True,exist_ok=True)
P=Presentation(H/"VLN_on_the_Fly_SSC0967.pptx")
items=[(4,"p18","paper-grounding.png"),(5,"vln_projection_v2","paper-task-bin.png"),
       (6,"vln_motion_v2","paper-setup_clutter.png"),(8,"vln_clutter_v2","paper-planned-flown.png")]
if mode:
    items=[(13,"vln_quantization_v3",None),(14,"vln_pruning_v3",None),(15,"p9",None)]
if rejection:
    items=[(18,"p12",None)]
def rgb(c):
    return {"red":c[0]/255,"green":c[1]/255,"blue":c[2]/255}
def placement(sh):
    return {"size":{"width":{"magnitude":max(1,sh.width),"unit":"EMU"},
                    "height":{"magnitude":max(1,sh.height),"unit":"EMU"}},
            "transform":{"scaleX":1,"scaleY":1,"shearX":0,"shearY":0,
                         "translateX":sh.left,"translateY":sh.top,"unit":"EMU"}}
for num,pid,asset in items:
    req=[]
    if pid not in ("p18","p9","p12"):
        req.append({"createSlide":{"objectId":pid,"slideLayoutReference":{"predefinedLayout":"BLANK"}}})
    for i,sh in enumerate(P.slides[num-1].shapes):
        if rejection and (sh.left < 7*914400 or sh.top >= 7*914400): continue
        oid=f"v{4 if rejection else 3 if mode else 2}_{pid}_element_{i}"
        pos=placement(sh);pos["pageObjectId"]=pid
        if sh.shape_type==MSO_SHAPE_TYPE.PICTURE:
            req.append({"createImage":{"objectId":oid,"url":str(H/"assets"/asset),"elementProperties":pos}})
        elif sh.shape_type==MSO_SHAPE_TYPE.LINE:
            req.extend([{"createLine":{"objectId":oid,"lineCategory":"STRAIGHT","elementProperties":pos}},
                {"updateLineProperties":{"objectId":oid,"lineProperties":{
                    "lineFill":{"solidFill":{"color":{"rgbColor":rgb(sh.line.color.rgb)}}},
                    "weight":{"magnitude":sh.line.width.pt,"unit":"PT"}},
                    "fields":"lineFill,weight"}}])
        elif sh.has_text_frame and sh.text.strip():
            txt=sh.text.replace("\v","\n")
            if txt=="Mean":pos["size"]["width"]["magnitude"]=int(.95*914400)
            para=sh.text_frame.paragraphs[0];font=para.font
            req.extend([{"createShape":{"objectId":oid,"shapeType":"TEXT_BOX","elementProperties":pos}},
                {"insertText":{"objectId":oid,"text":txt,"insertionIndex":0}},
                {"updateTextStyle":{"objectId":oid,"textRange":{"type":"ALL"},"style":{
                    "fontFamily":"Arial","fontSize":{"magnitude":font.size.pt,"unit":"PT"},
                    "bold":bool(font.bold),"foregroundColor":{"opaqueColor":{"rgbColor":rgb(font.color.rgb)}}},
                    "fields":"fontFamily,fontSize,bold,foregroundColor"}},
                {"updateParagraphStyle":{"objectId":oid,"textRange":{"type":"ALL"},"style":{
                    "spaceAbove":{"magnitude":0,"unit":"PT"},"spaceBelow":{"magnitude":0,"unit":"PT"},
                    "lineSpacing":100,"alignment":{2:"CENTER",3:"END"}.get(para.alignment,"START")},
                    "fields":"spaceAbove,spaceBelow,lineSpacing,alignment"}}])
        else:
            req.extend([{"createShape":{"objectId":oid,"shapeType":"RECTANGLE","elementProperties":pos}},
                {"updateShapeProperties":{"objectId":oid,"shapeProperties":{
                    "shapeBackgroundFill":{"solidFill":{"color":{"rgbColor":rgb(sh.fill.fore_color.rgb)}}},
                    "outline":{"propertyState":"NOT_RENDERED"}},
                    "fields":"shapeBackgroundFill,outline"}}])
    d={"slide":num,"object_id":pid,"image":str(H/"assets"/asset) if asset else None,"requests":req}
    (OUT/(pid+".json")).write_text(json.dumps(d,ensure_ascii=False,indent=2)+"\n")
print("Wrote",len(items),"update batches to",OUT)
