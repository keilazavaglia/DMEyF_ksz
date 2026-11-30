# Análisis general del dataset de churn (competencia 02, 2019)

**Fecha:** 30/11/2026 · **Datos:** `C:/Users/keila/datos/competencia_02_2019.parquet` · **Modelo analizado:** vigente del auto-research (iteración 69)
**Scripts:** `describir.py` (descripción) e `importancia.py` (importancia de variables). Todo lo que se cita sale de `salidas/` y `graficos/`.

---

## 0. Resumen en 10 líneas

1. Son **1.563.565 filas** = una "foto" mensual de cada cliente del Paquete Premium, de **201901 a 201912** (12 meses), con **146.623 clientes distintos**. La cartera crece de 123.916 a 139.555 clientes.
2. Hay **152 variables** originales más el número de cliente y el mes. Se agrupan en **13 familias** (cuentas y saldos, tarjetas Visa/Master, canales, rentabilidad, préstamos, etc.).
3. La clase está **muy desbalanceada**: por mes hay ~550–775 BAJA+2 contra ~125–134 mil CONTINUA, es decir **~0,5 %** (1 de cada 200 clientes). 201911 y 201912 no tienen clase porque todavía no se conoce su futuro.
4. Faltantes: casi todas las variables vienen completas. Los vacíos están en las tarjetas (sobre todo **Master, 58 %**: clientes sin esa tarjeta) y en las fechas de mora (98–99 %: solo existen si el cliente está en mora).
5. **18 variables "rotas"** en algún mes (todo en cero o todo vacío): la familia de **rentabilidad y comisiones en 201905 y 201910**, descuentos en 201910, y la **app móvil vacía en todo el primer semestre**.
6. En el modelo 69, lo que más pesa es **cuánta plata tiene el cliente en el banco** (`mcaja_ahorro`, `mcuentas_saldo`) y **cuánto lo usa** (`ctrx_quarter`, consumo y transacciones con Visa, sueldo acreditado).
7. Las 3 medidas de importancia (gain, split, SHAP) **coinciden en lo grueso** pero no en el orden fino; gain y SHAP son las más confiables, split exagera las variables continuas con muchos cortes chicos.
8. La importancia está **muy concentrada**: 10 columnas de 602 explican el 36 % del gain, 100 columnas el 77 %; 41 columnas no se usan nunca.
9. Las variables del mes actual aportan ~la mitad del gain y del SHAP; la otra mitad la aportan los lags y deltas, repartida parejo entre ellos. **La historia del cliente importa**, no es decoración.
10. El patrón de la baja es el de un cliente que se **"va apagando"**: menos saldo, menos movimientos, menos consumo con tarjeta, deja de cobrar el sueldo en el banco.

---

## 1. Qué es el dataset

Cada fila es la **foto de un cliente en un mes** (`numero_de_cliente`, `foto_mes`). El mismo cliente aparece una vez por cada mes en que fue cliente; si se va, deja de aparecer. Todos son clientes del **Paquete Premium** del banco (es lo que dice el diccionario en varias variables).

| Concepto | Valor |
|---|---|
| Filas | 1.563.565 |
| Columnas | 154 (152 variables + cliente + mes) |
| Meses | 201901 a 201912 (12) |
| Clientes distintos | 146.623 |
| Clientes por mes | de 123.916 (201901) a 139.555 (201912) |
| Clientes nuevos por mes | ~1.200 a 2.800 (`salidas/altas_bajas_por_mes.csv`) |

La cartera **crece**: entran más clientes de los que se van (por ejemplo, en 201910 entraron 2.762 y se fueron 548). Esto importa porque los clientes nuevos no tienen historia: sus lags y deltas quedan vacíos, y el modelo tiene que arreglárselas con el mes actual.

El parquet de 2019 no trae la clase, así que `describir.py` la calcula con **la misma función del auto-research** (`preparar_datos.calcular_clase`), para que los números coincidan con los del modelo.

## 2. La clase: qué se predice y cuánto hay de cada una

**Definición** (por presencia del cliente en los meses siguientes):

