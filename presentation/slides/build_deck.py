#!/usr/bin/env python3
"""Editable Arial/blue deck. Uses committed evidence/assets; never runs a model."""
from pathlib import Path
import json, math, html, re
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.xmlchemy import OxmlElement

HERE = Path(__file__).resolve().parent
A = HERE / "assets"
E = json.loads((HERE / "evidence.json").read_text())
ROWS = {r["key"]:r for r in E["rows"] if "key" in r}
BASE = {r["config"]:r for r in E["rows"] if "key" not in r}
P = Presentation()
P.slide_width, P.slide_height = Inches(13.333333), Inches(7.5)
P.core_properties.title = "VLN on the Fly — Embedded AI and Offline Model Reduction"
P.core_properties.author = "Matheus Hipolito Carvalho; Felipe Tommaselli; Marco Tayar"
P.core_properties.subject = "SSC0967 — 2026 — offline perception-to-target evaluation"
P.core_properties.keywords = "VLN, Qwen3.5, TartanAir, quantization, pruning"
BLUE, LIGHT, INK, GRAY, PALE = "0B3D91","5B9BD5","18202D","657080","EAF2FB"
slides_meta = []
animations = []

def color(c):return RGBColor.from_string(c)
def text(s,content,x,y,w,h,size=22,bold=False,c=INK,align=None):
    box=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h))
    tf=box.text_frame;tf.clear()
    tf.margin_left=tf.margin_right=0;tf.margin_top=tf.margin_bottom=0
    tf.word_wrap=True
    for i,line in enumerate(content.split("\n")):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph()
        p.text=line;p.font.name="Arial";p.font.size=Pt(size);p.font.bold=bold;p.font.color.rgb=color(c)
        p.space_after=Pt(5)
        if align is not None:p.alignment=align
    return box

def rect(s,x,y,w,h,fill=PALE,line=None):
    z=s.shapes.add_shape(MSO_SHAPE.RECTANGLE,Inches(x),Inches(y),Inches(w),Inches(h))
    z.fill.solid();z.fill.fore_color.rgb=color(fill)
    if line:z.line.color.rgb=color(line)
    else:z.line.fill.background()
    return z

def line(s,x1,y1,x2,y2,c="D4DCE6",width=1):
    z=s.shapes.add_connector(1,Inches(x1),Inches(y1),Inches(x2),Inches(y2))
    z.line.color.rgb=color(c);z.line.width=Pt(width)
    return z

def picture(s,name,x,y,w,h,animate=False):
    path=A/name;im=Image.open(path);iw,ih=im.size
    scale=min(w/iw,h/ih);ww,hh=iw*scale,ih*scale
    xx,yy=x+(w-ww)/2,y+(h-hh)/2
    pic=s.shapes.add_picture(str(path),Inches(xx),Inches(yy),width=Inches(ww),height=Inches(hh))
    if animate:
        animations.append({"slide":len(P.slides),"media":"assets/"+name.replace(".gif",".mp4"),
                           "poster":"assets/"+name.replace(".gif","-poster.png"),
                           "x":xx,"y":yy,"w":ww,"h":hh})
    return pic

def slide(title,source,notes,seconds=45,appendix=False):
    s=P.slides.add_slide(P.slide_layouts[6]);s.background.fill.solid();s.background.fill.fore_color.rgb=color("FFFFFF")
    text(s,title,.55,.35,12.2,.68,size=30,bold=True)
    line(s,.55,7.02,12.78,7.02)
    text(s,source,.55,7.12,11.7,.2,size=9,c=GRAY)
    text(s,str(len(P.slides)),12.2,7.10,.55,.24,size=10,c=GRAY,align=PP_ALIGN.RIGHT)
    s.notes_slide.notes_text_frame.text=notes
    slides_meta.append({"number":len(P.slides),"title":title,"seconds":seconds,
                        "appendix":appendix,"notes_pt":notes,"source":source})
    return s

def metric(s,value,label,x,y,w=3.4):
    text(s,value,x,y,w,.75,40,True,BLUE)
    text(s,label,x,y+.84,w,.9,19,c=GRAY)

def table(s,headers,data,x,y,widths,row_h=.60,size=18,highlight=None):
    total=sum(widths)
    for j,head in enumerate(headers):
        text(s,head,x+sum(widths[:j])+.1,y,widths[j]-.18,.52,15,True,GRAY)
    line(s,x,y+.56,x+total,y+.56,BLUE,1.3)
    for i,row in enumerate(data):
        yy=y+.66+i*row_h
        if highlight is not None and i==highlight:rect(s,x,yy-.04,total,row_h,PALE)
        for j,v in enumerate(row):
            text(s,str(v),x+sum(widths[:j])+.1,yy,widths[j]-.18,row_h-.06,14 if str(v)=="Mean" else size,
                 bold=(highlight==i),c=BLUE if highlight==i else INK)
        line(s,x,yy+row_h-.03,x+total,yy+row_h-.03,"E4E9EF",.6)

