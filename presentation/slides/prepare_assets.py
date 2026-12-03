#!/usr/bin/env python3
"""Collect existing evidence; create presentation assets without running inference."""
from pathlib import Path
import io, json, math, shutil, subprocess, sys, urllib.request, zipfile, gzip, hashlib
import numpy as np
from PIL import Image, ImageDraw
import pymupdf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ASSETS = HERE / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)
WP = ROOT / "data/waypoint-eval"
BLUE = "#0b3d91"
LIGHT = "#5b9bd5"
FONT = Path.home() / ".config/Ultralytics/Arial.ttf"
if FONT.exists():
    font_manager.fontManager.addfont(str(FONT))
plt.rcParams.update({"font.family": "Arial", "font.size": 15,
                     "axes.spines.top": False, "axes.spines.right": False})

def clean_json(x):
    if isinstance(x, dict):
        return {k: clean_json(v) for k, v in x.items()}
    if isinstance(x, list):
        return [clean_json(v) for v in x]
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return x

def write_json(path, value):
    path.write_text(json.dumps(clean_json(value), indent=2, ensure_ascii=False) + "\n")

def ffmpeg(args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-y", *args],
                   check=True, timeout=120)

def media(src, name, start=0, duration=None, fps=10, colors=128, width=480, crf=24):
    dst = ASSETS / (name + ".mp4")
    args = ["-ss", str(start), "-i", str(src)]
    if duration:
        args += ["-t", str(duration)]
    ffmpeg(args + ["-vf", f"scale={width}:-2", "-c:v", "libx264", "-crf", str(crf),
                  "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", str(dst)])
    gif = ASSETS / (name + ".gif")
    ffmpeg(["-i", str(dst), "-filter_complex",
            f"[0:v]fps={fps},scale=480:-1,split[a][b];[a]palettegen=max_colors={colors}[p];[b][p]paletteuse=dither=bayer:bayer_scale=3",
            "-loop", "0", str(gif)])
    poster = ASSETS / (name + "-poster.png")
    ffmpeg(["-ss", "1", "-i", str(dst), "-frames:v", "1", str(poster)])

paper = Path("/tmp/vln-slides-paper.pdf")
if not paper.exists():
    paper.write_bytes(urllib.request.urlopen("https://arxiv.org/pdf/2609.20191", timeout=40).read())
pdf = pymupdf.open(paper)
crops = {
    "paper-hero.png": (0, (315, 179.7, 558, 333.5)),
    "paper-stack.png": (2, (54, 51, 558, 245)),
    "paper-grounding.png": (4, (104.4, 54, 507.7, 204.5)),
    "paper-planned-flown.png": (5, (63, 61, 288, 265)),
}
for name, (page, rect) in crops.items():
    pdf[page].get_pixmap(matrix=pymupdf.Matrix(4, 4),
                         clip=pymupdf.Rect(rect)).save(ASSETS / name)
for name in ["setup_open.png", "setup_clutter.png", "slider_bin.png", "slider_chair.png"]:
    target = ASSETS / ("paper-" + name)
    if not target.exists():
        target.write_bytes(urllib.request.urlopen(
            "https://vln-on-the-fly.github.io/assets/" + name, timeout=30).read())
# Remove the existing instruction banner from the two project-page pictures.
# This is a crop only; the scientific image and grid are unchanged.
for name in ["bin", "chair"]:
    image = Image.open(ASSETS / ("paper-slider_" + name + ".png"))
    image.crop((0, 0, image.width, int(image.height * .87))).save(ASSETS / ("paper-task-" + name + ".png"))

rows = json.loads((WP / "waypoint-metrics.json").read_text())
assert len([r for r in rows if "key" in r]) == 10
for r in rows:
    if "key" in r:
        assert r["cases"] == 67 and r["latency_source"] == "controlled re-run"
snapshot = {
    "paper": "https://arxiv.org/pdf/2609.20191",
    "branch": "tartanair-replay-ablation",
    "cases": 67, "environments": 2, "semantic_classes": 18,
    "rows": rows,
    "paired_tests": json.loads((WP / "paired-tests.json").read_text()),
    "latency": {"cases_per_config": 12, "warmups": 1, "repeats": 1,
                "device": "RTX A2000 12 GB", "gpu": 1,
                "scope": "preprocessing plus generation; loading excluded",
                "background_load": "Other laboratory workloads remained active."},
    "clips": {},
}
for name in ["waypoint-pareto-clean", "waypoint-pareto-vram-clean", "waypoint-sr1m-clean"]:
    for ext in ["png", "svg"]:
        shutil.copy2(WP / (name + "." + ext), ASSETS / (name + "." + ext))
