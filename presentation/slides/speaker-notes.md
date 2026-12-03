# Speaker notes

Main route: 21 slides, 810 seconds (about 13.5 minutes, plus transitions).

## 1. VLN on the Fly

[0:20] Apresentar a navegação por linguagem em um drone. O paper é a base.
Nossa contribuição nesta apresentação é executar e inspecionar partes da pipeline em dados gravados,
comparar tamanho/quantização/pruning e mostrar o custo versus a localização do objeto.
Separar desde o início os voos publicados e os nossos experimentos offline.

## 2. “Go to the trash bin”

[0:30] A imagem e a instrução definem o alvo. A mesma cena pode levar a regiões diferentes:
lixeira ou cadeira. As regiões/linhas mostradas são do trabalho publicado.
O VLM responde uma de nove células; ele não produz diretamente comandos de motor.
A grade é definida no prompt, sem precisar desenhá-la na entrada do modelo.
Apontar o objeto, a célula selecionada e o resultado projetado.

## 3. Grounding, planning and control stay separate

[0:40] Usar o diagrama original. Qwen3.5-2B INT4 encontra uma região; profundidade e pose produzem o objetivo.
O supervisor exige três respostas consecutivas consistentes e valida profundidade e limites.
EGO-Planner usa um mapa local para gerar a B-spline. RAPTOR acompanha os setpoints.
OptiTrack fornece a pose no experimento publicado; o computador embarcado é Jetson Orin NX.
O repositório da disciplina adapta a base para lidar/FAST-LIO2; nosso teste usa profundidade GT como nuvem.
A figura preserva cores, rótulos e tipografia originais por ser material do paper.

## 4. Why use a 3 × 3 grid?

[0:40] No paper:1x1 tem94%goalválido mas não discrimina espacialmente objetos;
3x3 tem100%e jitter0,70m;5x5 tem100%e jitter1,27m;pixel único15%e jitter1,16m.
Esses números são replay dos logs do paper, com definição de valid-goal distinta do nosso SR@1m.
O paper usa mediana da célula no raio do centro; o surface() do repositório seleciona ponto observado próximo
à mediana de profundidade. Essa diferença é mais um motivo para não chamar nossa implementação de reprodução exata.

## 5. From a cell to a 3D goal

[0:50] Explicar o modelo pinhole, sem transformar a apresentação em uma derivação longa.
u,v são o centro da célula; d é a mediana das profundidades válidas; fx,fy e cx,cy são os intrínsecos.
A retroprojeção converte a direção da imagem e a distância em coordenadas métricas da câmera.
Depois, rotação e translação da pose levam o ponto ao referencial do mapa.
Profundidade inválida rejeita a meta e a altitude é mantida numa banda estreita.
No paper, a mediana é atribuída ao raio do centro da célula. O surface() do repositório escolhe um ponto
observado próximo da mediana: distinguir as duas implementações quando chegarmos à nossa avaliação.
Uma célula correta não garante uma profundidade do objeto; o fundo da célula pode dominar.

## 6. From a target to feasible motion

[1:00] O supervisor separa propor um objetivo e autorizar movimento.
Exige três predições consecutivas da mesma região, confiança suficiente, profundidade válida e limites de operação.
EGO-Planner usa a ocupação local para otimizar uma trajetória B-spline suave e dinamicamente viável.
A propriedade de convex hull das B-splines permite trabalhar com restrições nos pontos de controle;
o suporte local limita a região alterada por cada atualização. Não é uma garantia geral de segurança.
O planner não precisa construir um ESDF completo. Replaneja à medida que o mapa se atualiza.
RAPTOR é a política pré-treinada que recebe estado e setpoint e gera saídas de motor,
sem retreinar para o airframe do paper. A política e o planner rodam entre as consultas lentas ao VLM.
Este é o contraste essencial entre grounding semântico, planejamento geométrico e controle físico.

## 7. The paper demonstrates onboard flight

[0:40] Os resultados nesta página são publicados, não nossos. Foram 15 voos, três objetos, cinco por objeto:
13/15 atingiram o alvo. A inferência INT4 em TensorRT no Jetson tem mediana de 0,79s em 1.865 consultas.
RealSense RGB-D e OptiTrack no espaço interno controlado são hipóteses importantes.
Não comparar os 87% de voo aos nossos 64% de ponto 3D: mudam tarefa, dados, tolerância e hardware.
Nos seis voos adicionais com obstáculos, apenas três chegaram ao alvo; não chamar os seis de sucessos.

## 8. Planned versus flown in clutter

