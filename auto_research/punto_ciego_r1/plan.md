# Punto ciego del detector R1 — plan (07/12/2026, fijado antes de correr)

**Pedido de KSZ (07/12):** "listar variables con punto ciego para no aplicarles R1 y ver su relevancia además".

**Tipo:** descriptivo. No entrena modelos ni decide sobre el pipeline (que sigue con la regla de Jaqui).

## Qué es el punto ciego
El detector R1 (`ensayo_2020/rotas.py`) marca una variable como rota solo si su nivel normal
(mediana del % de clientes con valor ≠ 0 en los 6 meses sanos anteriores) equivale a **≥ 1.000 clientes**.
Las variables por debajo de ese nivel **nunca se pueden marcar**: R1 no las repara aunque lleguen rotas.

## Cómo se mide
- **Nivel normal:** % con valor ≠ 0 (vacío cuenta como 0, igual que el detector) en cada mes de 201901–201909,
  sobre el crudo del almacén del pipeline (`datos/pipeline/store/historia/crudo`). Clientes = mediana del %
  × mediana de clientes por mes. Octubre 2019 y 2020 no se usan.
- **Grupos:** punto ciego (< 1.000), borde (1.000–3.000: una caída chica ya los deja ciegos) y siempre cero.
- **Relevancia:** gain del modelo 4m congelado del pipeline (S2, 201906–09, 10 semillas), sumando la variable
  con sus lags y deltas, en % del gain total, promedio de semillas. También el puesto (de ~153 variables crudas).

## Cómo se lee (fijado antes)
- Gain conjunto del punto ciego **< 1 %**: el punto ciego no importa; R1 tal como está alcanza.
- Alguna variable del punto ciego con **≥ 0,5 %** o en el **top 50**: anotarla como candidata a cubrir con otro
  detector (por ejemplo el de Jaqui: un solo valor para todos), a probar aparte.

## Limitaciones
Gain no es efecto sobre la ganancia; un modelo (S2) y un año. Una variable chica puede pesar poco en promedio y
mucho para pocos clientes. No mide si R1 falla en las variables que sí ve.