- **BAJA+1**: el cliente está en el mes *m* y **no** está en *m+1*. Se va el mes que viene: ya es tarde para retenerlo.
- **BAJA+2**: está en *m* y en *m+1*, pero **no** en *m+2*. Se va en dos meses: es la que se premia, porque todavía hay tiempo de mandarle un estímulo.
- **CONTINUA**: sigue en *m+2*.

Ejemplo: un cliente aparece en 201905 y en 201906 y ya no aparece en 201907. En 201905 es BAJA+2 y en 201906 es BAJA+1.

| Mes | CONTINUA | BAJA+1 | BAJA+2 | % BAJA+2 |
|---|---|---|---|---|
| 201901 | 122.572 | 647 | 697 | 0,56 % |
| 201902 | 123.624 | 700 | 696 | 0,56 % |
| 201903 | 124.148 | 700 | 774 | 0,62 % |
| 201904 | 124.765 | 776 | 575 | 0,46 % |
| 201905 | 125.529 | 576 | 658 | 0,52 % |
| 201906 | 127.116 | 665 | 589 | 0,46 % |
| 201907 | 128.602 | 595 | 656 | 0,51 % |
| 201908 | 130.573 | 659 | 543 | 0,41 % |
| 201909 | 132.256 | 548 | 615 | 0,46 % |
| 201910 | 134.380 | 621 | 632 | 0,47 % |
| 201911 | sin clase | | | |
| 201912 | sin clase | | | |
| **Total 201901–10** | **1.273.565** | **6.487** | **6.435** | **0,50 %** |

![Bajas por mes](graficos/bajas_por_mes.png)

**Qué hay que mirar:**

- **Desbalance extremo**: 1 BAJA+2 cada ~200 clientes. Por eso el modelo usa *undersampling* de los CONTINUA (r = 0,1) y por eso el AUC alto (0,91–0,92) no alcanza para juzgarlo: lo que importa es acertar en los primeros miles de la lista.
- **La cantidad varía mes a mes** (de 543 a 774 BAJA+2). Parte de la diferencia de ganancia entre meses (por ejemplo, 201908 contra 201910 en el auto-research) viene de acá y no del modelo.
- **201911 y 201912 no tienen clase**: para saber si un cliente de 201911 es BAJA+2 hace falta ver 201912 y 202001. Son los meses que en producción se predicen, no los que se usan para entrenar.
- La BAJA+2 de un mes y la BAJA+1 del mes siguiente son casi los mismos clientes (697 en 201901 y 700 en 201902). Por eso el modelo junta las dos como positivos: se parecen mucho y así tiene el doble de ejemplos.

## 3. Las variables

### 3.1 Cómo leer los nombres

El banco usa una convención por la **primera letra**:

| Prefijo | Significa | Ejemplo |
|---|---|---|
| `m` | **monto** en pesos | `mcaja_ahorro` = plata en la caja de ahorro |
| `c` | **cantidad** (de productos o de transacciones) | `ctrx_quarter` = movimientos voluntarios en 90 días |
| `t` | **tenencia** (tiene o no tiene, 0/1) | `tcallcenter` = usó el call center |
| `Visa_` / `Master_` | dato del **resumen de la tarjeta de crédito** | `Visa_msaldototal` = saldo de la Visa |
| `F` / `f` (en tarjetas) | **fecha**, expresada en días | `Visa_Fvencimiento` |

Tipos (`salidas/familia_por_tipo.csv`): 73 montos, 58 cantidades, y el resto banderas, fechas y estados.

### 3.2 Familias

La agrupación es mía (por tema, con reglas sobre el nombre, en `describir.py`); la descripción de cada variable está en `salidas/variables.csv`, tomada de `diccionario.ods`.

