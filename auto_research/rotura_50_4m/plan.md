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