def pct(row):return f'{100*row["sr_1m"]:.0f}%'
def ci(row):return f'{100*row["sr_1m_ci95"][0]:.0f}–{100*row["sr_1m_ci95"][1]:.0f}'
def name(k):
    return {"2b-fp16":"2B FP16","4b-fp16":"4B FP16","4b-prune20":"4B pruning 20%",
            "4b-prune50":"4B pruning 50%","4b-int8":"4B INT8","4b-int4":"4B INT4 (NF4)",
            "2b-prune20":"2B pruning 20%","2b-prune50":"2B pruning 50%",
            "2b-int8":"2B INT8","2b-int4":"2B INT4 (NF4)"}[k]

paper="Tayar et al., VLN on the Fly, IMAV 2026 · arXiv:2609.20191v2"
ours="Our offline study · TartanAir V2 · RTX A2000 · eval/README.md"

s=slide("VLN on the Fly",paper,
"""[0:25] Apresentar a navegação por linguagem em um drone. O paper é a base.
Nossa contribuição nesta apresentação é executar e inspecionar partes da pipeline em dados gravados,
comparar tamanho/quantização/pruning e mostrar o custo versus a localização do objeto.
Separar desde o início os voos publicados e os nossos experimentos offline.""",25)
text(s,"Embedded vision–language navigation",.6,1.35,6.0,.8,28,c=BLUE)
text(s,"Model size, quantization and pruning",.6,2.35,5.4,.8,22)
text(s,"SSC0967 · Embedded Artificial Intelligence\nUniversity of São Paulo · 2026",.6,4.7,5.6,.9,18,c=GRAY)
text(s,"Felipe Tommaselli · Matheus Hipolito Carvalho\nMarco Tayar",.6,6.0,6.2,.65,16)
picture(s,"paper-hero.png",6.9,1.55,5.8,4.45)

s=slide('“Go to the trash bin”',paper+" · project-page examples",
"""[0:40] A imagem e a instrução definem o alvo. A mesma cena pode levar a regiões diferentes:
lixeira ou cadeira. As regiões/linhas mostradas são do trabalho publicado.
O VLM responde uma de nove células; ele não produz diretamente comandos de motor.
A grade é definida no prompt, sem precisar desenhá-la na entrada do modelo.
Apontar o objeto, a célula selecionada e o resultado projetado.""",40)
picture(s,"paper-task-bin.png",.6,1.3,5.85,4.75)
picture(s,"paper-task-chair.png",6.9,1.3,5.85,4.75)
text(s,"Trash bin",.6,6.25,5.85,.42,21,c=BLUE)
text(s,"Chair",6.9,6.25,5.85,.42,21,c=BLUE)

s=slide("Grounding, planning and control stay separate",paper+" · original Figure 2",
"""[1:00] Usar o diagrama original. Qwen3.5-2B INT4 encontra uma região; profundidade e pose produzem o objetivo.
O supervisor exige três respostas consecutivas consistentes e valida profundidade e limites.
EGO-Planner usa um mapa local para gerar a B-spline. RAPTOR acompanha os setpoints.
OptiTrack fornece a pose no experimento publicado; o computador embarcado é Jetson Orin NX.
O repositório da disciplina adapta a base para lidar/FAST-LIO2; nosso teste usa profundidade GT como nuvem.
A figura preserva cores, rótulos e tipografia originais por ser material do paper.""",60)
picture(s,"paper-stack.png",.6,1.22,12.1,4.9)
text(s,"Instruction + RGB → image cell → 3D goal → trajectory → motors",.8,6.38,11.8,.4,22,c=BLUE)

s=slide("Why use a 3 × 3 grid?",paper+" · original Figure 4 and Table 3",
"""[0:40] No paper:1x1 tem94%goalválido mas não discrimina espacialmente objetos;
3x3 tem100%e jitter0,70m;5x5 tem100%e jitter1,27m;pixel único15%e jitter1,16m.
Esses números são replay dos logs do paper, com definição de valid-goal distinta do nosso SR@1m.
O paper usa mediana da célula no raio do centro; o surface() do repositório seleciona ponto observado próximo
à mediana de profundidade. Essa diferença é mais um motivo para não chamar nossa implementação de reprodução exata.""",40)
picture(s,"paper-grounding.png",.7,1.23,11.9,3.22)
table(s,["Readout","Valid-goal rate","Selection jitter (m)"],
[["3 × 3 cell","100%","0.70"],["5 × 5 cell","100%","1.27"],["Single pixel","15%","1.16"]],
.85,4.68,[5.4,3.2,3.0],.47,18)