| Familia | Variables | Qué mide | Ejemplos |
|---|---|---|---|
| Resumen tarjeta Visa | 22 | Saldo, consumos, pagos, límite, estado y mora de la Visa | `Visa_msaldototal`, `Visa_status`, `Visa_mpagominimo` |
| Resumen tarjeta Master | 22 | Lo mismo para la Master | `Master_mconsumospesos`, `Master_delinquency` |
| Movimientos de dinero | 20 | Transferencias, cheques, compra/venta de dólares, extracciones | `mtransferencias_emitidas`, `cforex_buy` |
| Canales | 15 | Cómo opera: cajero, caja de sucursal, homebanking, app, call center; y el total de movimientos | `ctrx_quarter`, `chomebanking_transacciones`, `catm_trx` |
| Haberes, débitos y pagos | 14 | Sueldo acreditado, débitos automáticos, pago de servicios | `mpayroll`, `cpayroll_trx`, `cpagomiscuentas` |
| Cuentas y saldos | 11 | Cuentas que tiene y cuánta plata hay en ellas | `mcaja_ahorro`, `mcuentas_saldo`, `cproductos` |
| Rentabilidad y comisiones | 9 | Cuánto le gana el banco al cliente | `mrentabilidad`, `mrentabilidad_annual`, `mcomisiones` |
| Tarjetas: tenencia y consumo | 9 | Si tiene débito/Visa/Master y cuánto las usó en el mes | `mtarjeta_visa_consumo`, `ctarjeta_visa_transacciones` |
| Inversiones | 8 | Plazos fijos y fondos | `mplazo_fijo_pesos`, `minversion1_pesos` |
| Préstamos | 6 | Deuda de préstamos personales, prendarios, hipotecarios | `mprestamos_personales` |
| Descuentos | 6 | Descuentos/promociones recibidos | `mtarjeta_visa_descuentos` |
| Perfil del cliente | 5 | Edad, antigüedad, VIP, si usa internet, si estuvo activo | `cliente_edad`, `cliente_antiguedad`, `active_quarter` |
| Seguros y caja de seguridad | 5 | Productos de seguro | `cseguro_vida`, `ccaja_seguridad` |
| **Total** | **152** | | |

![Familias](graficos/familias.png)

Ojo con dos cosas de la tabla: (a) muchas familias son **mayormente ceros** (inversiones 95 %, descuentos 95 %, préstamos 89 %, seguros 88 %): pocos clientes tienen esos productos; (b) hay **variables muy parecidas entre sí** (por ejemplo `Visa_msaldototal` y `Visa_msaldopesos`, o `mrentabilidad` y `mrentabilidad_annual`), y eso afecta cómo se reparte la importancia (sección 5.5).

### 3.3 Lo que agrega el modelo 69 a las 152 originales

El modelo no usa solo las 152 variables del mes. Para cada cliente agrega su historia de los **2 meses anteriores**:

- **lag 1, lag 2**: el valor de la variable 1 y 2 meses antes (152 + 152 columnas).
- **delta 1, delta 2**: cuánto cambió, **en %**, solo para los montos: (valor actual − anterior) / |anterior| (73 + 73 columnas). Es en % para que no dependa de la inflación.

Total: 152 + 304 + 146 = **602 columnas**.

## 4. Calidad de los datos

### 4.1 Faltantes (vacíos)

La gran mayoría de las variables **no tiene vacíos**. Las que sí tienen, los tienen por una razón de negocio, no por error de carga:

| Variable(s) | % vacíos | Por qué |
|---|---|---|
| `Master_Finiciomora`, `Visa_Finiciomora` | 99,5 % / 98,3 % | Solo tienen valor si el cliente **está en mora** con la tarjeta |
| Las 20 variables del resumen Master | ~58,5 % | El cliente **no tiene tarjeta Master** |
| Las del resumen Visa | ~4–13 % | No tiene Visa |
| `tmobile_app`, `cmobile_app_trx` | 48,3 % | **Vacías en todo 201901–201906** (ver 4.2) |

En estos casos el vacío **es información** ("no tiene", "no está en mora") y LightGBM lo aprovecha: manda los vacíos al lado del corte que más le conviene. Por eso no conviene rellenarlos con la media.

![Vacíos](graficos/vacios_top20.png)

### 4.2 Variables rotas (todo cero o todo vacío en algún mes)

