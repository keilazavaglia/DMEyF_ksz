# Mapa de relaciones entre variables (exploratorio)

4 dic 2026 · pedido de KSZ · estado: **plan y script listos; se corre cuando termine la prueba de inflación 2020**

## Para qué es

El 73 ya probó 12 cambios de hiperparámetros y de forma, y todos empataron. Si queda ganancia, probablemente esté en **variables nuevas** armadas combinando las que ya existen (sumas, restas, cocientes). Es la idea de "superficie ÷ ambientes" en una casa: cada número solo dice poco, pero el cociente dice "qué tan amplios son los ambientes", algo que ninguno de los dos dice por separado.

Este análisis **no elige las combinaciones**. Arma un mapa para que KSZ las piense: qué variables se mueven juntas, cuáles repiten información, cuáles se relacionan de forma rara y cuáles el modelo ya usa juntas.

## Datos que se usan y cuáles no

- **Solo meses de train del 73: 201903 a 201906** (\~500.000 filas). 201901 y 201902 solo como historia para los lags que necesita el 73.
- **No se leen julio, agosto, septiembre ni octubre 2019.** El script controla que en la tabla no haya otro mes.
- Partes 1 y 2: una **muestra al azar de 100.000 filas** (semilla 2026), para que sea liviano. Con 100.000 filas, el error de una correlación es de ±0,01 aproximadamente: alcanza de sobra.
- Solo las **152 variables originales**, sin lags ni deltas (si no, serían 602 × 602 = 180.000 pares). En la parte 3 los lags y deltas se cuentan como su variable original.

## Las cuatro medidas, explicadas simple

### 1. Correlación de Pearson y de Spearman (relación lineal y "en orden")

- **Pearson** mide si dos variables forman una **línea recta**: si una sube 10, la otra sube siempre más o menos lo mismo. Va de −1 a 1. Ejemplo: `Visa_msaldototal` y `Visa_msaldopesos` deberían dar casi 1, porque el saldo total es casi todo en pesos.
- **Spearman** es Pearson pero sobre la **posición** (el ranking) de cada cliente, no sobre el valor. Mide si "cuando una sube, la otra también sube", aunque no sea en línea recta. Ejemplo: sueldo y consumo de tarjeta pueden subir juntos pero en curva (el que gana el doble no gasta el doble).
- **Por qué los dos:** los montos del banco tienen pocos clientes con números enormes. Pearson se deja llevar por esos pocos; Spearman no. Si Spearman es alto y Pearson bajo, la relación existe pero la dominan unos pocos clientes extremos.
- **Cómo leerlo para combinar:** dos variables con |Spearman| ≥ 0,7 dicen casi lo mismo. Su **cociente o resta** puede ser interesante justamente porque mide "la parte en que NO coinciden" (por ejemplo, saldo ÷ límite: los dos crecen juntos, pero el cociente dice qué tan cerca del tope está el cliente).

### 2. Información mutua normalizada (relación que no es "una sube, la otra sube")

- La **información mutua** responde: "si conozco una variable, ¿cuánto adivino de la otra?". Detecta cualquier forma de relación, no solo subir juntas: por ejemplo, una forma de U, o "si una es 0 la otra también es 0, pero cuando no es 0 no se relacionan".
- La normalizo entre 0 (no adivino nada) y 1 (una determina la otra). Para calcularla, cada variable se corta en deciles (10 grupos de igual tamaño); el vacío y el 0 quedan en su propio grupo, porque en este banco "no tener el producto" es información.
- **Lo interesante para combinar:** pares con información mutua alta (≥ 0,3) pero Spearman bajo (< 0,3). Ahí hay relación que una suma o un cociente simple no capta, y quizás una **condición** sí (por ejemplo, "consume con tarjeta pero no cobra el sueldo en el banco").

### 3. Qué pares usa juntos el modelo 73

- Un árbol de LightGBM hace preguntas en cadena: "¿saldo < X? → si sí, ¿consumo < Y?". Cuando el árbol pregunta por B **justo después** de A en una misma rama, está usando a A y B **juntas**: el efecto de B depende del valor de A. Eso es una **interacción**, y es exactamente lo que un cociente o una resta podría darle de una sola vez.
- El script entrena el 73 tal cual (mismas 602 variables, hiperparámetros y 400 árboles) con 3 semillas, recorre los árboles y cuenta los pares padre → hijo. Lags y deltas cuentan como su variable (`mpayroll_delta1` cuenta como `mpayroll`), y se anota qué versión aparece más.
- Para cada par se reporta:
  - **veces y ganancia**: cuánto lo usa el modelo;
  - **lift** = veces observadas ÷ veces esperadas si el árbol eligiera la segunda pregunta sin importar la primera. Un par entre dos variables muy usadas aparece mucho "por azar"; el lift corrige eso. **Lift > 1,5** quiere decir que el modelo las busca juntas.
- **Por qué importa:** si el modelo ya combina A y B en muchas ramas, darle A ÷ B puede ahorrarle árboles y hacerlo más estable. Si un par está muy relacionado (parte 1) pero el modelo **no** lo usa junto, quizás la combinación no aporte nada nuevo.
- Se mide la **estabilidad entre semillas** (correlación del ranking de pares entre semillas): si da baja, los pares del modelo son ruido y no conviene usarlos para decidir.

### 4. Relación con el target (solo contexto)

