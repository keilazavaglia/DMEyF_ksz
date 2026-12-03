# Rotura inducida en 2019 (plan fijado el 03/12/2026, ANTES de correr)

**Pregunta.** ¿Cuánto de lo que se pierde por una rotura recupera R1 (mes anterior, encadenado hasta 4
meses) cuando la rotura dura 1, 2, 3 o 4 meses seguidos? En 202006 la rotura duró un mes, así que el
encadenado nunca se probó con datos reales.

**Qué se rompe (elegido por KSZ).** `mtarjeta_visa_consumo` (3.ª en gain, 5,9 %) y `mcuentas_saldo`
(4.ª, 4,0 %): ~10 % del gain del modelo. Las dos se rompieron de verdad en 202006. Es el escenario
realista; romper las 5 primeras (37 % del gain) era un peor caso exagerado.

**Diseño.** Las dos variables van a 0 en k meses seguidos que terminan en 201909, el mes que se predice
(k = 1: 201909; k = 4: 201906–09). Train 201904–07, así que con k ≥ 3 la rotura entra también al train.
Por cada k: roto (sin reparar), V0 (vacío) y R1. Más un modelo limpio. Modelo 73, 5 semillas (100–104).
Solo se repara lo inducido: las roturas reales de 2019 quedan como vienen en todas las variantes. Clase
201909 por presencia (igual a `evaluacion_final/clase_201909.parquet`, verificado). 201910 solo se usa
para la presencia que define la clase de 201909, como siempre.

**Medida.** Recupera = (R1 − roto) / (limpio − roto), con la ganancia de corte fijo 3.900; también la meseta.
**Regla.** R1 sirve encadenado si en k = 4 recupera ≥ 50 % de lo perdido y no queda peor que V0. Para
k = 1 a 3 se describe la curva. Si la rotura casi no hace perder (limpio − roto < 2,4 M, el margen de un
mes), el cociente no se interpreta: se anota que esa rotura no alcanza para medir.

**Limitaciones.** Un solo mes predicho (201909) y una sola pareja de variables; la rotura inducida es
perfecta (0 exacto en todos), así que el detector la encontraría seguro. Con 4 meses copiados, R1
"congela" al cliente en 201905: si el cliente cambió de verdad en esos meses, R1 no lo ve.

**Costo.** 13 corridas de ~3,5–4 min (5 semillas), ~50 min, de a una.