| Variables | Meses rotos | Comentario |
|---|---|---|
| `mrentabilidad`, `mrentabilidad_annual`, `mcomisiones`, `mactivos_margen`, `mpasivos_margen`, `ccomisiones_otras`, `mcomisiones_otras` | **201905 y 201910** | Toda la familia de rentabilidad en cero. 201905 está en el **train** del 69 y 201910 es el **mes de test** |
| `ctarjeta_visa_debitos_automaticos`, `mttarjeta_visa_debitos_automaticos` | 201904 | En el train |
| 6 variables de descuentos, `chomebanking_transacciones` | 201910 | Mes de test |
| `tmobile_app`, `cmobile_app_trx` | 201901 a 201906 | No existían en el primer semestre |

Consecuencias concretas:

- **El modelo 69 nunca pudo usar la app móvil**: entrena con 201903–06, donde está vacía. Por eso `tmobile_app` y `cmobile_app_trx` están entre las 41 columnas con importancia cero. Si en algún momento se entrena con meses del segundo semestre, esa variable "aparece" de golpe.
- En 201910 el modelo recibe la familia de rentabilidad en cero, algo que en el train solo vio en 201905. Es uno de los motivos por los que el auto-research armó el "detector de variables rotas" y probó la iteración 72 (rotas → vacío).
- Esto también explica por qué en la importancia aparecen tanto los **lags 2** de rentabilidad (`mrentabilidad_lag2`, `mactivos_margen_lag2`): cuando el mes actual viene roto, el modelo se apoya en el valor de dos meses antes.

### 4.3 Primera mirada: ¿en qué se diferencian los que se van?

Medianas por clase, todo 201901–201910 (`salidas/medianas_por_clase.csv`):

| | Edad | Antigüedad (meses) | Productos | Rentabilidad mensual | Movimientos en 90 días | Saldo total |
|---|---|---|---|---|---|---|
| CONTINUA | 45 | **124** | **8** | **1.236** | **100** | **21.093** |
| BAJA+2 | 45 | 73 | 7 | 695 | 23 | −1.183 |
| BAJA+1 | 45 | 73 | 6 | 512 | 18 | −1.043 |

La edad no cambia nada. Lo que cambia es todo lo que mide **uso y relación**: el cliente que se va es más nuevo, tiene menos productos, mueve **4 veces menos** sus cuentas y tiene el saldo en negativo (la mediana). Y la BAJA+1 está todavía más "apagada" que la BAJA+2: es el mismo proceso, un mes más avanzado. Es la misma historia que después cuenta la importancia del modelo.

## 5. Importancia de variables en el modelo 69

### 5.1 Cómo se calculó

El 69 no estaba guardado (el script del auto-research solo guarda predicciones), así que `importancia.py` lo **reentrena exactamente igual** que `auto_research/vigente.py`, importando sus mismas funciones: train 201903–201906, 602 columnas, peso 2 a las BAJA+2, undersampling r = 0,1, 568 árboles, 5 semillas (100–104). Única diferencia: 4 hilos en vez de todos (no cambia el modelo). Tardó ~4 min por semilla.

Para cada semilla se calcularon 3 medidas, se pasaron a % del total y se promediaron las 5.

### 5.2 Las tres medidas, explicadas

Un árbol decide haciendo preguntas del tipo "¿`ctrx_quarter` < 30?". Cada pregunta es un **corte** (*split*).

- **split** = cuántas veces se usó la variable para cortar, sumando todos los árboles. Es como contar cuántas veces se nombra a un jugador en el partido, sin mirar si hizo goles.
- **gain** = cuánto **mejoró** el modelo (cuánto bajó el error de entrenamiento) gracias a esos cortes, sumado. Es contar los goles. Un corte que separa bien a los que se van vale mucho; un corte que ajusta un detalle vale poco.
- **SHAP** = para cada cliente, cuánto **movió esa variable su predicción** (hacia "se va" o hacia "se queda"); se promedia el valor absoluto. Se calculó sobre 20.000 clientes de 201908 (un mes que el modelo no vio). Es la única de las tres que mira **clientes reales**, no la estructura de los árboles.

Ejemplo de por qué difieren: una variable continua con mil valores distintos (un saldo) se puede cortar en muchos lugares y suma muchos *splits* aunque cada uno aporte poco. Una bandera 0/1 se corta una vez, pero si ese corte separa muy bien, suma mucho *gain*.