s=slide("From a cell to a 3D goal",paper+" · Section 3.1, Equation 1",
"""[0:50] Explicar o modelo pinhole, sem transformar a apresentação em uma derivação longa.
u,v são o centro da célula; d é a mediana das profundidades válidas; fx,fy e cx,cy são os intrínsecos.
A retroprojeção converte a direção da imagem e a distância em coordenadas métricas da câmera.
Depois, rotação e translação da pose levam o ponto ao referencial do mapa.
Profundidade inválida rejeita a meta e a altitude é mantida numa banda estreita.
No paper, a mediana é atribuída ao raio do centro da célula. O surface() do repositório escolhe um ponto
observado próximo da mediana: distinguir as duas implementações quando chegarmos à nossa avaliação.
Uma célula correta não garante uma profundidade do objeto; o fundo da célula pode dominar.""",50)
picture(s,"paper-task-bin.png",.7,1.45,5.35,4.45)
text(s,"Pinhole backprojection",6.7,1.5,5.8,.45,23,True,BLUE)
text(s,"X = d · (u − cx) / fx\nY = d · (v − cy) / fy\nZ = d",6.75,2.35,5.55,1.9,27)
text(s,"d: median valid depth\n(fx, fy, cx, cy): camera intrinsics",6.75,4.75,5.65,1.0,19,c=GRAY)
text(s,"Image cell + depth → camera point → map goal",.85,6.45,11.8,.4,24,True,BLUE)

s=slide("From a target to feasible motion",paper+" · Sections 3.2–3.4",
"""[1:00] O supervisor separa propor um objetivo e autorizar movimento.
Exige três predições consecutivas da mesma região, confiança suficiente, profundidade válida e limites de operação.
EGO-Planner usa a ocupação local para otimizar uma trajetória B-spline suave e dinamicamente viável.
A propriedade de convex hull das B-splines permite trabalhar com restrições nos pontos de controle;
o suporte local limita a região alterada por cada atualização. Não é uma garantia geral de segurança.
O planner não precisa construir um ESDF completo. Replaneja à medida que o mapa se atualiza.
RAPTOR é a política pré-treinada que recebe estado e setpoint e gera saídas de motor,
sem retreinar para o airframe do paper. A política e o planner rodam entre as consultas lentas ao VLM.
Este é o contraste essencial entre grounding semântico, planejamento geométrico e controle físico.""",60)
picture(s,"paper-setup_clutter.png",.65,1.45,6.25,4.85)
for y,head,body in [
    (1.5,"Safety supervisor","3 consistent predictions\nValid depth + operating bounds"),
    (3.15,"EGO-Planner","Local occupancy → B-spline\nSmooth, dynamically feasible setpoints"),
    (4.8,"RAPTOR","Pretrained policy:\nvehicle state + setpoint → motors")]:
    text(s,head,7.35,y,5.2,.4,23,True,BLUE)
    text(s,body,7.35,y+.55,5.2,.95,19)
text(s,"Different stages, different update rates",.8,6.55,11.9,.3,21,c=GRAY)

s=slide("The paper demonstrates onboard flight",paper+" · Tables 1–2; experimental setup",
"""[0:50] Os resultados nesta página são publicados, não nossos. Foram 15 voos, três objetos, cinco por objeto:
13/15 atingiram o alvo. A inferência INT4 em TensorRT no Jetson tem mediana de 0,79s em 1.865 consultas.
RealSense RGB-D e OptiTrack no espaço interno controlado são hipóteses importantes.
Não comparar os 87% de voo aos nossos 64% de ponto 3D: mudam tarefa, dados, tolerância e hardware.
Nos seis voos adicionais com obstáculos, apenas três chegaram ao alvo; não chamar os seis de sucessos.""",50)
picture(s,"paper-setup_open.png",.6,1.35,7.5,4.85)
metric(s,"13 / 15","Flights reaching the target",8.65,1.55,3.9)
metric(s,"0.79 s","Median onboard VLM latency",8.65,3.65,3.9)
text(s,"RealSense RGB-D · OptiTrack · Jetson Orin NX",.75,6.45,11.8,.35,19,c=GRAY)


s=slide("Planned versus flown in clutter",paper+" · original Figure 5 and Table 5; four executed runs",
"""[0:45] A figura mostra uma execução representativa: azul é plano, laranja é odometria executada.
O gráfico não é o resultado agregado de todos os ensaios. A tabela cobre os quatro voos que executaram trajetória.
No total foram seis tentativas com obstáculos: três atingiram o alvo; uma parou a0,21m, fora do raio0,20m;
duas não liberaram meta válida e permaneceram sem executar trajetória.
Mean tracking17,6cm resume médias por execução; p90 tracking36,3cm é a média dos p90 por execução,
não o p90 combinado de todas as amostras. O erro médio de goal é9,75cm nesses quatro voos.
Esses são resultados do paper em voo, não nossos números offline.
O espaço e a altitude são controlados, com OptiTrack; não generalizar para navegação arbitrária.""",45)
picture(s,"paper-planned-flown.png",.65,1.35,5.9,4.95)
text(s,"Executed runs · errors in cm",6.95,1.35,5.6,.45,19,c=GRAY)
table(s,["Run","Goal","Mean track.","p90 track."],
[["1","0.00","14.5","18.6"],["2","18.3","15.1","26.4"],
 ["3","20.7","29.9","79.1"],["4","0.00","10.9","21.2"],
 ["Mean","9.75","17.6","36.3"]],
6.85,2.05,[.85,1.5,1.7,1.8],.61,18,4)
text(s,"6 trials: 3 reached · 1 stopped short · 2 held position",.8,6.5,11.9,.4,21,True,BLUE)

