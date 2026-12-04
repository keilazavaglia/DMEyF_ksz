# Mapa de relaciones entre variables (exploratorio)

4 dic 2026 · pedido de KSZ · estado: **corrido el 04/12 (3,7 min). Resultados al final.** Falta que KSZ elija las combinaciones.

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

Corrida del 04/12/2026: 506.871 filas de 201903–201906 y una muestra de 100.000 para las partes 1 y 2. Tardó 3,7 minutos. Una primera corrida, a la madrugada, falló en la parte 4: un vacío se pasaba como "−infinito" y sklearn no lo acepta. Ahora el vacío va un escalón por debajo del mínimo, y se volvió a correr todo de punta a punta.

### En una frase

**Casi todas las variables son independientes entre sí. Las relaciones fuertes están adentro de cada producto, y la más útil para combinar es "cantidad contra monto".** De los 11.476 pares, 101 son fuertes (|Spearman| ≥ 0,7) y 156 relacionados (0,4 a 0,7). El resto, el 98 %, son débiles.

### Mapa por familias

![mapa](resultados/mapa_spearman.png)

Cómo leerlo: cada cuadradito es un par de variables; cuanto más oscuro, más ordenan a los clientes igual. Las líneas grises separan las familias.

- **Los bloques oscuros sobre la diagonal** son familias que se mueven juntas: Visa, Master, Rentabilidad y Sueldo.
- **La franja entre Visa (detalle) y Tarjetas (resumen)** es lo mismo medido dos veces: `mtarjeta_visa_consumo` y `Visa_mconsumospesos` (0,89).
- **Fuera de la diagonal casi todo es blanco.** Los productos son bastante independientes: el sueldo casi no ordena igual que la tarjeta, ni los préstamos igual que los canales.

| Familias | Pares | \|Spearman\| promedio | Pares fuertes | Qué quiere decir |
| --- | --- | --- | --- | --- |
| Rentabilidad con Rentabilidad | 10 | 0,60 | 5 | `mrentabilidad`, la anual, `mpasivos_margen` y `mcomisiones` dicen casi lo mismo |
| Tarjetas (resumen) | 15 | 0,37 | 2 | Transacciones y consumo de la misma tarjeta |
| Sueldo | 6 | 0,34 | 2 | `mpayroll` con `cpayroll_trx` (ver "cantidad contra monto") |
| Visa (detalle) | 231 | 0,20 | 13 | Saldo, consumo y pago mínimo crecen juntos |
| Master (detalle) | 231 | 0,16 | 9 | Igual que Visa |
| Visa con Master | 484 | 0,11 | 6 | Solo los **límites** se parecen mucho (0,90): el banco le da a cada cliente un límite parecido en las dos tarjetas |
| Entre familias distintas | casi todo | 0,10 a 0,18 | pocos | Casi independientes |

Tablas completas: `resultados/resumen_familias.csv` y `resultados/pares_correlacion.csv`.

### Hallazgo 1: "cantidad contra monto" se parecen solo porque los dos son 0

Muchos pares dan |Spearman| ≈ 1, pero la razón es obvia: el que no tiene el producto tiene 0 transacciones y 0 pesos. Por eso corrí un complemento (`relaciones_condicional.py`, 1 minuto) que mide lo mismo **solo con los clientes que usan las dos cosas**. Cambia mucho:

| Par (cantidad / monto) | Spearman con todos | Spearman solo entre los que usan | Clientes que usan los dos (de 100.000) |
| --- | --- | --- | --- |
| `ccomisiones_mantenimiento` / `mcomisiones_mantenimiento` | 0,90 | **0,09** | 34.420 |
| `cpayroll_trx` / `mpayroll` (sueldo) | 0,90 | **0,13** | 48.334 |
| `cplazo_fijo` / `mplazo_fijo_dolares` | 0,98 | **0,23** | 11.382 |
| `cprestamos_personales` / `mprestamos_personales` | 0,97 | **0,30** | 32.931 |
| `ctransferencias_recibidas` / `mtransferencias_recibidas` | 1,00 | 0,52 | 16.056 |
| `ctransferencias_emitidas` / `mtransferencias_emitidas` | 0,96 | 0,62 | 41.393 |
| `cpagomiscuentas` / `mpagomiscuentas` | 0,97 | 0,60 | 39.994 |