**Cuál usar:** gain para "qué usó el modelo para aprender", SHAP para "qué está pesando en las predicciones de hoy". Split solo como complemento: sobrevalora las variables con muchos valores.

### 5.3 Las variables más importantes (original + sus lags y deltas sumados)

Ordenadas por gain (`salidas/importancia_por_original.csv`):

| # | Variable | Familia | Qué es | Gain % | Split % | SHAP % |
|---|---|---|---|---|---|---|
| 1 | `mcaja_ahorro` | Cuentas | Plata en la caja de ahorro | **12,9** | 4,0 | 6,3 |
| 2 | `ctrx_quarter` | Canales | Movimientos voluntarios en las cuentas en 90 días | **10,6** | 2,5 | 5,9 |
| 3 | `mtarjeta_visa_consumo` | Tarjetas | Consumo del mes con Visa | 5,9 | 1,9 | 5,5 |
| 4 | `mcuentas_saldo` | Cuentas | Saldo total de todas sus cuentas | 4,0 | **4,9** | 4,5 |
| 5 | `Visa_mpagospesos` | Visa | Cuánto pagó de la Visa | 3,5 | 2,9 | 2,6 |
| 6 | `mprestamos_personales` | Préstamos | Deuda de préstamos personales | 3,3 | 2,9 | 4,1 |
| 7 | `mcuenta_corriente` | Cuentas | Plata en la cuenta corriente | 3,2 | 4,0 | 1,5 |
| 8 | `Visa_Finiciomora` | Visa | Días al inicio de la mora | 3,2 | 0,5 | 0,7 |
| 9 | `ctarjeta_visa_transacciones` | Tarjetas | Compras con Visa en el mes | 3,2 | 0,6 | 3,2 |
| 10 | `mpayroll` | Haberes | Sueldo acreditado en el mes | 2,8 | 1,5 | **6,8** |
| 11 | `Visa_status` | Visa | Estado de la cuenta (abierta, en cierre, cerrada) | 2,4 | 0,3 | 1,0 |
| 12 | `Visa_mpagominimo` | Visa | Pago mínimo | 1,9 | 2,4 | 1,9 |
| 13 | `mrentabilidad_annual` | Rentabilidad | Ganancia del banco con el cliente en el año | 1,8 | 3,6 | 1,5 |
| 14 | `mactivos_margen` | Rentabilidad | Margen por productos activos | 1,7 | 3,3 | 1,4 |
| 15 | `mpasivos_margen` | Rentabilidad | Margen por productos pasivos | 1,4 | 2,9 | 1,3 |
| 16 | `mrentabilidad` | Rentabilidad | Ganancia del banco en el mes | 1,4 | 2,8 | 1,0 |
| 17 | `cpayroll_trx` | Haberes | Cantidad de acreditaciones de sueldo | 1,4 | 0,2 | 2,3 |
| 18 | `Visa_msaldototal` | Visa | Saldo total de la Visa | 1,3 | 1,9 | 1,3 |
| 19 | `Visa_msaldopesos` | Visa | Saldo en pesos de la Visa | 1,2 | 2,0 | 1,3 |
| 20 | `mcomisiones` | Rentabilidad | Comisiones cobradas | 1,2 | 2,5 | 1,1 |

Por SHAP, el top 5 es `mpayroll` (6,8), `mcaja_ahorro` (6,3), `ctrx_quarter` (5,9), `mtarjeta_visa_consumo` (5,5) y `mcuentas_saldo` (4,5); aparece además `cproductos` (2,3 %, solo 0,8 % de gain).

![Top 20](graficos/importancia_top20.png)

**Lectura de negocio:** las cuatro ideas que dominan el modelo son
1. **Cuánta plata deja en el banco** (caja de ahorro, saldo total, cuenta corriente).
2. **Cuánto opera** (`ctrx_quarter`: la variable estrella de la competencia 1 sigue arriba).
3. **Cuánto usa la tarjeta de crédito** (consumo, transacciones, pagos).
4. **Si cobra el sueldo en el banco** (`mpayroll`, `cpayroll_trx`): el que deja de cobrar el sueldo acá está mudando su vida financiera a otro banco.

