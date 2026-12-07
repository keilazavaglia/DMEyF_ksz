# Modelo 4m sin las 21 del punto ciego: plan y regla (fijados ANTES de correr)

Fecha: 07/12/2026. Hilo "Pipeline rotas". Pedido de KSZ ("hacé 10"). Oficial (2019, juez de siempre).

## Para qué
KSZ propone: si alguna de las 21 variables del punto ciego de R1 (`punto_ciego_r1/lista_punto_ciego.txt`) llega
rota, sacarla del entrenamiento ese mes en vez de repararla. Esta prueba mide el **peor caso** de esa regla: no
tenerlas nunca (ni el valor, ni lags, ni deltas, en ningún mes).

## Variante (una sola modificación contra el modelo 4m)
**sin_punto_ciego**: el 4m (lags 1 y 2 de todo + deltas relativos 1 y 2 de los montos, R1, hiperparámetros de
`optuna_4meses/hiperparametros.json`) **sin** las columnas de las 21 variables (la variable y todo lo que empieza
con `<variable>_`).

**Hipótesis (KSZ):** casi no influye: 15 de las 21 tienen gain < 0,1 % y las fuertes (Visa_Finiciomora 2,5 %,
Visa_status 1,7 %) están correlacionadas con otras de la misma tarjeta (delinquency, saldos, consumos), que cubren
su información. **Mecanismo contrario:** son las únicas que marcan mora/tarjeta cerrada; si nada las sustituye, se
pierden bajas que hoy se atrapan.
**Autocrítica:** el empate acá es la conclusión buscada; con 10 semillas y la regla de siempre un costo < 1,9 M de
media puede quedar oculto. Un empate se lee "no se vio daño mayor que el ruido".

## Juez y regla (la vigente, igual que delta1_4m)
Julio (train 201902–05), agosto y septiembre (train 201903–06). 10 semillas pareadas 100–109 contra el modelo 4m
guardado (`C:/Users/keila/datos/optuna_4meses/modelo_4m`).
- **Empate** (|media| < 1,9 M y Δ top-5000 BAJA+2 ≥ −5) → sacar las 21 cuando lleguen rotas es seguro; se puede
  discutir sacarlas del modelo (decisión aparte, de KSZ).
- **Pierde** (media ≤ −1,9 M, o Δ top-5000 < −5) → valen; sigue reparar con la regla de Jaqui y, si interesa,
  la prueba reparar vs sacar con rotura inducida.
- **Gana** los 3 meses con media ≥ +1,9 M → sacarlas del modelo mejora (inesperado; pediría confirmación).
Métricas que no deciden: Δ a 3.900, Δ AUC pareado (DUDOSO si en los 3 meses supera 2 × su desvío).

**Control:** el 4m corrido con este script, semilla 100, reproduce el guardado (diferencia ≤ 1e-9).

## Limitaciones
- Juez muy usado (jul–sep 2019). No se mira octubre ni 2020.
- Mide "nunca tenerlas", no "sacarlas un mes": el caso real (un mes roto) debería costar menos o igual.
- La lista se congeló con 2019; el gain que la ordena es del mismo 4m (no elige qué sacar con el juez).

## Alternativas consideradas
- Sacar solo las 6 de mora/estado: menos limpio que la lista entera, y la lista ya está decidida por KSZ.
- Rotura inducida reparar vs sacar: más fiel al caso real, pero ~3 veces más cara; queda si esta pierde.

## Tiempo
Control ~5 min + variante ~10 min. Corre Claude, en serie, con la PC libre.

## Resultado (07/12, después de correr)

Control: diferencia 0,00 (reproduce el 4m). **Descartado: pierde los tres meses.**

| | Julio | Agosto | Septiembre | Media |
|---|---|---|---|---|
| Δ meseta | −4,6 M | −9,3 M | −8,0 M | **−7,30 M** |
| Δ a 3.900 | +1,1 M | −14,3 M | −6,6 M | −6,60 M |
| Δ top-5000 BAJA+2 | −7 | −6 | −6 | −6,3 |
| Δ AUC por semilla (desvío) | −0,0008 (0,0010) | −0,0025 (0,0011) | −0,0023 (0,0011) | −0,0016 |

El AUC baja más de 2 desvíos en agosto y septiembre. Lectura: las 21 (sobre todo mora y estado de tarjetas)
**sí aportan** y las demás variables no las sustituyen. Sacarlas "para siempre" cuesta ~7 M por mes. Sacarlas
solo el mes que lleguen rotas costaría menos, pero no se puede suponer que sea gratis: sigue reparar (regla de
Jaqui, que las cubre si llegan con un solo valor). Si se quiere el caso real, queda la prueba reparar vs sacar con
rotura inducida. Tiempo: ~11 min.