**Qué quiere decir para combinar:** entre los que usan el producto, la cantidad y el monto dicen cosas distintas. El cociente **monto ÷ cantidad** ("de cuánto es cada operación", el ticket promedio) es información que el modelo no tiene armada. Es la analogía de superficie ÷ ambientes: dos variables que parecen iguales, pero cuyo cociente mide algo nuevo. Ejemplo: dos clientes cobran 2 sueldos al mes, uno de 100.000 y otro de 1.000.000.

### Hallazgo 2: no hay relaciones "raras" escondidas

La información mutua marcó 140 pares "no lineales", es decir con mucha información compartida pero sin ordenar igual. **Casi todos son de la Master y la Visa**, y por un motivo obvio: el que no tiene la tarjeta tiene **todas** las variables `Master_*` vacías a la vez. Medido solo entre los que usan las dos cosas, quedan **0 pares no lineales** (información mutua mediana 0,005). Conclusión: **no hay curvas ni formas de U escondidas que una combinación tenga que destapar.** Lo que sí conviene tener presente es "tiene o no tiene el producto".

### Hallazgo 3: qué usa junto el modelo 73

Las 3 semillas coinciden bastante (estabilidad 0,73, por encima del 0,5 fijado), así que estos pares son confiables. Importancia del 73 agrupando lags y deltas:

| Variable | % de la ganancia del modelo |
| --- | --- |
| `mcaja_ahorro` | 14,3 % |
| `ctrx_quarter` (transacciones del trimestre) | 12,1 % |
| `mtarjeta_visa_consumo` | 5,4 % |
| `mcuentas_saldo` | 3,9 % |
| `ctarjeta_visa_transacciones` | 3,7 % |
| `Visa_mpagospesos` | 3,5 % |
| `Visa_Finiciomora` (fecha de inicio de mora) | 3,4 % |
| `mprestamos_personales` | 3,3 % |
| `mcuenta_corriente` | 3,2 % |
| `mpayroll` | 2,7 % |

Pares que el 73 usa juntos en una misma rama. Lift > 1,5 quiere decir que los busca juntos más de lo que daría el azar.

| Par | Veces (3 semillas) | Lift | Lectura de negocio |
| --- | --- | --- | --- |
| `mcaja_ahorro` y `mtarjeta_visa_consumo` | 298 | 1,4 | El par que más ganancia da: "cuánta plata tiene" con "cuánto gasta" |
| `Visa_Finiciomora` y `ctrx_quarter` | 108 | **2,5** | Estar en mora con la Visa, combinado con qué tan activo es |
| `ctarjeta_visa_transacciones` y `mcaja_ahorro` | 143 | 1,7 | Usa la tarjeta, ¿y tiene plata? |
| `cdescubierto_preacordado` y `mcuenta_corriente` | 220 | **4,3** | Tener descubierto y el saldo de la cuenta corriente (que es negativo en el 47 % de los clientes) |
| `cdescubierto_preacordado` y `mcaja_ahorro` | 200 | **3,8** | Igual, con la caja de ahorro |
| `Visa_status` y `mprestamos_personales` (delta 2) | 146 | **4,9** | Estado de la tarjeta con cómo cambió el préstamo |
| `mcuenta_corriente` y `mprestamos_personales` (delta 2) | 556 | 1,8 | Saldo con préstamo que baja: ¿está cancelando el préstamo para irse? |
| `cproductos` y `mpayroll` | 128 | 2,7 | Cuántos productos tiene, con cuánto cobra |
| `Visa_mpagominimo` y `mpayroll` | 259 | 1,8 | Lo que debe pagar de tarjeta, contra el sueldo |
| `Visa_Finiciomora` y `mpayroll` | 103 | 2,9 | Mora con sueldo |

Tablas completas: `resultados/pares_modelo73.csv` (1.193 pares) e `importancia_por_variable73.csv`.

**Cómo leerlo para combinar:** si el modelo ya pregunta "¿saldo bajo?" y enseguida "¿consumo alto?", un cociente **consumo ÷ saldo** le da esa pregunta en un solo paso. Eso puede hacerlo más estable, aunque no necesariamente más ganador: el modelo **ya** encontró esa interacción por su cuenta.

### Hallazgo 4: los cocientes de ejemplo no separan mejor que sus partes (solo contexto)