Coincide con las medianas de la sección 4.3: la baja es un cliente que se va apagando.

### 5.4 Por familia y por tipo de columna

| Familia | Gain % | Split % | SHAP % |
|---|---|---|---|
| Cuentas y saldos | **23,3** | 16,0 | **17,9** |
| Resumen tarjeta Visa | 21,1 | **23,9** | 15,7 |
| Canales | 12,3 | 5,7 | 9,0 |
| Tarjetas: tenencia y consumo | 11,9 | 5,1 | 12,8 |
| Rentabilidad y comisiones | 9,2 | 18,5 | 8,8 |
| Resumen tarjeta Master | 7,2 | 12,6 | 7,6 |
| Haberes, débitos y pagos | 6,9 | 6,0 | 15,1 |
| Préstamos | 3,6 | 3,5 | 4,8 |
| Perfil del cliente | 2,0 | 4,0 | 1,7 |
| Movimientos de dinero | 1,7 | 3,2 | 3,5 |
| Inversiones | 0,4 | 0,7 | 1,9 |
| Seguros y caja de seguridad | 0,5 | 0,5 | 1,0 |
| Descuentos | 0,1 | 0,2 | 0,3 |

![Familias](graficos/importancia_familias.png)

| Parte de la columna | Columnas | Gain % | Split % | SHAP % |
|---|---|---|---|---|
| Valor del mes actual | 152 | **50,8** | 24,7 | **49,7** |
| lag 1 | 152 | 13,8 | 18,9 | 12,4 |
| lag 2 | 152 | 12,5 | 22,4 | 12,1 |
| delta 1 (en %) | 73 | 10,8 | 15,3 | 12,4 |
| delta 2 (en %) | 73 | 12,1 | 18,7 | 13,4 |

- El mes actual pesa la mitad. La otra mitad viene de la historia, y **los deltas rinden más por columna** que los lags (73 columnas aportan casi lo mismo que 152). Es coherente con lo que encontró el auto-research: el cambio relativo de los montos fue de las mejoras que más se sostuvieron.
- Split le da al mes actual solo el 25 %: el mes actual se usa en **pocos cortes muy buenos**, la historia en **muchos cortes de ajuste fino**.

### 5.5 Por qué las medidas no coinciden (y qué aprender de eso)

En general coinciden mucho: la correlación de rangos (Spearman) entre gain y split es 0,98 y entre gain y SHAP 0,95 sobre las 602 columnas. Pero en el top hay diferencias que vale la pena entender:

- **`Visa_Finiciomora` y `Visa_status`: mucho gain, poco SHAP.** Están vacías o en cero en el 96–98 % de los clientes. Para casi todos no mueven nada (SHAP bajo), pero el corte "está en mora / la tarjeta está en cierre" separa **muy bien** a un grupo chico que se va casi seguro, y eso suma mucho gain en pocos cortes. Sirven para un nicho, no para todos.
- **`mpayroll`: poco gain, el mayor SHAP.** La mitad de los clientes cobra sueldo en el banco y la otra mitad no; esa diferencia mueve la predicción de **muchísimos** clientes un poco cada uno. Gain la ve menos porque otras variables correlacionadas (saldo, caja de ahorro) se "llevan" los cortes primero.
- **Rentabilidad y comisiones: mucho split, gain medio.** Son montos continuos con miles de valores; el árbol los usa para ajustes finos. Encima están rotas en 201905, así que se usan mucho sus lags 2 como reemplazo.
- **Variables correlacionadas se reparten la importancia.** `mcaja_ahorro`, `mcuentas_saldo` y `mcuenta_corriente` miden casi lo mismo. Si sacáramos una, las otras subirían. Por eso **sumar por familia** (sección 5.4) es más estable que mirar una sola variable.

### 5.6 Concentración y variables que no se usan

![Gain acumulado](graficos/gain_acumulado.png)

