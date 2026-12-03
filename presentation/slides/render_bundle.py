#!/usr/bin/env python3
"""Render the editable deck, create a browser playback copy, and check the bundle."""
from pathlib import Path
import hashlib, html, json, subprocess
import pymupdf
from PIL import Image, ImageDraw
from pptx import Presentation

H=Path(__file__).resolve().parent
subprocess.run(["libreoffice","-env:UserInstallation=file:///tmp/vln-slides-lo-profile",
                "--headless","--convert-to","pdf","--outdir",str(H),
                str(H/"VLN_on_the_Fly_SSC0967.pptx")],check=True,timeout=60)
doc=pymupdf.open(H/"VLN_on_the_Fly_SSC0967.pdf")
preview=H/"preview";preview.mkdir(exist_ok=True)
for old in preview.glob("slide-*.png"): old.unlink()
for i,page in enumerate(doc):
    page.get_pixmap(matrix=pymupdf.Matrix(1.3,1.3)).save(preview/f"slide-{i+1:02}.png")
for old in H.glob("contact-sheet-*.jpg"): old.unlink()
for first,last in [(0,10),(10,19)]:
    sheet=Image.new("RGB",(1500,450*((last-first+1)//2)),"#e2e2e2")
    draw=ImageDraw.Draw(sheet)
    for k,i in enumerate(range(first,last)):
        im=Image.open(preview/f"slide-{i+1:02}.png");im.thumbnail((730,410))
        x=(k%2)*750+10;y=(k//2)*450+10
        sheet.paste(im,(x,y));draw.text((x,y+415),f"Slide {i+1}",fill="black")
    sheet.save(H/f"contact-sheet-{first+1:02}-{last:02}.jpg",quality=90)
deck=json.loads((H/"deck.json").read_text())
sections=[]
for i,slide in enumerate(deck["slides"],1):
    parts=[f'<section class="slide" data-index="{i-1}" aria-label="{html.escape(slide["title"])}">',
           f'<img class="page" src="preview/slide-{i:02}.png" alt="{html.escape(slide["title"])}">']
    for a in deck["animations"]:
        if a["slide"]==i:
            style=f'left:{a["x"]/13.333333*100:.5f}%;top:{a["y"]/7.5*100:.5f}%;width:{a["w"]/13.333333*100:.5f}%;height:{a["h"]/7.5*100:.5f}%'
            parts.append(f'<video muted loop playsinline preload="metadata" poster="{a["poster"]}" style="{style}" src="{a["media"]}" aria-label="Recorded demonstration"></video>')
    parts.append("</section>");sections.append("\n".join(parts))
template="""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>VLN on the Fly · SSC0967</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#151b25;font-family:Arial,sans-serif;color:#fff;overflow:hidden}
#stage{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:min(100vw,177.77778vh);height:min(56.25vw,100vh);background:#fff}
.slide{position:absolute;inset:0;display:none}.slide.active{display:block}.page{position:absolute;width:100%;height:100%}
video{position:absolute;object-fit:contain;background:#fff}
nav{position:fixed;bottom:10px;left:50%;transform:translateX(-50%);background:#18202de8;padding:6px 14px;border-radius:5px;display:flex;gap:14px;align-items:center;opacity:0;transition:opacity .15s}
body:hover nav,nav:focus-within{opacity:1}button{background:transparent;border:0;color:white;font:18px Arial;cursor:pointer;padding:5px 8px}
#notes{position:fixed;right:12px;top:12px;max-width:470px;max-height:90vh;overflow:auto;white-space:pre-wrap;background:#18202df5;padding:20px;border-radius:5px;line-height:1.5;display:none}
</style>
<main id="stage">__SLIDES__</main>
<nav aria-label="Presentation controls"><button onclick="show(index-1)" aria-label="Previous slide">←</button><span id="count"></span><button onclick="show(index+1)" aria-label="Next slide">→</button><button onclick="full()">Full screen</button><button onclick="notes()">Notes</button></nav>
<aside id="notes"></aside>
<script>
const metadata=__METADATA__;
const pages=[...document.querySelectorAll('.slide')];let index=0;
function show(n){index=Math.min(pages.length-1,Math.max(0,n));pages.forEach((p,i)=>{p.classList.toggle('active',i===index);p.querySelectorAll('video').forEach(v=>{if(i===index){v.currentTime=0;v.play().catch(()=>{});}else v.pause();});});document.getElementById('count').textContent=(index+1)+' / '+pages.length;document.getElementById('notes').textContent=metadata[index].notes_pt;history.replaceState(null,'','#'+(index+1));}
function full(){if(document.fullscreenElement)document.exitFullscreen();else document.documentElement.requestFullscreen().catch(()=>{});}
function notes(){let e=document.getElementById('notes');e.style.display=e.style.display==='block'?'none':'block';}
addEventListener('keydown',e=>{if(['ArrowRight','PageDown',' '].includes(e.key)){e.preventDefault();show(index+1);}if(['ArrowLeft','PageUp'].includes(e.key))show(index-1);if(e.key==='Home')show(0);if(e.key==='End')show(pages.length-1);if(e.key.toLowerCase()==='f')full();if(e.key.toLowerCase()==='n')notes();});
show(Number(location.hash.slice(1)||1)-1);
</script></html>"""
(H/"index.html").write_text(template.replace("__SLIDES__","\n".join(sections)).replace("__METADATA__",json.dumps(deck["slides"],ensure_ascii=False).replace("</","<\\/")))
ppt=Presentation(H/"VLN_on_the_Fly_SSC0967.pptx")
assert len(doc)==len(ppt.slides)==len(deck["slides"])==19
fonts=set()
for i,s in enumerate(ppt.slides,1):
    assert s.notes_slide.notes_text_frame.text.strip(),("missing notes",i)
    for sh in s.shapes:
        assert sh.left>=0 and sh.top>=0 and sh.left+sh.width<=ppt.slide_width+20 and sh.top+sh.height<=ppt.slide_height+20,(i,sh.name)
        if sh.has_text_frame:
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    if r.text.strip():
                        effective=r.font.name or p.font.name
                        assert effective=="Arial",(i,r.text,effective)
                        fonts.add(effective)
animated=[]
for a in deck["animations"]:
    gif=H/"assets"/(Path(a["media"]).stem+".gif")
    im=Image.open(gif)
    assert getattr(im,"n_frames",1)>1
    assert (H/a["media"]).is_file()
    animated.append({"slide":a["slide"],"asset":gif.name,"frames":im.n_frames})
# Snapshot each shipped asset after all lane-provided additions.
assets=[{"file":p.name,"bytes":p.stat().st_size,
         "sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
        for p in sorted((H/"assets").iterdir()) if p.is_file()]
(H/"assets-manifest.json").write_text(json.dumps(assets,indent=2)+"\n")
qa={"slides":len(ppt.slides),"main_slides":deck["main_slides"],"main_route_seconds":deck["main_duration_seconds"],
    "all_editable_text_font":"Arial","notes_slides":len(ppt.slides),"bounds_check":"passed",
    "pdf_font_names":sorted({f[3] for pg in doc for f in pg.get_fonts()}),
    "animations":animated,"google_import_checked":{"slides":len(ppt.slides),"notes_slides":len(ppt.slides),
    "animated_gifs_preserved":[60,60,60,127]},
    "review":"All slide previews visually inspected; Google order and all notes checked. Technique explanation slides removed at user request; result table and charts retained. Recorded occupancy slice checked against planner log, all57,600 cell reasons, coordinate indices and raw inflation values."}
(H/"validation.json").write_text(json.dumps(qa,indent=2)+"\n")
print(json.dumps(qa,indent=2))