s=slide("Our study: recorded scenes and model reductions",ours,
"""[0:45] Usamos 67 casos já amostrados, 18 classes, de AmericanDiner e ArchVizTinyHouseDay.
Todos os dez modelos recebem os mesmos casos, prompt e decoding greedy.
2B e 4B são checkpoints pré-treinados distintos da família Qwen3.5: cerca de 2 e 4 bilhões de parâmetros.
Não obtivemos o 2B podando o 4B e não fizemos distillation.
Dentro de cada checkpoint, testamos FP16, bitsandbytes INT8, NF4 e magnitude pruning 20/50% sem retreino.
Os percentuais da poda se aplicam apenas às matrizes lineares elegíveis dos blocos de linguagem.
O prompt, a geometria e os casos são os mesmos; somente a configuração do modelo muda.
Desktop RTX A2000 12GB; não é o motor TensorRT do Jetson.
Amostra automática de dois ambientes, sem revisão independente completa e sem alvo ausente.
Os três vídeos posteriores são sequências qualitativas separadas; não somar seus frames aos 67 casos.""",45)
picture(s,"house-fridge-poster.png",.75,1.45,4.5,4.35)
picture(s,"diner-seat-poster.png",5.55,1.45,4.5,4.35)
text(s,"ArchVizTinyHouseDay",.85,5.95,4.4,.35,19,c=BLUE)
text(s,"AmericanDiner",5.65,5.95,4.4,.35,19,c=BLUE)
text(s,"67 cases\n2 environments\n18 classes",10.1,2.0,2.7,2.2,23,True,BLUE)
text(s,"2B vs 4B: model size in billions of parameters",.8,6.3,11.8,.35,21,True,BLUE)
text(s,"Two pretrained checkpoints; precision and pruning vary within each",.8,6.6,11.8,.24,15,c=GRAY)

s=slide("Does the selected cell produce a coherent 3D point?",ours+" · sink, P006 frame 65 · camera X/Z projection",
"""[1:00] A célula BOTTOM-CENTER do 4B INT4 é mostrada em azul na imagem da pia.
O ponto escuro vem de projection.surface() com profundidade válida 0,25–4m e ao menos cinco pixels.
À direita: projeção superior dos pontos observados no referencial da câmera, não o occupancy map do planner.
Cinza: cena; azul claro: classe semântica pia; ponto escuro: surface(); triângulo: câmera.
Erro = menor distância euclidiana 3D desse ponto à classe solicitada no GT, aqui aproximadamente 0,17m.
SR@1m conta casos com erro <=1m. Rejeição, NONE, confiança<0,5 e célula vazia são falha.
Este ponto é ANTES do standoff e do limite de deslocamento da meta; a métrica não avalia goal final,
consenso temporal, planner, voo ou tracking. Uma classe pode conter múltiplas instâncias.""",60)
picture(s,"metric-grid.png",.65,1.45,5.0,4.65)
picture(s,"metric-local-map.png",6.25,1.45,5.4,4.65)
text(s,"Selected region + GT object outline",.75,6.17,5.2,.35,17,c=GRAY)
text(s,"Observed depth → local geometry (m)",6.35,6.17,5.7,.35,17,c=GRAY)
text(s,"SR@1 m = fraction of cases within 1 m of the requested object",.75,6.62,11.9,.35,21,True,BLUE)

s=slide("Inspect the predictions in motion",ours+" · 4B INT4 · three separate 60-frame sequences",
"""[1:00] Deixar os três GIFs/vídeos rodarem. São 60 observações reais consecutivas por clip, 10Hz.
A inferência foi feita offline em cada frame; reprodução a 10fps não é taxa de inferência.
Contorno claro: máscara GT. Ponto branco: surface(). Linha azul no piso e marcador de parada:
direção geométrica de aproximação até 0,8m antes do ponto surface(), não B-spline do planner.
O desenho ignora o limite de 1,5m por meta; o gate real limita cada etapa a no máximo 1,5m.
O piso é estimado por clip (percentil1 da altura da profundidade); a linha é ilustrativa.
A câmera segue o dataset e não responde aos comandos. Não é trajetória executada.
SR por frame: banco 30/60; geladeira 43/60; cama 55/60. A referência melhor célula obtém 45/60,54/60,59/60.
Não usar esses frames correlacionados para aumentar o n do estudo principal.""",60)
for x,key,title in [(.65,"diner-seat","Seat"),(4.55,"house-fridge","Fridge"),(8.45,"house-bed","Bed")]:
    text(s,title,x,1.35,3.65,.4,23,True,BLUE)
    picture(s,key+".gif",x,1.95,3.65,3.65,True)
text(s,"Offline predictions · recorded camera motion · geometric target directions",.75,6.18,11.9,.5,21,c=GRAY)

