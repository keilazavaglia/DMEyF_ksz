# Punto ciego del detector R1 — conclusiones (07/12/2026, descriptivo, 2019)

Plan: `plan.md` (commit 31b70e3). Datos: crudo del pipeline 201901–201909; relevancia: gain del 4m congelado
(S2, 201906–09, 10 semillas), variable + sus lags y deltas. Resultado completo: `resultado.csv`, `log.txt`.

**Cambio después de la primera pasada (declarado):** el plan tomaba como nivel normal la mediana de 201901–09.
Transferencias recibidas (0,1 % → 55–62 % desde 201906) y mobile app (0 % → 52–54 % desde 201907) quedaban
como "ciegas", pero R1 usa los últimos 6 meses sanos: al entrar a 2020 las ve. Se rearmó con 201904–09.
El criterio de lectura no cambió.

## Resultado

| Grupo | Variables | Gain del 4m | Mejor puesto |
|---|---|---|---|
| Visible (≥ 3.000 clientes con valor ≠ 0) | 121 | 94,1 % | 1 |
| Borde (1.000–3.000) | 11 | 0,6 % | 58 |
| **Punto ciego (< 1.000)** | **20** | **5,4 %** | **11** |

Por la regla fijada (punto ciego ≥ 1 % del gain) **R1 no alcanza solo**. Candidatas (≥ 0,5 % o top 50):

| Variable | % con valor ≠ 0 | Clientes | Gain | Puesto |
|---|---|---|---|---|
| Visa_Finiciomora | 0,69 % | ~880 | 2,52 % | 11 |
| Visa_status | 0,42 % | ~530 | 1,72 % | 16 |
| Master_Finiciomora | 0,47 % | ~590 | 0,40 % | 49 |

Cerca: Master_status (0,36 %, 54) y Master_delinquency (0,23 %, 64). Cheques rechazados, adelantos, payroll2,
cliente_vip: < 0,1 % cada una.

## Lectura

- El punto ciego que importa es **mora y estado de tarjetas**: pocas personas (tarjeta cerrada o en mora), muy
  predictivas de la baja. Es justo el caso de "mucho cero por definición" que planteó KSZ.
- En `Visa_status` **el 0 es un código** (tarjeta abierta, 96 % de los clientes) y vacío = sin tarjeta. Medir
  "% ≠ 0" cuenta solo las tarjetas cerradas. Si la variable llegara toda vacía, R1 no la marcaría. Para estas
  variables la medida correcta sería "% no vacío" (o "% distinto del valor más común").
- Visa_delinquency queda en el borde (~1.020 clientes): según el mes entra o sale del alcance de R1.

## Limitaciones
Gain no es efecto en la ganancia; un modelo y un año. No se rompió nada: no dice si el detector de Jaqui sí
las ve, ni cuánto se pierde si una de estas llega rota (eso es la prueba de rotura inducida).

## Opciones para seguir (a decidir por KSZ)
1. Unir detectores: rota si la marca R1 **o** la regla de Jaqui (un solo valor para todos).
2. Para variables con 0 como código (status, Finiciomora, delinquency): detector sobre "% no vacío".
3. Dejarlo como está y anotarlo como riesgo conocido.
Cualquiera se prueba primero con rotura inducida en 2019 (todo vacío, todo 0, todo constante) sobre estas 3–5.
