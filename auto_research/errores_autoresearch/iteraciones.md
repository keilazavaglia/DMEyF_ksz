# Iteraciones (cada una se escribe ANTES de correr; la regla está en PROMPT.md)

Plantilla: **itNN – nombre.** Qué cambia (una sola cosa) · Mecanismo · Señal en la Fase 1 · Qué espero ·
Resultado (se agrega después, con la regla).

Orden fijado después de la Fase 1 (ver `resultados_fase1/conclusiones_fase1.md`): ninguna hipótesis tiene señal que
pase el criterio, así que todas se corren **con expectativa de empate**. Si una se mantiene, las siguientes se prueban
encima de ella (lo maneja `estado.json`).

**it01 – H1_borde (re-ordenador del borde).** Cambio: después del vigente, un LightGBM chico (15 hojas, 300 árboles)
reordena la zona 1–15.000 del mes. Se entrena con las filas de la ventana de train que la predicción fuera de muestra
(rotación en 5 grupos, 3 semillas, dentro de la misma ventana) pone en la zona de su mes; objetivo BAJA+2 contra el resto;
variables = las 602 + percentil del puntaje. Orden final de la zona = promedio de rangos (vigente, chico); un chico
por semilla del vigente. Mecanismo: el borde es una población distinta (apagados que se quedan, activos que se van) y
un modelo dedicado puede usar otras reglas. Señal en la Fase 1: mixta (julio +2,6 M, junio −2,0 M; Δ AUC −0,006 / +0,013).
Espero: empate. Costo: ~2 veces el entrenamiento (OOF de la ventana).

**it02 – H3_peso_fn (peso a las bajas difíciles).** Cambio: las BAJA+2 de la ventana que el OOF deja fuera de los
primeros 4.100 de su mes pesan ×2 (sobre el peso 2 de siempre: quedan en 4). Mecanismo: el modelo aprende sobre todo
el patrón de "vaciado"; más peso a las bajas activas lo obliga a dedicarles cortes. Riesgo: si son impredecibles (el
1/3 que se apaga recién en m+1), el modelo aprende ruido y empeora. Señal en la Fase 1: ninguna a igual puntaje
(C3). Espero: empate o pérdida.

**it03 – H2_peso_fp (peso a las falsas alarmas típicas).** Cambio: los CONTINUA de la ventana que el OOF pone en los
primeros 15.000 de su mes pesan ×2. Mecanismo: con r = 0,1 cada árbol ve 1 de cada 10 CONTINUA; los apagados que se
quedan son pocos y el modelo los confunde con bajas; más peso = más cortes para separarlos. Señal en la Fase 1: ninguna
(C1). Espero: empate; puede bajar las probabilidades del tope sin cambiar el orden.

**it04 – H4_productos (productos cerrados y abiertos).** Cambio: +6 columnas (productos que tiene hoy, cerrados en
m−3..m−1, abiertos, neto contra m−3, inversiones cerradas, servicios/débitos cerrados), después de R1. Mecanismo: las
perdidas se van "ordenadas", cerrando cosas sin vaciar la cuenta; el modelo ve cada producto por separado. Señal en la
Fase 1: débil (productos cerrados 0,536 en C3, no pasa). Espero: empate.

**it05 – H5_cronico (rojo y vacío crónico, 6 meses).** Cambio: +7 columnas (meses presentes, meses en rojo, racha en
rojo, meses y racha con caja de ahorro vacía, meses sin consumo de tarjeta, meses sin sueldo), sobre 6 meses.
Mecanismo: distinguir "apagado hace mucho" (FP) de "apagado recién" (TP). Señal en la Fase 1: nula en C1 (justo la
comparación para la que se pensó); solo en C2. Espero: empate.
Resultado it01: **empate** (Δ meseta +0,35 M: agosto −1,72, septiembre +2,42; Δ 3.900 +1,65 M; Δ AUC +0,0004).
Mismo patrón que en el estudio: un mes gana, el otro pierde.

Resultado it02: **empate** (Δ meseta −0,79 M: agosto +0,79, septiembre −2,37; Δ 3.900 −0,55 M; Δ AUC −0,0001).

Resultado it03: **empate** (Δ meseta +0,02 M: agosto −0,68, septiembre +0,71; Δ 3.900 −2,20 M; Δ AUC −0,0004).

Resultado it04: **empate** (Δ meseta −0,58 M: agosto −1,81, septiembre +0,65; Δ 3.900 −0,55 M; Δ AUC −0,0006).

Resultado it05: **empate** (Δ meseta −0,82 M: agosto −0,29, septiembre −1,36; Δ 3.900 0,00 M; Δ AUC −0,0007).

**Cierre de la Fase 2 (decisión propia, con la regla de PROMPT.md):** cinco empates sobre cinco, ninguno con signo
consistente entre agosto y septiembre, y la Fase 1 sin señal. No agrego más iteraciones: las que quedaban (H6
persistencia) se descartaron por el estudio, y probar ideas sin señal solo sube el riesgo de un falso positivo.