s=slide("Within 1 m does not guarantee the correct surface",ours+" · house-fridge frames 46 and 75",
"""[0:45] Mostrar duas falhas de naturezas diferentes. À esquerda, frame46 tem ponto próximo ao objeto:
passa SR@1m, mas aparece nas prateleiras ao lado da geladeira. A tolerância não prova seleção exata.
À direita, frame75 tem erro>1m e falha no próprio critério numérico.
É por isso que o pedido original do Felipe de olhar os exemplos é essencial.
Não escolher só exemplos bonitos nem chamar SR@1m de precisão de instância.
O caminho azul é geométrico, não o caminho do planner.""",45)
picture(s,"fridge-nearby-surface.png",.8,1.3,5.25,4.95)
picture(s,"fridge-miss.png",7.25,1.3,5.25,4.95)
text(s,"Passes the distance threshold",.9,6.32,5.8,.4,21,c=BLUE)
text(s,"Fails the distance threshold",7.35,6.32,5.4,.4,21,c=BLUE)

# Teach the interventions before showing their outcomes.
s=slide("Quantization: same checkpoint, fewer bits per weight",
"Implementation: ablation/run.py · Transformers / bitsandbytes · numerical example is illustrative",
"""[0:55] Conectar com a aula: quantização reduz a precisão da representação, sem remover parâmetros.
FP16 é a referência, 16 bits por peso em ponto flutuante; aqui não é FP32.
As barras contam bits de UM peso elegível: não representam toda a memória da GPU.
INT8 usa load_in_8bit=True: LLM.int8 do bitsandbytes, com caminho FP16 para outliers.
O exemplo abaixo é quantização simétrica escalar ilustrativa: q=round(w/s), reconstrução s*q.
Com s=0,02, w=0,83 vira q=42 e aproximação0,84. Não são valores extraídos do modelo nem a escala real do backend.
NF4 usa um código de4 bits entre16 níveis não uniformes, mais escala do bloco.
Nosso bnb_4bit_compute_dtype é FP16: os pesos são decodificados para cálculo em FP16.
O rótulo INT4 da tabela é abreviação para NF4; não significa toda a inferência com aritmética inteira de4bits.
A conversão usa as camadas lineares suportadas pelo backend, com as exclusões padrão;\nseu escopo é diferente da poda restrita aos blocos de linguagem. Não fizemos auditoria módulo a módulo do encoder visual.\nA conversão é no carregamento, depois do pré-treino: sem QAT, calibração supervisionada ou fine-tuning.
Normas, metadados, ativações e partes não convertidas também ocupam memória; não prometer redução exata2x/4x do total.
Fonte técnica: https://huggingface.co/docs/transformers/en/quantization/bitsandbytes""",55)
text(s,"Weight storage",.8,1.35,5.7,.35,18,True,GRAY)
text(s,"Execution in this experiment",7.3,1.35,5.2,.35,18,True,GRAY)
for y,label,bits,desc in [
    (2.05,"FP16",16,"16-bit floating point reference"),
    (3.30,"INT8",8,"Scaled integers + FP16 outlier path"),
    (4.55,"NF4",4,"16-level codebook → FP16 compute")]:
    text(s,label,.8,y,1.35,.42,23,True,BLUE)
    for b in range(bits): rect(s,2.3+b*.23,y+.03,.18,.32,BLUE)
    text(s,str(bits)+" bits",6.15,y,.95,.36,18,c=GRAY)
    text(s,desc,7.3,y,5.2,.6,20)
line(s,.8,5.45,12.55,5.45)
text(s,"INT8 toy example:  0.83 → 42 × 0.02 → 0.84",.85,5.78,11.7,.5,23,True,BLUE)
text(s,"Quantize on load · no fine-tuning · same parameter count",.85,6.48,11.7,.38,20,c=GRAY)

s=slide("Pruning: set small weights to zero",
"Implementation: ablation/run.py · per-layer unstructured magnitude pruning · toy matrix, not measured weights",
"""[0:50] Conectar com a máscara de pesos vista na aula. Mostrar uma matriz de dez pesos.
Na poda20%, ordenamos os módulos dos pesos e zeramos os dois menores: -0,02 e0,06.
A máscara é0 quando |w|<=limiar do percentil e1 nos demais; W_podado=W*mask elemento a elemento.
O limiar é calculado SEPARADAMENTE em cada matriz linear dos blocos language_model.layers.
20% e50% são frações dessas matrizes elegíveis; não de todos os parâmetros do VLM.
Empates no limiar podem zerar ligeiramente mais pesos. O encoder visual não é alvo desta regra.
Aplicamos uma única vez após carregar em FP16, sem treino ou recuperação depois da poda.
Os tensores continuam do mesmo tamanho, em formato denso FP16. Não removemos camadas, canais ou neurônios.
Não há armazenamento esparso nem kernels esparsos. Logo, introduzir zeros não gera economia automática de memória/tempo.
A aula também mostra poda durante treinamento e pipelines que recuperam acurácia; nosso teste é uma intervenção mais simples.
50% usa a mesma regra com limiar maior; as respostas válidas colapsaram neste teste.
Precisaríamos outro estudo de fine-tuning/estrutura/kernels para avaliar uma implementação de poda eficiente.""",50)
text(s,"Before",.85,1.45,5.2,.45,23,True,BLUE)
text(s,"After 20% magnitude pruning",7.1,1.45,5.35,.45,23,True,BLUE)
weights=[["0.80","−0.02","0.40","−1.20","0.06"],["−0.70","0.30","0.50","−0.10","0.90"]]
for x,pruned in [(.85,False),(7.1,True)]:
    for r,row in enumerate(weights):
        for c,value in enumerate(row):
            chosen=(r,c) in [(0,1),(0,4)]
            xx=x+c*1.03; yy=2.28+r*.85
            rect(s,xx,yy,.96,.72,BLUE if chosen and pruned else PALE)
            text(s,"0" if chosen and pruned else value,xx,yy+.17,.96,.4,21,chosen,
                 "FFFFFF" if chosen and pruned else BLUE if chosen else INK,PP_ALIGN.CENTER)