- **AUC de cada variable sola**: si ordeno a los clientes solo por esa variable, ¿qué tan bien quedan arriba los que se van? 0,5 = nada, 1 = perfecto. Como el sentido no importa (puede que irse vaya con valores bajos), reporto el máximo de AUC y 1 − AUC.
- Para siete combinaciones de ejemplo (consumo ÷ límite, saldo ÷ sueldo, emitidas ÷ recibidas, ticket promedio, etc.) se compara el AUC del cociente contra el de su mejor parte. Si el cociente separa más que sus partes, es una pista; si separa menos, no la descarta (el modelo combina con otras variables).
- **Esto NO sirve para elegir.** Un AUC alto de una variable sola no garantiza que sume al modelo (puede repetir lo que el modelo ya sabe). Lo que se elija se prueba contra el 73 con la regla de siempre: julio + agosto + septiembre, semillas pareadas, una modificación por vez.

## Umbrales fijados antes de correr

| Qué | Umbral | Lectura |
| --- | --- | --- |
| Pares fuertes | \|Spearman\| ≥ 0,7 | Casi la misma información: candidatos a cociente o resta "de diferencia" |
| Pares relacionados | 0,4 ≤ \|Spearman\| < 0,7 | Se mueven juntos, con bastante independencia |
| No lineales | información mutua ≥ 0,3 y \|Spearman\| < 0,3 | Relación que no es una línea: candidatos a condición o indicador |
| Pares del modelo | ≥ 30 apariciones (3 semillas) y lift > 1,5 | El 73 los busca juntos |
| Pares del modelo confiables | estabilidad entre semillas ≥ 0,5 | Si da menos, la parte 3 se toma como ruido |

## Qué va a salir (en `exploratorio_variables/resultados/`)

- `mapa_spearman.png`: mapa de calor de las 152 × 152 variables, ordenadas por familia (Visa, Master, sueldo, préstamos, canales, etc.). Los cuadrados oscuros sobre la diagonal son familias que se mueven juntas; los de afuera, relaciones entre productos.
- `resumen_familias.csv`: por par de familias, cuánto se relacionan en promedio y cuántos pares fuertes hay.
- `pares_correlacion.csv`: los 11.476 pares con Pearson, Spearman, información mutua y su nivel.
- `pares_modelo73.csv` e `importancia_por_variable73.csv`: pares del modelo, con lift.
- `auc_univariado.csv` y `combinaciones_ejemplo.csv`: contexto con el target.

Con eso escribo abajo las tablas cortas por familia, con ejemplos de negocio, y una lista de **sugerencias** marcadas como tales.

## Tiempo estimado

**5 a 8 minutos en la PC**, sin otra cosa corriendo: lectura de 6 meses (\~15 s), correlaciones e información mutua (\~1–2 min), 3 semillas del 73 con sus 602 variables (\~2–3 min, cada semilla tarda menos de un minuto), AUC (\~30 s). Memoria máxima \~4 GB.

## Alternativas consideradas

| Alternativa | A favor | En contra | Decisión |
| --- | --- | --- | --- |
| **Interacciones SHAP** (cuánto cambia el efecto de A según B, cliente por cliente) | Es la medida "de libro" de interacción y es más precisa que contar ramas | La librería `shap` no está instalada (habría que bajarla); con 602 variables, cada cliente da una matriz de 602 × 602 (\~1,4 MB por cliente): con 1.000 clientes, horas y mucha memoria | No por ahora. Si la parte 3 muestra pares interesantes, se puede hacer SHAP solo con un modelo chico de esas \~30 variables |
| **Correlación de distancias** (otra medida de dependencia no lineal) | Detecta cualquier relación, sin cortar en grupos | Calcula todas las distancias entre clientes: con 5.000 filas son 25 millones por par × 11.476 pares; tampoco está instalada | Se usa información mutua con deciles, que mide lo mismo en segundos |
| **Agrupar variables por clusters** (k-means sobre la matriz de correlación) | Da familias "automáticas" | Las familias por producto ya son claras y se entienden en términos de negocio | Familias armadas a mano por producto |
| **Calcular correlaciones con lags y deltas** | Mostraría relaciones en el tiempo | 180.000 pares; y la relación de una variable con su propio lag ya está en el modelo | Solo originales; el tiempo aparece en la parte 3 como "versión más común" |

## Limitaciones y autocrítica

- **Correlación no es utilidad.** Que dos variables se relacionen no implica que su cociente sume ganancia. Este mapa genera ideas; la prueba es la regla de jul + ago + sep. Con un ruido de \~3,3 M por mes, combinaciones que sumen 1 o 2 M no se van a poder distinguir.
- **Contar ramas es una medida gruesa de interacción.** Que B venga después de A puede deberse a que A partió a los clientes en grupos donde B separa mejor por casualidad. Por eso el lift, las 3 semillas y el control de estabilidad. SHAP sería más fino (ver alternativas).
- **Muchos montos son 0** (clientes sin el producto). Pearson y Spearman con muchos empates en 0 pueden dar alto solo porque "los dos son 0 en los mismos clientes" (no tener tarjeta → consumo 0 y límite 0). Eso es real pero obvio. En el informe lo voy a separar cuando aparezca.
- **Spearman con vacíos:** se calcula con los clientes que tienen los dos valores; los rangos se calculan antes de quitar los vacíos de cada par, una aproximación chica.
- **El 73 de esta corrida no lleva la reparación R1** de variables rotas (es del pipeline); en 201903–06 casi no hay rotas, así que no cambia el mapa.
- **Sesgo propio:** las siete combinaciones de ejemplo de la parte 4 las elegí yo antes de ver nada; son solo para mostrar cómo se lee, no una recomendación. El riesgo es que, al ver sus AUC, terminen pareciendo "las elegidas". KSZ elige las suyas con el mapa.
- **Consigna:** no se toca el pipeline ni se usa ningún mes de validación o test. Es exploratorio, como pidió KSZ.

## Resultados

*(se completa después de correr)*
