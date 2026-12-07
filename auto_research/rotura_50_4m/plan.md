# Rotura del 50 %: ¿conviene reparar? — plan y regla (fijados ANTES de correr)

Fecha: 07/12/2026. Hilo "Pipeline rotas". Pedido de KSZ: "solo probaría si conviene reparar una variable que
viene 50 % nula o vacía". Oficial (2019, juez de siempre). El pipeline no se toca con esta prueba.

## Por qué
Una rotura parcial (la mitad de los clientes pierde el valor) no la ve ningún detector (Jaqui: un solo valor;
R1: < 2 % de lo normal). Antes de buscar un detector, hay que saber si repararla serviría.

## Qué se rompe (rotura inducida, solo en el mes que se predice)
- **Variables:** las 43 que el detector marcó rotas en 202006 (`reparar.detectar_rotas(202006)`). *Se usa 2020
  solo para elegir una rotura realista; no se mide ni se decide nada de 2020 (declarado).*
- **Clientes:** el 50 % de los clientes del mes, al azar (semilla = el mes), **los mismos para las 43**.
- **Dos formas:** `cero` (valor = 0) y `vacio` (valor = NaN).
- **Meses:** 201907, 201908, 201909 por separado (juez). Solo se rompe el mes m: el entrenamiento (m−5..m−2)
  queda sano, así que se entrena el 4m **una vez** (10 semillas) y las variantes solo cambian la predicción.

## Variantes (por forma)
- **sin_arreglar:** el mes llega roto y se predice así (lo que pasa hoy: nadie la detecta).
- **reparar_toda:** se reemplaza toda la variable por el valor del mes anterior, para todos los clientes (lo que
  haría la regla actual si la detectara: pisa también al 50 % que estaba bien).
- **reparar_afectados:** solo los clientes rotos toman el valor del mes anterior. *Usa el conjunto exacto de
  rotos (oráculo):* con `vacio` se podría aproximar en la práctica; con `cero` no (no se distingue un 0 real).

## Regla (la vigente; `optuna_4meses.informe`, margen 1,9 M)
1. **Daño:** sin_arreglar contra el 4m sano. Si |media| < 1,9 M → la rotura del 50 % **no daña** más que el ruido:
   no hace falta reparar ni buscar detector.
2. **Si daña:** reparar_toda y reparar_afectados contra sin_arreglar (pareado). **Conviene reparar** si gana los
   3 meses con media ≥ +1,9 M y Δ top-5000 ≥ −5 ("mantenido"); empate si |media| < 1,9 M; si pierde, no reparar.
Se informa también cuánto del daño recupera cada una. Métricas que no deciden: Δ a 3.900, Δ AUC.

**Control:** el 4m entrenado en este script, sin romper, reproduce las 10 semillas guardadas (diferencia ≤ 1e-9).

## Hipótesis y mecanismo
- `reparar_toda` pierde algo con el 50 % sano (le pone el valor viejo) pero arregla el 50 % roto; como los saldos y
  consumos cambian poco de un mes a otro, **se espera que gane a sin_arreglar** si el daño es grande.
- `reparar_afectados` debería ser ≥ reparar_toda (no toca a los sanos); es el techo de lo que se puede recuperar.
- `cero` debería dañar más que `vacio`: un 0 en saldo/consumo se parece a una baja; el vacío el modelo lo manda
  por la rama aprendida para vacíos (no neutral, pero menos parecido a "se vació").

## Limitaciones
- La rotura solo está en el mes a predecir: no mide el efecto en los lags de meses siguientes ni cuando entra al
  entrenamiento. Un solo juez, muy usado. reparar_afectados con `cero` no es implementable tal cual.
- 50 % al azar: una rotura real podría afectar a un grupo no al azar (por ejemplo, una sucursal o un producto).

## Alternativas consideradas
- Romper en 2020 (agosto): descartado por la regla de KSZ (2020 no decide) y porque la referencia ya está afectada.
- Variar el % (30/50/70): más caro de leer; se empieza por 50 % y se amplía solo si interesa.

## Tiempo
Entrenar 10 semillas × 2 ventanas (~10 min) + predicciones (segundos). Corre Claude, en serie, con la PC libre.