text(s,"→",6.14,2.8,.6,.6,32,True,BLUE,PP_ALIGN.CENTER)
text(s,"Zero the smallest |weights| in each eligible matrix",.9,4.35,11.6,.5,24,True,BLUE)
text(s,"20% / 50%: language-block linear weights only",.9,5.18,11.6,.45,21)
text(s,"Same dense FP16 tensors · no retraining · no sparse kernels",.9,6.18,11.6,.45,21,c=GRAY)

s=slide("How much quality survives model reduction?",ours+" · 67 paired cases; latency: 12 cases/config; memory: peak PyTorch allocation",
"""[1:05] Comparar 2B e4B FP16: 37% versus64%. Usar acaso29% e sempre centro34% como referências.
No4B, INT4:60% vs64%, 3,50GiB vs8,67GiB; queda observada4p.p. e economia60%.
INT8 economiza42% mas latência11,3s,27% acima do FP16 neste backend.
Pruning20%:61%, mesma memória e tempo. Pruning50%:zero respostas válidas.
Pruning aqui zera matrizes densas sem retreino e não usa kernels esparsos.
Intervalos são Wilson95%; casos correlacionados por cena/classes e amostra pequena limitam inferência.
McNemar exato FP16 vsINT4 p=0,45; ausência de significância não demonstra equivalência.
Dados completos de dez variantes ficam no arquivo results.csv do projeto.""",65)
keys=["2b-fp16","4b-fp16","4b-prune20","4b-prune50","4b-int8","4b-int4"]
data=[[name(k)+(" (FP16)" if "prune" in k else ""),pct(ROWS[k])+" ["+ci(ROWS[k])+"]",
       f'{ROWS[k]["median_latency_s"]:.1f}',f'{ROWS[k]["peak_vram_gib"]:.2f}'] for k in keys]
table(s,["Qwen3.5 variant","SR@1 m [95% CI]","Latency (s)","VRAM (GiB)"],data,.65,1.32,[4.65,3.15,1.95,2.2],.66,19,5)
text(s,"Pruning %: eligible language weights zeroed; tensors stay dense.",.8,6.12,11.8,.28,15,c=GRAY)
text(s,"Random cell: 29%     Always CENTER: 34%     Best cell: 88%",.8,6.48,11.8,.38,19,c=GRAY)

def pareto_slide(title,stem,axis,notes,seconds):
    s=slide(title,ours+" · point estimates; filled markers = observed Pareto front",notes,seconds)
    text(s,"SR@1 m (%) ↑",.8,1.15,3,.3,17,c=GRAY)
    picture(s,stem+".png",.55,1.50,7.8,5.2)
    text(s,axis,2.0,6.65,6.8,.25,17,c=GRAY,align=PP_ALIGN.CENTER)
    text(s,"Model",8.8,1.45,3.9,.35,18,True)
    text(s,"4B",8.85,1.90,1.4,.35,20,True,BLUE)
    text(s,"2B",10.7,1.90,1.4,.35,20,True,LIGHT)
    for j,label in enumerate(["FP16","INT8","INT4 (NF4)","Pruning 20%","Pruning 50%"]):
        text(s,label,9.22,2.55+j*.4,3.5,.42,20)
    for j,kind in enumerate([MSO_SHAPE.OVAL,MSO_SHAPE.ISOSCELES_TRIANGLE,MSO_SHAPE.DIAMOND,MSO_SHAPE.RECTANGLE]):
        marker=s.shapes.add_shape(kind,Inches(8.87),Inches(2.65+j*.4),Inches(.19),Inches(.19))
        marker.fill.solid();marker.fill.fore_color.rgb=color("FFFFFF");marker.line.color.rgb=color(BLUE);marker.line.width=Pt(1.5)
        style=marker._element.find("{http://schemas.openxmlformats.org/presentationml/2006/main}style")
        if style is not None:marker._element.remove(style)
    line(s,8.87,4.25,9.06,4.44,BLUE,1.5)
    line(s,8.87,4.44,9.06,4.25,BLUE,1.5)
    text(s,"Grey references\nOracle: 88% · Random: 29%",8.85,5.1,3.9,.75,17,c=GRAY)
    return s