shutil.copy2(WP / "technique-table.csv", HERE / "results.csv")
shutil.copy2(WP / "examples-4b-int4.png", ASSETS / "examples-4b-int4.png")
for clip in ["diner-seat", "house-fridge", "house-bed"]:
    data = json.loads((WP / "clips" / clip / "4b-int4-frames.json").read_text())
    snapshot["clips"][clip] = {k: v for k, v in data.items() if k != "per_frame"}
    oracle = WP / "clips" / clip / "oracle-frames.json"
    if oracle.exists():
        od = json.loads(oracle.read_text())
        snapshot["clips"][clip]["oracle_sr_1m"] = od.get("sr_1m")
    media(WP / "clips" / clip / "4b-int4.mp4", clip)

# An already recorded simplified closed-loop diagnostic, with scripted grounding.
media(ROOT / "data/presentation/mujoco-room-planner.mp4", "scripted-simulation", start=2, duration=8)
media(ROOT / "data/presentation/living-room-turn.mp4", "living-turn", fps=12, colors=192, width=640, crf=20)
# Reconstructed house, real recorded simulated planner trajectory; frames between captured poses are interpolated.
media(ROOT / "data/presentation/living-room-turn.mp4", "living-turn")
shutil.copy2(ROOT / "data/presentation/living-room-selected-sofa.png",
             ASSETS / "scripted-sofa.png")
sim = json.loads((ROOT / "data/mujoco/pipeline-smoke/result.json").read_text())
snapshot["simulation"] = {"events": sim["events"], "goals": sim.get("goals"),
                           "contacts": sim.get("contacts"), "frames": sim["frames"],
                           "scope": "Scripted CENTER; force-controlled sphere; no VLM or quadrotor."}
turn = json.loads((ROOT / "data/mujoco/living-p000-yaw2/result.json").read_text())
snapshot["living_turn"] = {"events":turn["events"],"goals":turn["goals"],"final_position":turn["trace"][-1]["position"],"source_camera_poses":turn["frames"],"experimental_yaw_controller":True,"scope":turn["method"],"video":"Interpolated rerender; not new sensor observations."}
rejected = json.loads((ROOT / "data/mujoco/living-map-reason/result.json").read_text())
snapshot["simulation_rejection"] = {"events": rejected["events"], "goals": rejected["goals"],
                                    "selected_surfaces": rejected.get("selected_surfaces")}

# Fixed, traceable example for the image-to-local-geometry slide.
cases = {c["id"]: c for c in map(json.loads,
    (ROOT / "data/tartanair/pilot/manifest.jsonl").read_text().splitlines())}
cid = "ArchVizTinyHouseDay_P006_000065_sink"
case = cases[cid]
per = json.loads((WP / "waypoint-per-case.json").read_text())
cells = json.loads((WP / "cell-errors.json").read_text())
cell = per[cid]["4b-int4"]["cell"]
goal = np.array(cells[cid][cell][0])
folder = ROOT / "data/tartanair/raw" / case["environment"] / "Data_easy"
base = case["environment"] + "/Data_easy/" + case["trajectory"]
frame = int(Path(case["mask_path"]).name[:6])
with zipfile.ZipFile(folder / "seg_lcam_front.zip") as z:
    seg = np.array(Image.open(io.BytesIO(z.read(f"{base}/seg_lcam_front/{frame:06d}_lcam_front_seg.png"))))
import cv2
with zipfile.ZipFile(folder / "depth_lcam_front.zip") as z:
    raw = z.read(f"{base}/depth_lcam_front/{frame:06d}_lcam_front_depth.png")
depth = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_UNCHANGED).view("<f4").squeeze()
v,u = np.indices(depth.shape)
points = np.stack(((u-320)*depth/320, (v-320)*depth/320, depth), -1)
mask = seg == case["semantic_class_id"]
target = points[mask & np.isfinite(depth) & (depth > 0)]
nearest = target[np.argmin(((target-goal)**2).sum(1))]
image = Image.open(ROOT / "data/tartanair/pilot" / case["image"]).convert("RGB")
rgba = image.convert("RGBA")
shade = Image.new("RGBA", image.size)
d = ImageDraw.Draw(shade); rr, cc = divmod(cell, 3)
d.rectangle((cc*640/3,rr*640/3,(cc+1)*640/3,(rr+1)*640/3),fill=(11,61,145,48))
rgba = Image.alpha_composite(rgba,shade); d = ImageDraw.Draw(rgba)
for x in [640/3,1280/3]:
    d.line((x,0,x,640),fill="white",width=2);d.line((0,x,640,x),fill="white",width=2)