[0:45] A figura mostra uma execução representativa: azul é plano, laranja é odometria executada.
O gráfico não é o resultado agregado de todos os ensaios. A tabela cobre os quatro voos que executaram trajetória.
No total foram seis tentativas com obstáculos: três atingiram o alvo; uma parou a0,21m, fora do raio0,20m;
duas não liberaram meta válida e permaneceram sem executar trajetória.
Mean tracking17,6cm resume médias por execução; p90 tracking36,3cm é a média dos p90 por execução,
não o p90 combinado de todas as amostras. O erro médio de goal é9,75cm nesses quatro voos.
Esses são resultados do paper em voo, não nossos números offline.
O espaço e a altitude são controlados, com OptiTrack; não generalizar para navegação arbitrária.

## 9. Our study: recorded scenes and model reductions

[0:40] Usamos 67 casos já amostrados, 18 classes, de AmericanDiner e ArchVizTinyHouseDay.
Todos os dez modelos recebem os mesmos casos, prompt e decoding greedy.
2B e 4B são checkpoints pré-treinados distintos da família Qwen3.5: cerca de 2 e 4 bilhões de parâmetros.
Não obtivemos o 2B podando o 4B e não fizemos distillation.
Dentro de cada checkpoint, testamos FP16, bitsandbytes INT8, NF4 e magnitude pruning 20/50% sem retreino.
Os percentuais da poda se aplicam apenas às matrizes lineares elegíveis dos blocos de linguagem.
O prompt, a geometria e os casos são os mesmos; somente a configuração do modelo muda.
Desktop RTX A2000 12GB; não é o motor TensorRT do Jetson.
Amostra automática de dois ambientes, sem revisão independente completa e sem alvo ausente.
Os três vídeos posteriores são sequências qualitativas separadas; não somar seus frames aos 67 casos.

## 10. Does the selected cell produce a coherent 3D point?

[0:50] A célula BOTTOM-CENTER do 4B INT4 é mostrada em azul na imagem da pia.
O ponto escuro vem de projection.surface() com profundidade válida 0,25–4m e ao menos cinco pixels.
À direita: projeção superior dos pontos observados no referencial da câmera, não o occupancy map do planner.
Cinza: cena; azul claro: classe semântica pia; ponto escuro: surface(); triângulo: câmera.
Erro = menor distância euclidiana 3D desse ponto à classe solicitada no GT, aqui aproximadamente 0,17m.
SR@1m conta casos com erro <=1m. Rejeição, NONE, confiança<0,5 e célula vazia são falha.
Este ponto é ANTES do standoff e do limite de deslocamento da meta; a métrica não avalia goal final,
consenso temporal, planner, voo ou tracking. Uma classe pode conter múltiplas instâncias.

## 11. Inspect the predictions in motion

[0:40] Deixar os três GIFs/vídeos rodarem. São 60 observações reais consecutivas por clip, 10Hz.
A inferência foi feita offline em cada frame; reprodução a 10fps não é taxa de inferência.
Contorno claro: máscara GT. Ponto branco: surface(). Linha azul no piso e marcador de parada:
direção geométrica de aproximação até 0,8m antes do ponto surface(), não B-spline do planner.
O desenho ignora o limite de 1,5m por meta; o gate real limita cada etapa a no máximo 1,5m.
O piso é estimado por clip (percentil1 da altura da profundidade); a linha é ilustrativa.
A câmera segue o dataset e não responde aos comandos. Não é trajetória executada.
SR por frame: banco 30/60; geladeira 43/60; cama 55/60. A referência melhor célula obtém 45/60,54/60,59/60.
Não usar esses frames correlacionados para aumentar o n do estudo principal.

## 12. Within 1 m does not guarantee the correct surface

[0:25] Mostrar duas falhas de naturezas diferentes. À esquerda, frame46 tem ponto próximo ao objeto:
passa SR@1m, mas aparece nas prateleiras ao lado da geladeira. A tolerância não prova seleção exata.
À direita, frame75 tem erro>1m e falha no próprio critério numérico.
É por isso que o pedido original do Felipe de olhar os exemplos é essencial.
Não escolher só exemplos bonitos nem chamar SR@1m de precisão de instância.
O caminho azul é geométrico, não o caminho do planner.

## 13. Quantization: same checkpoint, fewer bits per weight

[0:55] Conectar com a aula: quantização reduz a precisão da representação, sem remover parâmetros.
FP16 é a referência, 16 bits por peso em ponto flutuante; aqui não é FP32.
As barras contam bits de UM peso elegível: não representam toda a memória da GPU.
INT8 usa load_in_8bit=True: LLM.int8 do bitsandbytes, com caminho FP16 para outliers.
O exemplo abaixo é quantização simétrica escalar ilustrativa: q=round(w/s), reconstrução s*q.
Com s=0,02, w=0,83 vira q=42 e aproximação0,84. Não são valores extraídos do modelo nem a escala real do backend.
NF4 usa um código de4 bits entre16 níveis não uniformes, mais escala do bloco.
Nosso bnb_4bit_compute_dtype é FP16: os pesos são decodificados para cálculo em FP16.
O rótulo INT4 da tabela é abreviação para NF4; não significa toda a inferência com aritmética inteira de4bits.
A conversão usa as camadas lineares suportadas pelo backend, com as exclusões padrão;
seu escopo é diferente da poda restrita aos blocos de linguagem. Não fizemos auditoria módulo a módulo do encoder visual.
A conversão é no carregamento, depois do pré-treino: sem QAT, calibração supervisionada ou fine-tuning.
Normas, metadados, ativações e partes não convertidas também ocupam memória; não prometer redução exata2x/4x do total.
Fonte técnica: https://huggingface.co/docs/transformers/en/quantization/bitsandbytes