s=pareto_slide("Memory–quality trade-off","waypoint-pareto-vram-clean","Peak allocated GPU memory (GiB) ↓",
"""[0:55] Y é SR@1m, X é pico alocado no PyTorch. Cor separa tamanho, forma separa técnica.
Pontos preenchidos e linha clara: fronteira empírica nestes dois eixos, sem significância estatística implícita.
A linha é guia entre configurações discretas. Escolha depende do orçamento:2B INT4 cabe em1,97GiB mas30%;
4B INT4 chega60% com3,50GiB. 4B FP16 chega64% com8,67GiB.
Os intervalos de sucesso estão na tabela e nos arquivos do projeto; não afirmar dominância robusta à incerteza.
A região mediana é qualidade parecida com muita memória economizada.""",55)
text(s,"4B INT4: −60% VRAM\nObserved SR change: −4 pp",8.85,6.10,3.9,.65,19,True,BLUE)

s=pareto_slide("Latency–quality trade-off","waypoint-pareto-clean","Median preprocessing + generation (s) ↓",
"""[0:45] Dez variantes em sequência na GPU1, mesmos12casos: uma consulta de warmup por configuração,
seguida por uma medição em cada um dos12casos.
Outras cargas do laboratório continuaram ativas. Loading excluído; não há energia/TTFT.
INT8 custa11,3s; o backend bitsandbytes não garante ganho de velocidade com menos bits.
FP16 8,91s eINT4 8,59s: diferença pequena, não anunciar aceleração comprovada.
Poda não oferece ganho neste armazenamento denso.
Para tempo real o limite de3s do gate importa mais do que esta pequena diferença.""",45)
text(s,"4B INT8: +27% latency\nMemory saving ≠ speedup",8.85,6.10,3.9,.65,19,True,BLUE)

s=slide("The local map can accept—or reject—a goal",
"Isolated MuJoCo/ROS diagnostics · simulation/mujoco/README.md · scripted regions; no VLM",
"""[0:55] Esta é uma demonstração separada do gate e planner reais em loop com simulação simplificada.
À esquerda: resposta MIDDLE-RIGHT roteirizada no cômodo reconstruído, esfera com controlador posição/velocidade, objetivo1,5m.
O planner reportou accepted e reached cerca10,1s depois, erro final~2cm. Um controlador experimental de yaw, separado do planner original, girou a câmera cerca35 graus. Os quadros intermediários são interpolados a partir de poses registradas.
À direita: um ensaio SEPARADO, P003 frame25, com MIDDLE-LEFT roteirizado.
O cartão mostra o diagnóstico registrado em living-map-reason/planner.log, não um desenho do mapa:
goal_blocked=1, start_blocked=0, goal_reason=1, start_reason=0.
grid_map.cpp define reason1 como obstáculo inflado e0 como livre. Portanto o motivo específico é inflação, não unknown.
O ponto da superfície selecionada é [-1,1813;1,9156;0,6573]m; a meta enviada é [-0,7614;1,2346;1,2]m.
São pontos diferentes: o gate aplica standoff e restrições da meta, incluindo altitude.
Não confundir um ponto no sofá com a meta de aproximação. Não existe trajetória nesse ensaio rejeitado.
A reconstrução parcial contém buracos e superfícies deformadas; esse diagnóstico não demonstra
um obstáculo físico real, a inacessibilidade do sofá, nem uma falha de grounding do VLM.
A decisão pode depender de artefatos da reconstrução; o mapa voxel completo não foi retido para este slide.
A reconstrução é parcial e visual-only, sem colisões verificadas. Não prova voo, segurança de colisão,
reconhecimento do modelo ou dinâmica de quadrotor. A linha é spline planejada, sem teste de oclusão.
Os testes Isaac não geraram câmera válida; não são parte da evidência de sucesso.
Não é necessário executar simulações novas para mostrar este diagnóstico com esses limites.""",55)
text(s,"Scripted MIDDLE-RIGHT",.75,1.3,5.6,.4,22,True,BLUE)
text(s,"Separate MIDDLE-LEFT test",7.2,1.3,5.4,.4,22,True,BLUE)
picture(s,"living-turn.gif",.75,1.85,5.3,4.6,True)
rect(s,7.2,2.15,5.3,3.75,PALE)
text(s,"Logged map check",7.45,2.45,4.8,.42,21,True,BLUE)
text(s,"Start cell",7.45,3.25,2.0,.42,19,c=GRAY)
text(s,"Clear",9.65,3.25,2.55,.42,20,True,BLUE)
line(s,7.45,3.95,12.2,3.95)
text(s,"Goal cell",7.45,4.2,2.0,.42,19,c=GRAY)
text(s,"Inflated obstacle",9.65,4.2,2.55,.42,19,True,BLUE)
text(s,"No trajectory generated",7.45,5.15,4.8,.42,21,True,BLUE)
text(s,"Accepted → reached",.85,6.50,5.7,.35,21,True,BLUE)
text(s,"Rejected before planning",7.3,6.50,5.4,.35,21,True,BLUE)