contours,_ = cv2.findContours(mask.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
for contour in contours:
    coords = [tuple(map(int,p[0])) for p in contour]
    if len(coords)>2:d.line(coords+[coords[0]],fill=(143,194,239),width=4)
gx,gy = 320+320*goal[0]/goal[2],320+320*goal[1]/goal[2]
d.ellipse((gx-10,gy-10,gx+10,gy+10),fill=BLUE,outline="white",width=3)
rgba.convert("RGB").save(ASSETS/"metric-grid.png")
cloud = points.reshape(-1,3)
cloud = cloud[np.isfinite(cloud).all(1)&(cloud[:,2]>.25)&(cloud[:,2]<4)]
fig,ax = plt.subplots(figsize=(5,4.5))
ax.scatter(cloud[::22,0],cloud[::22,2],s=1,c="#dce3eb",rasterized=True)
ax.scatter(target[::12,0],target[::12,2],s=3,c=LIGHT,alpha=.7,rasterized=True)
ax.plot([goal[0],nearest[0]],[goal[2],nearest[2]],c=BLUE,lw=2)
ax.plot([0,goal[0]],[0,goal[2]],c="#8a94a6",lw=1,ls="--")
ax.scatter([goal[0]],[goal[2]],s=100,c=BLUE,edgecolors="white",zorder=5)
ax.scatter([0],[0],marker="^",s=90,c=BLUE,zorder=5)
ax.set_aspect("equal");ax.set_xlim(-2.4,2.4);ax.set_ylim(-.1,4.1)
ax.set_xticks([-2,-1,0,1,2]);ax.set_yticks([0,1,2,3,4])
fig.tight_layout();fig.savefig(ASSETS/"metric-local-map.png",dpi=200);plt.close(fig)
snapshot["metric_example"] = {"id":cid,"target":case["target"],"cell":cell,
    "surface_camera_xyz_m":goal.tolist(),"nearest_object_point_xyz_m":nearest.tolist(),
    "error_m":float(np.linalg.norm(goal-nearest)),
    "note":"Top-down camera X/Z projection of observed depth points; not the planner occupancy grid."}

# Show the metric's tolerance with one stored, genuinely imperfect prediction.
clipdata=json.loads((WP/"clips/house-fridge/4b-int4-frames.json").read_text())
for frame_name, idx in [("fridge-nearby-surface",30),("fridge-miss",59)]:
    ffmpeg(["-ss",str(idx/10),"-i",str(WP/"clips/house-fridge/4b-int4.mp4"),
            "-frames:v","1",str(ASSETS/(frame_name+".png"))])
    snapshot[frame_name]=clipdata["per_frame"][idx]
map_log = (ROOT / "data/mujoco/living-map-reason/planner.log").read_text()
map_check = next(row.split("goal map check: ",1)[1].strip() for row in map_log.splitlines() if "goal map check: " in row)
assert map_check == "goal_blocked=1 start_blocked=0 goal_reason=1 start_reason=0", "Review changed map diagnostic before updating slide"
snapshot["simulation_rejection"].update(
    source_log="data/mujoco/living-map-reason/planner.log",
    raw_map_check=map_check,
    reason_code_definition="mira_vln_ego/src/grid_map.cpp occupancyDiagnostic: 0=free, 1=inflated obstacle",
    interpretation_limit="Partial reconstructed geometry may contain artifacts; this does not establish a physical obstacle or sofa inaccessibility.",
    slide_representation="Native text card of logged statuses; not an occupancy-map reconstruction.")
# Preserve the separate recorded occupancy-map repeat used in the rejection slide.
occ = ROOT / "data/mujoco/living-map-snapshot"
if (occ / "occupancy-metadata.json").exists():
    om = json.loads((occ / "occupancy-metadata.json").read_text())
    assert int(om["start_cell"]["occupancy_reason"]) == 0
    assert int(om["goal_cell"]["occupancy_reason"]) == 1
    archived = HERE / "occupancy"; archived.mkdir(exist_ok=True)
    (archived / "slice.csv.gz").write_bytes(gzip.compress((occ / "occupancy.csv").read_bytes(), mtime=0))
    shutil.copy2(occ / "occupancy-metadata.json", archived / "metadata.json")
    shutil.copy2(occ / "planner.log", archived / "planner.log")
    for ext in ["png", "svg"]:
        shutil.copy2(occ / ("occupancy-map-slide." + ext), ASSETS / ("rejected-goal-occupancy." + ext))
    snapshot["occupancy_repeat"] = {
        "provenance": om["provenance"], "diagnostic_commit": "3b6d369", "plot_commit": "5f72de6",
        "source_run": "data/mujoco/living-map-snapshot",
        "csv_sha256": hashlib.sha256((occ / "occupancy.csv").read_bytes()).hexdigest(),
        "slice": om["slice"], "start_xyz_m": om["start_xyz_m"], "goal_xyz_m": om["goal_xyz_m"],
        "start_cell": om["start_cell"], "goal_cell": om["goal_cell"],
        "plot_bounds_xy_m": om["plot_bounds_xy_m"], "display_category_mapping": om["display_category_mapping"],
        "colors": om["colors"], "slide_markers": {"triangle": "start", "X": "goal"}, "limitation": om["note"]}
write_json(HERE/"evidence.json", snapshot)

# Asset checksums and provenance make the committed deck independently reviewable.
import hashlib
manifest=[]
for p in sorted(ASSETS.iterdir()):
    if p.is_file():
        manifest.append({"file":p.name,"bytes":p.stat().st_size,
                         "sha256":hashlib.sha256(p.read_bytes()).hexdigest()})
write_json(HERE/"assets-manifest.json",manifest)
print("Prepared",len(manifest),"assets; no inference or simulation was launched.")