## 14. Pruning: set small weights to zero

[0:50] Conectar com a máscara de pesos vista na aula. Mostrar uma matriz de dez pesos.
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
Precisaríamos outro estudo de fine-tuning/estrutura/kernels para avaliar uma implementação de poda eficiente.

## 15. How much quality survives model reduction?

[0:45] Comparar 2B e4B FP16: 37% versus64%. Usar acaso29% e sempre centro34% como referências.
No4B, INT4:60% vs64%, 3,50GiB vs8,67GiB; queda observada4p.p. e economia60%.
INT8 economiza42% mas latência11,3s,27% acima do FP16 neste backend.
Pruning20%:61%, mesma memória e tempo. Pruning50%:zero respostas válidas.
Pruning aqui zera matrizes densas sem retreino e não usa kernels esparsos.
Intervalos são Wilson95%; casos correlacionados por cena/classes e amostra pequena limitam inferência.
McNemar exato FP16 vsINT4 p=0,45; ausência de significância não demonstra equivalência.
Dados completos de dez variantes ficam no arquivo results.csv do projeto.

## 16. Memory–quality trade-off

[0:35] Y é SR@1m, X é pico alocado no PyTorch. Cor separa tamanho, forma separa técnica.
Pontos preenchidos e linha clara: fronteira empírica nestes dois eixos, sem significância estatística implícita.
A linha é guia entre configurações discretas. Escolha depende do orçamento:2B INT4 cabe em1,97GiB mas30%;
4B INT4 chega60% com3,50GiB. 4B FP16 chega64% com8,67GiB.
Os intervalos de sucesso estão na tabela e nos arquivos do projeto; não afirmar dominância robusta à incerteza.
A região mediana é qualidade parecida com muita memória economizada.

## 17. Latency–quality trade-off

[0:30] Dez variantes em sequência na GPU1, mesmos12casos: uma consulta de warmup por configuração,
seguida por uma medição em cada um dos12casos.
Outras cargas do laboratório continuaram ativas. Loading excluído; não há energia/TTFT.
INT8 custa11,3s; o backend bitsandbytes não garante ganho de velocidade com menos bits.
FP16 8,91s eINT4 8,59s: diferença pequena, não anunciar aceleração comprovada.
Poda não oferece ganho neste armazenamento denso.
Para tempo real o limite de3s do gate importa mais do que esta pequena diferença.

## 18. The local map can accept—or reject—a goal

[0:45] Esta é uma demonstração separada do gate e planner reais em loop com simulação simplificada.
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
Não é necessário executar simulações novas para mostrar este diagnóstico com esses limites.

## 19. Desktop inference is still too slow for the live gate

[0:25] Medianas das variantes desktop:7,6–11,3s por consulta. A janela de freshness é3s.
Até a inferência mais rápida já ultrapassa a janela, antes de aquisição/transporte.
Os vídeos são playback offline, não VLM em tempo real. Não alterar timestamps para fingir operação ao vivo.
A mediana0,79s do paper usa Jetson TensorRT com outro caminho de execução.
Demo pronta agora: inspeção e playback dos dados; simulação simplificada roteirizada opcional.
Para prometer demo ao vivo completa precisa inferência rápida com stamps reais e integração alvo validada.
Isso exige trabalho novo de implantação, não mais variantes desta ablação.

## 20. What the evidence supports

[0:35] Fechar com três ideias.1) O4B localiza melhor os alvos deste piloto do que2B:64vs37%.
2) INT4 tem60% menos VRAM e perda observada4p.p.; candidato de memória, sem equivalência provada.
3) Inspeção visual e geometria são necessárias: uma métrica de tolerância não prova voo nem superfície exata.
Não concluir que2B nunca funciona; os voos do paper usam2B em outra distribuição/implementação.
Próximo passo para deployment é latência e integração; mais execuções aleatórias não resolvem isso.
Abrir perguntas; método completo e tabela detalhada ficam nos arquivos do projeto.

## 21. References and reproducibility

[0:10] Paper e repositório permitem rastrear métodos e mídias. O pacote local contém resultados congelados,
fontes, GIFs/MP4s e scripts de montagem. Encerrar a apresentação.
As figuras do paper preservam seus rótulos originais. Todos os rótulos novos são Arial.