s=slide("Desktop inference is still too slow for the live gate",ours+" · region_gate.yaml freshness limit; paper timing is a separate implementation",
"""[0:40] Medianas das variantes desktop:7,6–11,3s por consulta. A janela de freshness é3s.
Até a inferência mais rápida já ultrapassa a janela, antes de aquisição/transporte.
Os vídeos são playback offline, não VLM em tempo real. Não alterar timestamps para fingir operação ao vivo.
A mediana0,79s do paper usa Jetson TensorRT com outro caminho de execução.
Demo pronta agora: inspeção e playback dos dados; simulação simplificada roteirizada opcional.
Para prometer demo ao vivo completa precisa inferência rápida com stamps reais e integração alvo validada.
Isso exige trabalho novo de implantação, não mais variantes desta ablação.""",40)
metric(s,"7.6–11.3 s","Desktop median inference time",.85,1.75,5.7)
metric(s,"3 s","Current result-age limit",7.5,1.75,4.9)
line(s,.85,4.0,12.4,4.0)
text(s,"Ready: offline inspection and recorded demonstrations",.9,4.55,11.6,.65,25,True,BLUE)
text(s,"Next: a fast inference path with genuine capture timestamps",.9,5.65,11.6,.7,23)

s=slide("What the evidence supports",ours,
"""[0:45] Fechar com três ideias.1) O4B localiza melhor os alvos deste piloto do que2B:64vs37%.
2) INT4 tem60% menos VRAM e perda observada4p.p.; candidato de memória, sem equivalência provada.
3) Inspeção visual e geometria são necessárias: uma métrica de tolerância não prova voo nem superfície exata.
Não concluir que2B nunca funciona; os voos do paper usam2B em outra distribuição/implementação.
Próximo passo para deployment é latência e integração; mais execuções aleatórias não resolvem isso.
Abrir perguntas; método completo e tabela detalhada ficam nos arquivos do projeto.""",45)
for y,n,head,body in [(1.60,"01","Model capacity matters","4B FP16: 64%  ·  2B FP16: 37%"),
                       (3.25,"02","INT4 is a strong memory-saving candidate","−60% allocated VRAM  ·  observed −4 pp"),
                       (4.90,"03","Inspect the whole chain","Object → cell → 3D point → feasible goal")]:
    text(s,n,.8,y,.8,.6,29,True,LIGHT)
    text(s,head,1.85,y,10.7,.5,26,True,BLUE)
    text(s,body,1.85,y+.65,10.7,.5,22)

s=slide("References and reproducibility","Sources are linked in the editable deck and the repository bundle.",
"""[0:15] Paper e repositório permitem rastrear métodos e mídias. O pacote local contém resultados congelados,
fontes, GIFs/MP4s e scripts de montagem. Encerrar a apresentação.
As figuras do paper preservam seus rótulos originais. Todos os rótulos novos são Arial.""",15)
refs=[
("VLN on the Fly","Tayar et al. · IMAV 2026 · arXiv:2609.20191v2","https://arxiv.org/pdf/2609.20191"),
("TartanAir","Wang et al. · TartanAir: A Dataset to Push the Limits of Visual SLAM","https://tartanair.org/"),
("Code and experiment protocol","tartanair-replay-ablation · eval/README.md · presentation/slides/","https://github.com/marcotayar/VLNontheFly_SSC0967/tree/tartanair-replay-ablation")]
for i,(title,subtitle,url) in enumerate(refs):
    y=1.55+i*1.6
    box=text(s,title,.85,y,11.7,.5,24,True,BLUE)
    box.text_frame.paragraphs[0].runs[0].hyperlink.address=url
    text(s,subtitle,.85,y+.55,11.7,.45,19,c=GRAY)


# One continuous route; no backup/appendix section.
route_seconds=[20,30,40,40,50,60,40,45,40,50,40,25,55,50,45,35,30,45,25,35,10]
assert len(P.slides)==len(route_seconds)==21
for i,(meta,seconds) in enumerate(zip(slides_meta,route_seconds)):
    meta["seconds"]=seconds
    meta["appendix"]=False
    meta["notes_pt"]=re.sub(r"^\[\d+:\d+\]",f"[{seconds//60}:{seconds%60:02d}]",meta["notes_pt"])
    P.slides[i].notes_slide.notes_text_frame.text=meta["notes_pt"]

P.save(HERE/"VLN_on_the_Fly_SSC0967.pptx")
(HERE/"deck.json").write_text(json.dumps({"slides":slides_meta,"animations":animations,
    "main_slides":len(P.slides),"main_duration_seconds":sum(x["seconds"] for x in slides_meta)},
    ensure_ascii=False,indent=2)+"\n")
notes=["# Speaker notes\n\nMain route: "+str(len(P.slides))+" slides, "+str(sum(x["seconds"] for x in slides_meta))+" seconds (about 13.5 minutes, plus transitions).\n"]
for x in slides_meta:
    notes.append(f'## {x["number"]}. {x["title"]}\n\n{x["notes_pt"]}\n')
(HERE/"speaker-notes.md").write_text("\n".join(notes))
# A reproducible bounds check catches shapes outside the canvas before rendering.
for i,s in enumerate(P.slides,1):
    for sh in s.shapes:
        assert sh.left>=0 and sh.top>=0,(i,sh.name,"negative coordinate")
        assert sh.left+sh.width<=P.slide_width+20,(i,sh.name,"right overflow")
        assert sh.top+sh.height<=P.slide_height+20,(i,sh.name,"bottom overflow")
print("Built",len(P.slides),"slides;",sum(x["seconds"] for x in slides_meta),
      "seconds main route;",len(animations),"animated placements.")
