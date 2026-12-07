# Rotura del 50 %: ¿conviene la regla de KSZ? — plan y regla (fijados ANTES de correr)

Fecha: 07/12/2026. Hilo "Pipeline rotas". Diseño de KSZ: romper al 50 % las variables de junio, con 0 o vacío,
1 mes y 2 meses seguidos, y reparar solo a los clientes sin valor en variables que normalmente casi todos tienen.
Oficial (2019, juez de siempre). El pipeline no se toca con esta prueba. *(Reemplaza la versión del commit
d717019, que no se llegó a correr.)*

## Regla a probar (regla de KSZ)
- **Elegibles:** de las 43 variables, las que normalmente tienen valor ≠ 0 en **≥ 80 %** de los clientes (mediana
  201904–09). Son 12 (~25 % del gain del 4m). Las demás no se tocan aunque lleguen rotas.
- **Detección:** una elegible está rota si su % con valor cae a **menos del 60 % de lo normal** (caída ≥ 40 %;
  normal = mediana de los 6 meses anteriores). En 2019 las 12 se mueven < 1 punto por mes; solo 201905 (rotura real)
  pasaría el umbral. El 50 % quedaba justo en el borde de una rotura del 50 %, por eso 40 %.
- **Reparación:** solo los clientes que ese mes tienen 0 o vacío **y** el mes anterior tenían valor toman el valor
  del mes anterior. Los demás clientes no se tocan.

## Rotura inducida
- Las **43** variables que el detector marcó en 202006 (*2020 solo para elegir una rotura realista; declarado*),
  en el **50 %** de los clientes al azar (semilla = el mes; los mismos para las 43; sorteo distinto cada mes).
- **Formas:** `cero` y `vacio`. **Patrones:** `uno` (m roto) y `dos` (m−1 y m rotos).
- Meses juez 201907, 201908, 201909. Ninguno de los meses rotos entra al entrenamiento (m−5..m−2): el 4m se entrena
  una vez (10 semillas) y cada versión solo cambia lo que se predice.

## Regla de lectura (la vigente; `optuna_4meses.informe`, margen 1,9 M)
Para cada forma × patrón:
1. **Daño** = sin arreglar vs 4m sano. Si |media| < 1,9 M, la rotura no daña más que el ruido.
2. **Regla vs sin arreglar** (pareado): **conviene** si gana los 3 meses con media ≥ +1,9 M y Δ top-5000 ≥ −5;
   empate si |media| < 1,9 M; si pierde, no conviene.
3. Se informa regla vs sano (cuánto del daño recupera).
Métricas que no deciden: Δ a 3.900, Δ AUC.

**Controles:** (a) "sano" reproduce las 10 semillas del 4m guardado (≤ 1e-9), si no se frena; (b) la regla marca
las 12 elegibles en cada mes roto.

## Hipótesis y mecanismo
- La rotura en `cero` daña más que en `vacio` (un saldo/consumo en 0 se parece a una baja); `dos` más que `uno`.
- La regla recupera buena parte: saldos y consumos cambian poco de un mes a otro.
- **En contra:** un cliente que de verdad vació la cuenta y cayó en el 50 % roto queda "reparado" con el valor viejo
  y se pierde su señal de baja. Las 31 variables no elegibles quedan rotas.

## Limitaciones
- La rotura solo afecta a lo que se predice; no mide cuando el mes roto entra al entrenamiento. Juez muy usado.
- 50 % al azar: una rotura real podría afectar a un grupo no al azar.

## Alternativas consideradas
- Reparar toda la variable con el mes anterior: pisa al 50 % sano; KSZ la descartó.
- Salteado (m−2 y m): m−2 entra al entrenamiento, hay que reentrenar (+20 min); KSZ lo dejó afuera.
- Romper en 2020: va contra la regla de KSZ.

## Tiempo
~15 min (entrenar 10 semillas × 2 ventanas + 9 versiones de predicción por mes). Corre Claude, en serie.

## Resultado (07/12, después de correr)

Primera corrida: el control frenó (julio, diferencia 0,27): el script no cargaba 201904 y R1 dejaba vacías las rotas
reales de 201905 en vez de repararlas. Se corrigió (carga m−3) y se repitió julio; agosto y septiembre (control 0)
se reutilizaron. Control final: **diferencia 0**. La regla marcó las 12 elegibles en todos los meses rotos.
Log del intento fallido: `log_control_fallido.txt`.

Δ meseta en M (julio, agosto, septiembre → media):

| Caso | Daño: sin arreglar vs sano | Regla KSZ vs sin arreglar | Regla KSZ vs sano | Recupera |
|---|---|---|---|---|
| 0, 1 mes | −30,7 / −23,1 / −1,7 → **−18,5** | +17,6 / +16,1 / +1,1 → **+11,6 (mantenido)** | −6,9 | 63 % |
| 0, 2 seguidos | −34,3 / −23,7 / −9,9 → **−22,6** | +21,4 / +15,8 / −2,4 → **+11,6 (pierde sep: no pasa)** | −11,1 | 51 % |
| vacío, 1 mes | −13,5 / −13,2 / −12,7 → **−13,1** | +0,8 / +4,8 / +8,8 → **+4,8 (mantenido)** | −8,3 | 37 % |
| vacío, 2 seguidos | −17,3 / −13,5 / −16,3 → **−15,7** | +5,6 / +5,9 / +2,9 → **+4,8 (mantenido)** | −10,9 | 31 % |

Δ top-5000 de la regla vs sin arreglar: +11 / +14,7 / +4 / +4. La marca DUDOSO (AUC sube > 2 desvíos) de "0, 2
seguidos" es esperable acá (la reparación devuelve información real), no un artefacto.

**Lectura.** (1) Una rotura del 50 % **sí daña** (−13 a −23 M por mes), más con 0 que con vacío y más con 2 meses.
(2) La regla de KSZ **conviene** en 3 de 4 casos por la regla fijada; en "0, 2 seguidos" gana +11,6 M de media pero
pierde septiembre por 2,4 M, así que no pasa la regla tal cual. (3) Recupera entre un tercio y dos tercios del daño:
lo que queda viene de las 31 variables no elegibles (no se tocan) y de las bajas reales "reparadas" con el valor
viejo. (4) Con 0 recupera más que con vacío: el 0 en saldo se parece a una baja y la regla lo saca.