| Combinación (ejemplo mío) | AUC del cociente | AUC de su mejor parte |
| --- | --- | --- |
| Ticket promedio Visa (consumo ÷ transacciones) | 0,796 | 0,827 |
| Visa: consumo ÷ límite | 0,776 | 0,786 |
| Saldo en cuentas ÷ sueldo | 0,713 | 0,794 |
| Visa: saldo ÷ límite | 0,689 | 0,712 |
| Visa: pagado ÷ saldo | 0,692 | 0,712 |
| Rentabilidad ÷ productos | 0,601 | 0,738 |
| Transferencias emitidas ÷ recibidas | 0,547 | 0,651 |

**Esto no descarta nada**, por tres razones. (1) Cuando el divisor es 0, el cociente queda vacío y se pierde "no tiene el producto", que es justo lo que más separa. En el modelo eso no pasa, porque las partes siguen estando. (2) Una variable nueva suma si trae información que el modelo **no** tiene, no si separa bien sola. (3) Lo único que vale es la regla de jul + ago + sep contra el 73.

### Cuidados para armar combinaciones (vistos en los datos)

- **Signos:** `Visa_mpagospesos` es **negativo** en el 85 % de los clientes (el banco guarda los pagos con signo menos). `mcuenta_corriente` es negativa en el 47 % y `mcuentas_saldo` en el 23 % (están en descubierto). Al dividir por estas variables conviene usar el valor absoluto, o pensar qué quiere decir el signo.
- **Divisor en 0:** decidir qué hacer cuando el divisor es 0. Dejarlo vacío es lo que hace hoy el delta relativo del 73, y LightGBM lo manda a su propia rama.
- **Variables rotas o con picos:** `Visa_mpagado` es 0 en el 87 % de los clientes. Es la de los saltos de cierre de trimestre: mejor no usarla de divisor.
- **Casi vacías:** `Visa_Finiciomora` está vacía en el 99 % de los clientes. Lo que informa es "está en mora sí/no", no su valor.
- **Redundantes:** `mtarjeta_visa_consumo` y `Visa_mconsumospesos` (o `Visa_mconsumototal`) son casi la misma variable. Combinar una con la otra no aporta.
- **Inflación:** un cociente entre dos montos del mismo mes no depende de la inflación (se cancela). Es una ventaja frente a los montos sueltos, que en 2020 se inflan.

### Sugerencias (mías, para que elijas; ninguna probada)

Ordenadas por lo que más respaldo tiene en el mapa:

1. **Tickets promedio (monto ÷ cantidad)** de sueldo, transferencias, débitos automáticos, pago de servicios, Visa y Master. Respaldo: hallazgo 1, porque entre los que usan el producto la cantidad y el monto dicen cosas distintas. Es una sola idea con 6 a 8 columnas.
2. **Consumo de tarjeta ÷ plata disponible** (`mtarjeta_visa_consumo` ÷ `mcaja_ahorro`, o ÷ `mcuentas_saldo` en absoluto). Respaldo: es el par que más ganancia da en el 73.
3. **Uso del descubierto**: `mcuenta_corriente` ÷ algún tope (o un indicador de "tiene descubierto y lo está usando"). Respaldo: lift 4,3 con `cdescubierto_preacordado`.
4. **Deuda de tarjeta ÷ sueldo** (`Visa_mpagominimo` o `Visa_msaldototal` ÷ `mpayroll`). Respaldo: lift 1,8 en el 73 y lectura de negocio clara ("se le complica pagar").
5. **Visa + Master sumadas por concepto** (límite total, consumo total, saldo total). Ojo: "Visa + Master" ya se probó en el auto-research y **empató**. Lo dejo solo para que no se repita sin querer.

Y una que **no** recomiendo: combinar las variables de Rentabilidad entre sí (`mrentabilidad`, la anual, `mpasivos_margen`, `mcomisiones`). Son casi la misma información (0,60 en promedio, `mcomisiones` = `mcomisiones_otras` con 1,00), así que su cociente o diferencia es casi ruido.

**Cómo seguiría:** elegís vos las combinaciones (estas u otras), armo el plan con la regla de siempre: contra el 73 + R1, julio + agosto + septiembre, semillas pareadas, criterio fijado antes y una idea por prueba (por ejemplo, la familia de tickets entera como una sola prueba).