| Columnas (ordenadas por gain) | % del gain acumulado |
|---|---|
| 10 | 36,1 % |
| 20 | 46,5 % |
| 50 | 62,5 % |
| 100 | 76,5 % |
| 200 | 91,3 % |

**41 de las 602 columnas tienen importancia cero** (no se usaron en ningún corte en ninguna semilla). Son de tres tipos:
- Vacías en el train: la app móvil (`tmobile_app`, `cmobile_app_trx` y sus lags).
- Casi constantes: `mpayroll2`, `cpayroll2_trx`, `mcuenta_corriente_adicional`, `mplazo_fijo_pesos`, `minversion1_dolares`, `ccuenta_corriente`.
- Lags/deltas que no agregan nada al valor actual: `cliente_vip_lag1/2`, `mtransferencias_recibidas_lag1/2`, etc.

Que no se usen **no quiere decir que se puedan sacar sin costo** (el auto-research mostró que recortar variables con un solo mes puede sobreajustar), pero son las primeras candidatas si se quiere un modelo más liviano.

## 6. Limitaciones (qué no dice este análisis)

1. **Importancia no es causa.** Que `mcaja_ahorro` pese mucho no quiere decir que darle plata al cliente lo retenga; quiere decir que el saldo bajo **acompaña** a la baja. Para decidir acciones de retención hace falta otro tipo de análisis (experimentos, uplift).
2. **Es la importancia de un modelo y de un período.** Con otro train (por ejemplo, el segundo semestre, donde existe la app móvil), otros hiperparámetros u otras variables, el orden cambia. Lo robusto son las familias y las 4 ideas de 5.3, no el puesto exacto de cada variable.
3. **Gain y split se miden en el train con undersampling y peso 2 en las BAJA+2**, o sea, sobre datos distintos de los de producción. SHAP corrige eso (se mide en 201908 sin tocar), pero sobre una muestra de 20.000 clientes y en escala log-odds, no en probabilidad.
4. **Las correlaciones confunden la importancia individual** (sección 5.5). Una alternativa más sólida sería la *importancia por permutación* o sacar familias enteras y medir la caída de ganancia; es más cara (un entrenamiento por familia).
5. **Las familias son una agrupación mía** hecha con reglas sobre el nombre; otra agrupación razonable (por ejemplo, juntar "Tarjetas" con "Resumen Visa") cambiaría los totales por familia.
6. **La clase de 201901–201910 está calculada con los datos de 2019**: un cliente que se va y vuelve dentro del año cuenta como baja la primera vez.

## 7. Posibles próximos pasos

- **Ablación por familia**: entrenar sacando una familia por vez y medir la ganancia en 2 meses con varias semillas. Responde "¿qué familia es imprescindible?" mejor que cualquier medida de importancia, que solo dice "qué usó el modelo".
- **Revisar las variables rotas en producción**: 201910 tiene rentabilidad en cero; si 2020 trae meses así, el detector del pipeline tiene que avisar.
- **SHAP por cliente** para explicar casos concretos ("¿por qué este cliente está arriba de la lista?"), útil para el reporte del pipeline.

## 8. Archivos

| Archivo | Contenido |
|---|---|
| `describir.py`, `importancia.py` | Scripts (comentados) |
| `salidas/clase_por_mes.csv` | Clase por mes |
| `salidas/altas_bajas_por_mes.csv` | Clientes nuevos y que se fueron por mes |
| `salidas/variables.csv` | Las 152 variables: familia, tipo, descripción del diccionario, % vacíos, % ceros, meses rotos |
| `salidas/familias.csv`, `familia_por_tipo.csv` | Resumen por familia |
| `salidas/vacios_por_mes.csv` | % de vacíos de cada variable en cada mes |
| `salidas/medianas_por_clase.csv`, `resumen_perfil.csv` | Perfil por clase |
| `salidas/importancia_602.csv` | Gain, split y SHAP de cada una de las 602 columnas, con su ranking |
| `salidas/importancia_por_original.csv` / `_por_familia.csv` / `_por_parte.csv` | Importancia agrupada |
| `salidas/importancia_resumen.json` | Concentración y correlaciones entre medidas |
| `graficos/*.png` | Los 6 gráficos de este informe |
